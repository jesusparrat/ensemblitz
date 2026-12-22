"""Offline audit of schedule weather timing and train/serve consistency.

Reads one schedules parquet (``data/raw/schedules.parquet`` or ``/tmp/nflverse/schedules.parquet``),
the committed 2026 prediction snapshots, and ``pit/2026`` Open-Meteo captures when present.
Does not download, does not call The Odds API, and does not write under ``src/``,
``predictions/``, ``models/``, ``pit/``, ``docs/HANDOFF.md`` or ``docs/ROADMAP.md``.

The only path it writes, unless ``--no-write`` is set, is
``reports/weather_temporal_validity.json``.

Usage:
  python scripts/diag_weather_temporal_validity.py [--schedules PATH] [--no-write]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import pandas as pd

from ensemblitz.data.load import clean_schedules
from ensemblitz.features.build import _roof_dome, feature_columns

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "weather_temporal_validity.json"
DEFAULT_SCHEDULES = (
    ROOT / "data" / "raw" / "schedules.parquet",
    Path("/tmp/nflverse/schedules.parquet"),
)
PROTECTED = (
    ROOT / "reports" / "baseline_components.parquet",
    ROOT / "reports" / "pbp_closed_hashes.json",
    ROOT / "docs" / "HANDOFF.md",
    ROOT / "docs" / "ROADMAP.md",
    ROOT / "DESIGN.md",
)
FILL_OUTDOOR_TEMP = 58.0
FILL_OUTDOOR_WIND = 7.0
FILL_DOME_TEMP = 70.0
FILL_DOME_WIND = 0.0
PR50_2026_OUTDOOR_MISSING = 154
PR50_2026_N = 272


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def json_ready(value: object) -> object:
    """Replace NaN with null so the JSON dump can use ``allow_nan=False``."""
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_ready(v) for v in value]
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if value is pd.NA:
        return None
    return value


def dome_flag(roof: object) -> int:
    """Same rule as ``features/build.py`` ``_roof_dome``."""
    return int(_roof_dome(roof))


def fill_weather(roof: object, temp: object, wind: object) -> dict[str, float | int]:
    """Reproduce ``features/build.py`` lines 168-173."""
    dome = dome_flag(roof)
    filled_temp = FILL_DOME_TEMP if dome else (float(temp) if pd.notna(temp) else FILL_OUTDOOR_TEMP)
    filled_wind = FILL_DOME_WIND if dome else (float(wind) if pd.notna(wind) else FILL_OUTDOOR_WIND)
    known = int(pd.notna(temp) and pd.notna(wind))
    return {"dome": dome, "temp": filled_temp, "wind": filled_wind, "weather_known": known}


def classify_weather(roof: object, temp: object, wind: object) -> str:
    """Classify one raw schedule row before the 58/7 and 70/0 fill."""
    if dome_flag(roof):
        return "dome_closed_filled_70_0"
    temp_na = bool(pd.isna(temp))
    wind_na = bool(pd.isna(wind))
    if not temp_na and not wind_na:
        return "outdoor_observed"
    if temp_na and wind_na:
        return "outdoor_both_missing_filled_58_7"
    if temp_na:
        return "outdoor_temp_missing_only"
    return "outdoor_wind_missing_only"


def weather_table(raw: pd.DataFrame) -> pd.DataFrame:
    games = clean_schedules(raw)
    kept = set(games["game_id"])
    dropped = int((~raw["game_id"].isin(kept)).sum())
    if dropped:
        raise SystemExit(f"clean_schedules dropped {dropped} raw rows")
    rows = []
    for rec in games.itertuples(index=False):
        klass = classify_weather(rec.roof, rec.temp, rec.wind)
        filled = fill_weather(rec.roof, rec.temp, rec.wind)
        if klass == "outdoor_observed" and (pd.isna(rec.temp) or pd.isna(rec.wind)):
            raise SystemExit("NaN counted as observed outdoor")
        rows.append(
            {
                "game_id": rec.game_id,
                "season": int(rec.season),
                "week": int(rec.week),
                "played": bool(rec.played),
                "roof": None if pd.isna(rec.roof) else rec.roof,
                "roof_missing": bool(pd.isna(rec.roof)),
                "temp": None if pd.isna(rec.temp) else float(rec.temp),
                "wind": None if pd.isna(rec.wind) else float(rec.wind),
                "temp_missing": bool(pd.isna(rec.temp)),
                "wind_missing": bool(pd.isna(rec.wind)),
                "class": klass,
                "dome": int(filled["dome"]),
                "filled_temp": float(filled["temp"]),
                "filled_wind": float(filled["wind"]),
                "weather_known": int(filled["weather_known"]),
            }
        )
    out = pd.DataFrame(rows)
    if out["class"].isin(["outdoor_temp_missing_only", "outdoor_wind_missing_only"]).any():
        raise SystemExit("partial temp/wind missingness is present; rates would mix classes")
    return out


def _rate(n: int, d: int) -> float | None:
    return (n / d) if d else None


def season_row(flags: pd.DataFrame, season: int) -> dict:
    g = flags[flags["season"] == season]
    n = int(len(g))
    outdoor = g["dome"] == 0
    miss = outdoor & (g["class"] == "outdoor_both_missing_filled_58_7")
    obs = outdoor & (g["class"] == "outdoor_observed")
    played = g["played"]
    return {
        "season": int(season),
        "n": n,
        "played": int(played.sum()),
        "unplayed": int((~played).sum()),
        "dome_closed": int((g["dome"] == 1).sum()),
        "outdoor": int(outdoor.sum()),
        "outdoor_both_missing": int(miss.sum()),
        "outdoor_both_missing_rate": _rate(int(miss.sum()), n),
        "outdoor_observed": int(obs.sum()),
        "outdoor_observed_rate": _rate(int(obs.sum()), n),
        "played_outdoor_missing": int((miss & played).sum()),
        "played_outdoor_observed": int((obs & played).sum()),
        "unplayed_outdoor_missing": int((miss & ~played).sum()),
        "unplayed_outdoor_observed": int((obs & ~played).sum()),
        "roof_missing": int(g["roof_missing"].sum()),
        "served_outdoor_defaults_58_7": int(
            ((g["dome"] == 0) & (g["filled_temp"] == 58.0) & (g["filled_wind"] == 7.0)).sum()
        ),
        "weather_known": int(g["weather_known"].sum()),
    }


def week_row_2026(flags: pd.DataFrame, week: int) -> dict:
    g = flags[(flags["season"] == 2026) & (flags["week"] == week)]
    n = int(len(g))
    outdoor = g["dome"] == 0
    miss = outdoor & (g["class"] == "outdoor_both_missing_filled_58_7")
    obs = outdoor & (g["class"] == "outdoor_observed")
    played_n = int(g["played"].sum())
    if played_n == n and n:
        status = "completed"
    elif played_n == 0:
        status = "unplayed"
    else:
        status = "partial"
    return {
        "week": int(week),
        "status": status,
        "n": n,
        "played": played_n,
        "unplayed": int((~g["played"]).sum()),
        "dome_closed": int((g["dome"] == 1).sum()),
        "outdoor": int(outdoor.sum()),
        "outdoor_both_missing": int(miss.sum()),
        "outdoor_observed": int(obs.sum()),
        "played_outdoor_missing": int((miss & g["played"]).sum()),
        "played_outdoor_observed": int((obs & g["played"]).sum()),
        "unplayed_outdoor_missing": int((miss & ~g["played"]).sum()),
        "unplayed_outdoor_observed": int((obs & ~g["played"]).sum()),
        "roof_missing": int(g["roof_missing"].sum()),
    }


def pooled(flags: pd.DataFrame, seasons: range | list[int]) -> dict:
    g = flags[flags["season"].isin(list(seasons))]
    n = int(len(g))
    outdoor = g["dome"] == 0
    miss_n = int((outdoor & (g["class"] == "outdoor_both_missing_filled_58_7")).sum())
    obs_n = int((outdoor & (g["class"] == "outdoor_observed")).sum())
    return {
        "n": n,
        "played": int(g["played"].sum()),
        "dome_closed": int((g["dome"] == 1).sum()),
        "outdoor": int(outdoor.sum()),
        "outdoor_both_missing": miss_n,
        "outdoor_both_missing_rate": _rate(miss_n, n),
        "outdoor_observed": obs_n,
        "outdoor_observed_rate": _rate(obs_n, n),
        "roof_missing": int(g["roof_missing"].sum()),
    }


def snapshot_accounting(pred_root: Path) -> dict:
    files = []
    if not pred_root.is_dir():
        return {
            "snapshot_files": 0,
            "game_rows": 0,
            "dome": 0,
            "weather_known_outdoor": 0,
            "weather_unknown_outdoor": 0,
            "files": [],
        }
    for path in sorted(pred_root.rglob("*.json")):
        doc = json.loads(path.read_text())
        games = doc.get("games") or []
        n_dome = n_known = n_unknown = 0
        for game in games:
            ctx = game.get("context") or {}
            if ctx.get("dome"):
                n_dome += 1
            elif ctx.get("weather_known"):
                n_known += 1
            else:
                n_unknown += 1
        files.append(
            {
                "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                "week": doc.get("week"),
                "generated_at_utc": doc.get("generated_at_utc"),
                "n": len(games),
                "dome": n_dome,
                "weather_known_outdoor": n_known,
                "weather_unknown_outdoor": n_unknown,
            }
        )
    return {
        "snapshot_files": len(files),
        "game_rows": int(sum(f["n"] for f in files)),
        "dome": int(sum(f["dome"] for f in files)),
        "weather_known_outdoor": int(sum(f["weather_known_outdoor"] for f in files)),
        "weather_unknown_outdoor": int(sum(f["weather_unknown_outdoor"] for f in files)),
        "files": files,
    }


def load_pit_weather(pit_root: Path) -> list[dict]:
    rows = []
    if not pit_root.is_dir():
        return rows
    for path in sorted(pit_root.rglob("weather/*.jsonl")):
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            payload = rec.get("payload") or {}
            fields = payload.get("fields") or {}
            rows.append(
                {
                    "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                    "game_id": rec.get("game_id"),
                    "week": rec.get("week"),
                    "captured_at_utc": rec.get("captured_at_utc"),
                    "observation_type": payload.get("observation_type"),
                    "source": rec.get("source"),
                    "temperature_f": fields.get("temperature"),
                    "wind_mph": fields.get("wind_speed"),
                    "roof": fields.get("roof"),
                }
            )
    return rows


def compare_pit(flags: pd.DataFrame, pit_rows: list[dict]) -> dict:
    if not pit_rows:
        return {
            "present": False,
            "records": 0,
            "games": 0,
            "observation_types": [],
            "sources": [],
            "weeks": [],
            "predict_reads_pit": False,
        }
    pit = pd.DataFrame(pit_rows)
    latest = (
        pit.sort_values(["game_id", "captured_at_utc"]).groupby("game_id", as_index=False).tail(1)
    )
    sched = flags[["game_id", "played", "roof", "temp", "wind", "dome", "roof_missing"]].rename(
        columns={"roof": "schedule_roof", "temp": "schedule_temp", "wind": "schedule_wind"}
    )
    merged = latest.merge(sched, on="game_id", how="left")
    outdoor = merged[merged["dome"] == 0]
    roof_missing = merged[merged["roof_missing"].fillna(False)]
    temp_gap = (outdoor["temperature_f"] - FILL_OUTDOOR_TEMP).abs()
    wind_gap = (outdoor["wind_mph"] - FILL_OUTDOOR_WIND).abs()
    return {
        "present": True,
        "records": int(len(pit)),
        "games": int(pit["game_id"].nunique()),
        "observation_types": sorted({r["observation_type"] for r in pit_rows}),
        "sources": sorted({r["source"] for r in pit_rows if r.get("source")}),
        "weeks": sorted({int(w) for w in pit["week"].dropna().tolist()}),
        "latest_games": int(len(merged)),
        "latest_schedule_temp_present": int(merged["schedule_temp"].notna().sum()),
        "latest_played": int(merged["played"].fillna(False).sum()),
        "latest_unplayed": int((~merged["played"].fillna(False)).sum()),
        "latest_outdoor_by_schedule_roof": int(len(outdoor)),
        "latest_roof_missing": int(len(roof_missing)),
        "outdoor_forecast_temp_mean": float(outdoor["temperature_f"].mean())
        if len(outdoor)
        else None,
        "outdoor_forecast_wind_mean": float(outdoor["wind_mph"].mean()) if len(outdoor) else None,
        "outdoor_forecast_temp_abs_gap_vs_58_mean": float(temp_gap.mean())
        if len(outdoor)
        else None,
        "outdoor_forecast_wind_abs_gap_vs_7_mean": float(wind_gap.mean()) if len(outdoor) else None,
        "predict_reads_pit": False,
        "latest_rows": [
            {
                "game_id": rec.game_id,
                "week": int(rec.week) if pd.notna(rec.week) else None,
                "played": bool(rec.played) if pd.notna(rec.played) else None,
                "schedule_roof": None if pd.isna(rec.schedule_roof) else rec.schedule_roof,
                "schedule_temp": None if pd.isna(rec.schedule_temp) else float(rec.schedule_temp),
                "schedule_wind": None if pd.isna(rec.schedule_wind) else float(rec.schedule_wind),
                "pit_temp_f": None if pd.isna(rec.temperature_f) else float(rec.temperature_f),
                "pit_wind_mph": None if pd.isna(rec.wind_mph) else float(rec.wind_mph),
                "observation_type": rec.observation_type,
                "captured_at_utc": rec.captured_at_utc,
            }
            for rec in merged.itertuples(index=False)
        ],
    }


def line_containing(path: Path, needle: str) -> int:
    for i, line in enumerate(path.read_text().splitlines(), start=1):
        if needle in line:
            return i
    raise SystemExit(f"{path} no longer contains {needle!r}")


def audit_code_path() -> dict:
    build = ROOT / "src/ensemblitz/features/build.py"
    predict = ROOT / "src/ensemblitz/predict.py"
    pipeline = ROOT / "src/ensemblitz/pipeline.py"
    baseline = ROOT / "src/ensemblitz/baseline.py"
    checks = {
        "build.py_roof_dome": (build, 'return int(roof in ("dome", "closed"))'),
        "build.py_temp_fill": (
            build,
            'f["temp"] = 70.0 if dome else (g.temp if pd.notna(g.temp) else 58.0)',
        ),
        "build.py_wind_fill": (
            build,
            'f["wind"] = 0.0 if dome else (g.wind if pd.notna(g.wind) else 7.0)',
        ),
        "build.py_weather_known": (
            build,
            'f["weather_known"] = int(pd.notna(g.temp) and pd.notna(g.wind))',
        ),
        "predict.py_build_frame": (predict, "feats = P.make_features()"),
        "predict.py_lgbm": (predict, "train, target, feature_columns(False), False"),
        "predict.py_hide_unknown_temp": (
            predict,
            '"temp": _f(r["temp"], 0) if r["weather_known"] else None,',
        ),
        "pipeline.py_make_features": (pipeline, "games = load.load_schedules()"),
        "pipeline.py_lgbm_cols": (
            pipeline,
            "base, mkt = feature_columns(False), feature_columns(True)",
        ),
        "baseline.py_make_features": (baseline, "feats = P.make_features()"),
        "baseline.py_add_gbm": (baseline, "feats = P.add_gbm_components(feats)"),
    }
    located = {}
    for key, (path, needle) in checks.items():
        located[key] = {
            "file": str(path.relative_to(ROOT)),
            "line": line_containing(path, needle),
            "text": needle,
        }
    cols_false = feature_columns(False)
    cols_true = feature_columns(True)
    weather_cols = [c for c in ("dome", "temp", "wind") if c in cols_false]
    if weather_cols != ["dome", "temp", "wind"]:
        raise SystemExit(f"model-only weather columns moved: {weather_cols}")
    if "weather_known" in cols_false or "weather_known" in cols_true:
        raise SystemExit("weather_known entered LightGBM columns")
    predict_text = predict.read_text()
    if "pit/" in predict_text or "load_pit" in predict_text:
        raise SystemExit("predict.py now mentions pit/")
    return {
        "citations": located,
        "feature_columns_false_weather": weather_cols,
        "weather_known_in_model_inputs": False,
        "lgbm_market_also_uses_temp_wind_dome": all(c in cols_true for c in weather_cols),
        "elo_uses_weather": False,
        "kalman_uses_weather": False,
        "predict_reads_pit": False,
        "baseline_and_predict_share_make_features": True,
        "imputation": {
            "dome_or_closed": {"temp_f": FILL_DOME_TEMP, "wind_mph": FILL_DOME_WIND},
            "outdoor_missing": {"temp_f": FILL_OUTDOOR_TEMP, "wind_mph": FILL_OUTDOOR_WIND},
            "missing_roof_treated_as_outdoor": True,
            "flag": "weather_known is 1 only when raw temp and raw wind are both present",
        },
        "this_run_recomputed_shap_or_ablation": False,
        "prior_ablation_report": "docs/audit/weather-imputation.md",
    }


def resolve_schedules(explicit: Path | None) -> Path:
    if explicit is not None:
        if not explicit.is_file():
            raise SystemExit(f"missing schedules parquet: {explicit}")
        return explicit
    for path in DEFAULT_SCHEDULES:
        if path.is_file():
            return path
    raise SystemExit(
        "missing schedules parquet: place data/raw/schedules.parquet or /tmp/nflverse/schedules.parquet"
    )


def protected_hashes() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for path in PROTECTED:
        rel = str(path.relative_to(ROOT))
        out[rel] = sha256_file(path) if path.is_file() else None
    return out


def build_report(flags: pd.DataFrame, schedules_path: Path) -> dict:
    seasons = list(range(2015, 2027))
    weeks = sorted(int(w) for w in flags.loc[flags["season"] == 2026, "week"].unique())
    y2026 = flags[flags["season"] == 2026]
    hist = pooled(flags, range(2015, 2026))
    live = pooled(flags, [2026])
    week_rows = [week_row_2026(flags, week) for week in weeks]
    snaps = snapshot_accounting(ROOT / "predictions" / "2026")
    pit = compare_pit(flags, load_pit_weather(ROOT / "pit" / "2026"))
    code = audit_code_path()
    unplayed_obs = int(((~y2026["played"]) & (y2026["class"] == "outdoor_observed")).sum())
    played_missing_after_week4 = int(
        (
            (y2026["week"] >= 5)
            & y2026["played"]
            & (y2026["class"] == "outdoor_both_missing_filled_58_7")
        ).sum()
    )
    return {
        "provenance": {
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "schedules_path": str(schedules_path),
            "schedules_sha256": sha256_file(schedules_path),
            "schedules_rows": int(len(flags)),
            "odds_api_calls": 0,
            "protected_sha256": protected_hashes(),
        },
        "pr50_reference": {
            "report": "docs/audit/weather-imputation.md",
            "download_finished_utc": "2026-12-17T17:47:55Z",
            "schedules_sha256": "9bf5008d54550e6672e1d8f4c653fb9435b6fb1e997b3916edf3588961e942c1",
            "y2026_n": PR50_2026_N,
            "y2026_outdoor_both_missing": PR50_2026_OUTDOOR_MISSING,
            "y2026_outdoor_both_missing_rate": PR50_2026_OUTDOOR_MISSING / PR50_2026_N,
            "hist_2015_2025_outdoor_both_missing_rate": 0.0588,
        },
        "fill_by_season": [season_row(flags, season) for season in seasons],
        "pooled_2015_2025": hist,
        "season_2026": {
            **live,
            "played": int(y2026["played"].sum()),
            "unplayed": int((~y2026["played"]).sum()),
            "unplayed_outdoor_observed": unplayed_obs,
            "played_outdoor_missing_weeks_5_plus": played_missing_after_week4,
            "roof_missing_served_as_outdoor_58_7": int(
                (y2026["roof_missing"] & (y2026["dome"] == 0)).sum()
            ),
        },
        "week_2026": week_rows,
        "code_path": code,
        "snapshots_2026": snaps,
        "pit_2026": pit,
        "temporal_validity": {
            "nflverse_temp_wind_label": (
                "temperature at the stadium / wind mph for outdoors and open only; "
                "source Pro-Football-Reference; no forecast flag and no observation timestamp"
            ),
            "pfr_since_1999": (
                "boxscore weather is official NFL gamebook conditions at the start of the game"
            ),
            "unplayed_2026_outdoor_observed": unplayed_obs,
            "historical_training_uses_backfilled_schedule_weather": True,
            "live_predict_sees_nan_before_kickoff_then_imputes": True,
            "lookahead_relative_to_tuesday_inference": True,
        },
        "verdict": {
            "why_2026_missing": (
                "nflverse schedules leave temp/wind empty until Pro-Football-Reference "
                "backfills gamebook weather after the game. On this drop, 2026 weeks 1-4 "
                "are mostly filled, weeks 5-15 are played and still empty, and weeks 16-18 "
                "are unplayed and empty. Closed 2015-2025 seasons are almost fully backfilled, "
                "except residual gaps concentrated in 2022 and 2023."
            ),
            "train_serve_skew": True,
            "leakage_or_lookahead": True,
            "weather_enters_lightgbm": True,
            "p3_4_authorized": False,
            "production_change_authorized": False,
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedules", type=Path, default=None)
    parser.add_argument("--no-write", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    before = protected_hashes()
    schedules_path = resolve_schedules(args.schedules)
    raw = pd.read_parquet(schedules_path)
    flags = weather_table(raw)
    report = json_ready(build_report(flags, schedules_path))
    after = protected_hashes()
    if after != before:
        raise SystemExit("protected files changed during the run")
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if "NaN" in text:
        raise SystemExit("JSON contains NaN")
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(text)
        print(f"wrote {REPORT}", flush=True)
    live = report["season_2026"]
    hist = report["pooled_2015_2025"]
    print(
        f"hist_miss={hist['outdoor_both_missing']}/{hist['n']} "
        f"({hist['outdoor_both_missing_rate']:.4f}) "
        f"2026_miss={live['outdoor_both_missing']}/{live['n']} "
        f"({live['outdoor_both_missing_rate']:.4f}) "
        f"sha={report['provenance']['repository_commit_sha']}",
        flush=True,
    )


if __name__ == "__main__":
    sys.exit(main())
