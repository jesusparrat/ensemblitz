"""Offline diagnosis of weather imputation in MODEL_ONLY.

Reads one nflverse drop under ``/tmp/nflverse`` (schedules 2015-2026, injuries and slim
play-by-play 2015-2025). It does not download, does not call the Odds API, and does not
write under ``src/``, ``reports/``, ``predictions/``, ``models/`` or ``pit/``.

The only path it writes, unless ``--no-write`` is set, is ``docs/audit/weather-imputation.md``.

Arms, all on the market-free stack (``fit_stack`` over elo, kf, lgbm; ``Ensemble`` is never
constructed; ``spread_line`` and ``market_*`` are dropped before the stack):

* Control (V0): historical ``temp`` / ``wind`` / ``dome`` after ``features/build.py`` fills.
* Arm S: LightGBM trains on that historical weather and is served the live 2026 defaults
  (58 F / 7 mph outdoors, 70 F / 0 mph domes) on every prediction fold.
* Arm D: ``temp`` and ``wind`` are dropped. ``dome`` stays in train and eval.

Usage:
  python scripts/diag_weather_imputation.py [--no-write]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ensemblitz import baseline as B
from ensemblitz import config as C
from ensemblitz.data.load import aggregate_pbp, clean_schedules
from ensemblitz.features.build import build_features, feature_columns
from ensemblitz.models import gbm
from ensemblitz.models.ensemble import MIN_POOL, MODEL_COMPONENTS, fit_stack
from ensemblitz.models.market import margin_to_prob
from ensemblitz.pipeline import add_kf, load_kf_params

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/tmp/nflverse")
REPORT = ROOT / "docs" / "audit" / "weather-imputation.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
REFERENCE_VINTAGE = "nflverse-pbp-2015-2025-af7d6ab19259fb2a"
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
ALPHA = 0.05
M_GLOBAL = 2
EXPECTED_N = 2133
MARKET_COLS = (
    "spread_line",
    "total_line",
    "home_moneyline",
    "away_moneyline",
    "market_prob",
    "market_margin",
    "lgbm_mkt_prob",
    "lgbm_mkt_margin",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def dome_flag(roof: pd.Series) -> pd.Series:
    """Same rule as ``features/build.py`` ``_roof_dome``."""
    return roof.isin(("dome", "closed"))


def assert_source_contract() -> dict:
    """Fail if the cited lines no longer match the behaviour this diagnosis measures."""
    build = (ROOT / "src/ensemblitz/features/build.py").read_text().splitlines()
    predict = (ROOT / "src/ensemblitz/predict.py").read_text().splitlines()
    report = (ROOT / "src/ensemblitz/odds/report.py").read_text().splitlines()
    checks = {
        "build.py:170": 'f["temp"] = 70.0 if dome else (g.temp if pd.notna(g.temp) else 58.0)',
        "build.py:171": 'f["wind"] = 0.0 if dome else (g.wind if pd.notna(g.wind) else 7.0)',
        "build.py:173": 'f["weather_known"] = int(pd.notna(g.temp) and pd.notna(g.wind))',
        "predict.py:135": "train, target, feature_columns(False), False",
        "predict.py:316": '"temp": _f(r["temp"], 0) if r["weather_known"] else None,',
        "report.py:75": 'if not c["dome"] and c.get("weather_known", 1) and (c["wind"] or 0) >= 15:',
        "report.py:82": 'and (c["temp"] if c["temp"] is not None else 60) <= 32',
    }
    lines = {
        "build.py:170": build[169],
        "build.py:171": build[170],
        "build.py:173": build[172],
        "predict.py:135": predict[134],
        "predict.py:316": predict[315],
        "report.py:75": report[74],
        "report.py:82": report[81],
    }
    for key, needle in checks.items():
        if needle not in lines[key]:
            raise SystemExit(f"source contract moved: {key} is {lines[key]!r}")
    cols = feature_columns(False)
    if "weather_known" in cols:
        raise SystemExit("weather_known entered feature_columns(False)")
    for name in ("dome", "temp", "wind"):
        if name not in cols:
            raise SystemExit(f"{name} missing from feature_columns(False)")
    if "spread_line" in cols:
        raise SystemExit("feature_columns(False) includes spread_line")
    return {
        "feature_columns_false": cols,
        "weather_known_in_model_inputs": False,
        "model_only_weather_columns": ["dome", "temp", "wind"],
        "arm_d_dropped": ["temp", "wind"],
        "arm_d_kept": ["dome"],
    }


def load_manifest() -> dict:
    path = DATA / "manifest.json"
    if not path.is_file():
        raise SystemExit(f"missing {path}: the one-time nflverse drop is not in /tmp/nflverse")
    return json.loads(path.read_text())


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sched_path = DATA / "schedules.parquet"
    inj_path = DATA / "injuries.parquet"
    if not sched_path.is_file() or not inj_path.is_file():
        raise SystemExit("missing schedules or injuries under /tmp/nflverse")
    raw = pd.read_parquet(sched_path)
    inj = pd.read_parquet(inj_path)
    frames = []
    for season in range(2015, 2026):
        path = DATA / f"pbp_{season}.parquet"
        if not path.is_file():
            raise SystemExit(f"missing {path}")
        tg, qg = aggregate_pbp(pd.read_parquet(path))
        frames.append((tg, qg))
    team = pd.concat([t for t, _ in frames], ignore_index=True)
    qb = pd.concat([q for _, q in frames], ignore_index=True)
    return raw, inj, team, qb


def injury_counts(inj: pd.DataFrame) -> pd.DataFrame:
    inj = inj.copy()
    inj["team"] = inj["team"].replace(C.TEAM_FIX)
    inj = inj[inj["report_status"].isin(["Out", "Doubtful"])]
    return (
        inj.groupby(["season", "week", "team"], as_index=False)
        .size()
        .rename(columns={"size": "n_out"})
    )


def assert_no_synthetic(raw: pd.DataFrame) -> None:
    """A planted 20 F / 25 mph outdoor 2026 reading must not survive into the clean run."""
    outdoor = ~dome_flag(raw["roof"])
    hit = raw[outdoor & (raw["season"] == 2026) & (raw["temp"] == 20.0) & (raw["wind"] == 25.0)]
    if len(hit):
        ids = ", ".join(hit["game_id"].astype(str))
        raise SystemExit(
            "FAIL synthetic non-missing outdoor reading temp=20.0 wind=25.0 "
            f"on [{ids}] before fill. The raw-missing detector would count it as observed "
            "outdoor instead of missing-outdoor-filled. Non-zero exit."
        )


def weather_table(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Classify every cleaned schedule row from raw temp/wind, before the 58/7 and 70/0 fill."""
    games = clean_schedules(raw)
    kept = set(games["game_id"])
    dropped = int((~raw["game_id"].isin(kept)).sum())
    if dropped:
        raise SystemExit(f"clean_schedules dropped {dropped} raw rows; fill rates would not match")
    dome = dome_flag(games["roof"])
    temp_na = games["temp"].isna()
    wind_na = games["wind"].isna()
    out = pd.DataFrame(
        {
            "game_id": games["game_id"].to_numpy(),
            "season": games["season"].to_numpy(),
            "week": games["week"].to_numpy(),
            "played": games["played"].to_numpy(),
            "roof": games["roof"].to_numpy(),
            "temp": games["temp"].to_numpy(),
            "wind": games["wind"].to_numpy(),
            "dome": dome.to_numpy(),
            "roof_missing": games["roof"].isna().to_numpy(),
            "temp_missing": temp_na.to_numpy(),
            "wind_missing": wind_na.to_numpy(),
        }
    )
    both = ~out["temp_missing"] & ~out["wind_missing"]
    out["class"] = np.select(
        [
            out["dome"],
            ~out["dome"] & both,
            ~out["dome"] & out["temp_missing"] & out["wind_missing"],
            ~out["dome"] & out["temp_missing"] & ~out["wind_missing"],
            ~out["dome"] & ~out["temp_missing"] & out["wind_missing"],
        ],
        [
            "dome_closed_filled_70_0",
            "outdoor_observed",
            "outdoor_both_missing_filled_58_7",
            "outdoor_temp_missing_only",
            "outdoor_wind_missing_only",
        ],
        default="unclassified",
    )
    if (out["class"] == "unclassified").any():
        raise SystemExit("unclassified weather rows")
    # NaN must not be counted as an observed reading.
    if out.loc[out["temp_missing"] | out["wind_missing"], "class"].eq("outdoor_observed").any():
        raise SystemExit("NaN counted as observed outdoor")
    out["temp_equals_58"] = (~out["dome"]) & out["temp"].eq(58.0)
    out["wind_equals_7"] = (~out["dome"]) & out["wind"].eq(7.0)
    out["both_equal_defaults"] = out["temp_equals_58"] & out["wind_equals_7"]
    out["extreme"] = (~out["dome"]) & (
        (~out["temp_missing"] & (out["temp"] <= 32.0))
        | (~out["wind_missing"] & (out["wind"] >= 15.0))
    )
    return games, out


def season_fill_rows(flags: pd.DataFrame) -> list[dict]:
    rows = []
    for season, g in flags.groupby("season"):
        n = int(len(g))
        counts = g["class"].value_counts().to_dict()

        def rate(key: str, counts: dict = counts, n: int = n) -> dict:
            c = int(counts.get(key, 0))
            return {"n": c, "rate": c / n if n else None}

        rows.append(
            {
                "season": int(season),
                "n": n,
                "dome_closed_filled_70_0": rate("dome_closed_filled_70_0"),
                "outdoor_both_missing_filled_58_7": rate("outdoor_both_missing_filled_58_7"),
                "outdoor_observed": rate("outdoor_observed"),
                "outdoor_temp_missing_only": rate("outdoor_temp_missing_only"),
                "outdoor_wind_missing_only": rate("outdoor_wind_missing_only"),
                "roof_missing_counted_outdoor": int(g["roof_missing"].sum()),
                "dome_with_raw_temp": int((g["dome"] & ~g["temp_missing"]).sum()),
                "outdoor_temp_equals_58": int(g["temp_equals_58"].sum()),
                "outdoor_wind_equals_7": int(g["wind_equals_7"].sum()),
                "outdoor_both_equal_58_and_7": int(g["both_equal_defaults"].sum()),
            }
        )
    return rows


def snapshot_accounting() -> dict:
    """Published 2026 context fields, plus PIT weather, which predict.py does not read."""
    files = []
    root = ROOT / "predictions" / "2026"
    for path in sorted(root.rglob("*.json")):
        doc = json.loads(path.read_text())
        games = doc.get("games") or []
        n_dome = n_known = n_unknown_outdoor = 0
        for g in games:
            c = g.get("context") or {}
            dome = bool(c.get("dome"))
            known = bool(c.get("weather_known"))
            if dome:
                n_dome += 1
            elif known:
                n_known += 1
            else:
                n_unknown_outdoor += 1
        files.append(
            {
                "path": str(path.relative_to(ROOT)),
                "generated_at_utc": doc.get("generated_at_utc"),
                "season": doc.get("season"),
                "week": doc.get("week"),
                "n": len(games),
                "dome": n_dome,
                "weather_known_outdoor": n_known,
                "weather_unknown_outdoor": n_unknown_outdoor,
            }
        )
    pit_rows = []
    for path in sorted((ROOT / "pit" / "2026").rglob("weather/*.jsonl")):
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            payload = rec.get("payload") or {}
            pit_rows.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "game_id": rec.get("game_id"),
                    "captured_at_utc": rec.get("captured_at_utc"),
                    "observation_type": payload.get("observation_type"),
                    "valid_at_utc": payload.get("valid_at_utc"),
                }
            )
    types = sorted({r["observation_type"] for r in pit_rows})
    return {
        "snapshots": files,
        "snapshot_games": int(sum(f["n"] for f in files)),
        "snapshot_weather_unknown_outdoor": int(sum(f["weather_unknown_outdoor"] for f in files)),
        "snapshot_weather_known_outdoor": int(sum(f["weather_known_outdoor"] for f in files)),
        "snapshot_dome": int(sum(f["dome"] for f in files)),
        "pit_weather_records": len(pit_rows),
        "pit_observation_types": types,
        "pit_read_by_predict": False,
    }


def serve_defaults(batch: pd.DataFrame) -> pd.DataFrame:
    test = batch.copy()
    outdoor = test["dome"].to_numpy() == 0
    test.loc[outdoor, "temp"] = 58.0
    test.loc[outdoor, "wind"] = 7.0
    test.loc[~outdoor, "temp"] = 70.0
    test.loc[~outdoor, "wind"] = 0.0
    return test


def add_lgbm(df: pd.DataFrame, cols: list[str], serve: bool) -> pd.DataFrame:
    df = df.copy()
    present = [c for c in MARKET_COLS if c in df.columns and c in cols]
    if present:
        raise SystemExit(f"market columns in LightGBM cols: {present}")
    df["lgbm_margin"] = np.nan
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.WARMUP_SEASON or not bool(batch["played"].all()):
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        train = df[earlier & df["played"] & df["result"].notna()]
        if len(train) < 200:
            continue
        test = serve_defaults(batch) if serve else batch
        df.loc[batch.index, "lgbm_margin"] = gbm.fit_predict(train, test, cols, market=False)
    df["lgbm_prob"] = margin_to_prob(df["lgbm_margin"])
    return df


def assert_no_market(df: pd.DataFrame, where: str) -> None:
    present = [c for c in df.columns if c in MARKET_COLS or c.startswith("market_")]
    if present:
        raise SystemExit(f"market columns present in {where}: {present}")


def walk_forward_model_only(df: pd.DataFrame) -> pd.DataFrame:
    """Refit the market-free stack before each (season, week). Never constructs Ensemble."""
    assert_no_market(df, "walk_forward_model_only input")
    df = df.copy().reset_index(drop=True)
    df["model_only_prob"] = np.nan
    need = [f"{c}_prob" for c in MODEL_COMPONENTS]
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.FIRST_BACKTEST_SEASON or week > 18:
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        pool = df[earlier & df["played"] & df["result"].notna() & (df["season"] >= C.WARMUP_SEASON)]
        pool = pool.dropna(subset=need)
        if len(pool) < MIN_POOL:
            continue
        last = tuple(pool[["season", "week"]].apply(tuple, axis=1).max())
        if last >= (season, week):
            raise SystemExit(f"leakage in fold {season}/{week}")
        model = fit_stack(pool, list(MODEL_COMPONENTS))
        df.loc[batch.index, "model_only_prob"] = model.prob(batch)
    assert_no_market(df, "walk_forward_model_only output")
    return df


def scoring_frame(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]
    d = d.dropna(subset=["model_only_prob", "result"])
    p = d["model_only_prob"].to_numpy(float)
    d = d[np.isfinite(p) & (p >= 0) & (p <= 1) & (d["result"].to_numpy(float) != 0)]
    return d.reset_index(drop=True)


def component_frame(feats: pd.DataFrame, cols: list[str], serve: bool) -> pd.DataFrame:
    scored = add_lgbm(feats, cols, serve=serve)
    keep = [
        "game_id",
        "season",
        "week",
        "played",
        "result",
        "total",
        "elo_prob",
        "elo_margin",
        "kf_prob",
        "kf_margin",
        "kf_total",
        "lgbm_prob",
        "lgbm_margin",
    ]
    missing = [c for c in keep if c not in scored.columns]
    if missing:
        raise SystemExit(f"component frame missing {missing}")
    out = scored[keep].copy()
    assert_no_market(out, "component frame")
    return walk_forward_model_only(out)


def plan_for(d: pd.DataFrame) -> dict:
    return B._stratified_block_bootstrap_plan(
        d["season"].to_numpy(),
        d["week"].to_numpy(),
        block_weeks=BLOCK_WEEKS,
        n=N_BOOT,
        seed=SEED,
    )


def paired(diff: np.ndarray, d: pd.DataFrame) -> dict:
    n = int(len(diff))
    if n == 0:
        return {"n": 0, "delta_log_loss": None, "ci95": None, "p_two_sided": None}
    draws = B._block_bootstrap_mean(diff, plan_for(d))
    lo, hi = B._percentile_ci(draws)
    below = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    above = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {
        "n": n,
        "log_loss_arm": None,
        "log_loss_control": None,
        "delta_log_loss": float(diff.mean()),
        "ci95": [float(lo), float(hi)],
        "p_two_sided": float(min(1.0, 2 * min(below, above))),
        "share_of_reps_below_zero": float(np.mean(draws < 0)),
    }


def holm(p_s: float, p_d: float) -> dict[str, float]:
    raw = {"S": p_s, "D": p_d}
    order = sorted(raw, key=lambda k: raw[k])
    adj: dict[str, float] = {}
    running = 0.0
    for i, key in enumerate(order):
        running = max(running, min(1.0, (M_GLOBAL - i) * raw[key]))
        adj[key] = running
    return adj


def slice_table(frame: pd.DataFrame, mask: np.ndarray) -> pd.DataFrame:
    return frame.loc[mask].reset_index(drop=True)


def compare_arms(control: pd.DataFrame, arm_s: pd.DataFrame, arm_d: pd.DataFrame) -> dict:
    cols = ["game_id", "season", "week", "result", "model_only_prob"]
    base = scoring_frame(control)[cols].rename(columns={"model_only_prob": "p_v0"})
    s = scoring_frame(arm_s)[cols].rename(columns={"model_only_prob": "p_s"})
    d = scoring_frame(arm_d)[cols].rename(columns={"model_only_prob": "p_d"})
    same_ids = base["game_id"].tolist() == s["game_id"].tolist() == d["game_id"].tolist()
    if not same_ids:
        merged = base.merge(s[["game_id", "p_s"]], on="game_id").merge(
            d[["game_id", "p_d"]], on="game_id"
        )
        if len(merged) != len(base) or len(merged) != len(s) or len(merged) != len(d):
            raise SystemExit(
                f"arm game ids differ: V0 {len(base)} S {len(s)} D {len(d)} inner {len(merged)}"
            )
        base = merged.sort_values(["season", "week", "game_id"]).reset_index(drop=True)
    else:
        base = base.copy()
        base["p_s"] = s["p_s"].to_numpy()
        base["p_d"] = d["p_d"].to_numpy()
    if len(base) != EXPECTED_N:
        raise SystemExit(f"scoring n={len(base)} != {EXPECTED_N}")
    y = (base["result"] > 0).to_numpy(float)
    base["ll_v0"] = B._ll(base["p_v0"].to_numpy(float), y)
    base["ll_s"] = B._ll(base["p_s"].to_numpy(float), y)
    base["ll_d"] = B._ll(base["p_d"].to_numpy(float), y)
    return {"frame": base, "y": y}


def eval_slice(frame: pd.DataFrame, name: str, mask: np.ndarray) -> dict:
    sub = slice_table(frame, mask)
    s = (
        paired((sub["ll_s"] - sub["ll_v0"]).to_numpy(float), sub)
        if len(sub)
        else paired(np.array([]), sub)
    )
    d = (
        paired((sub["ll_d"] - sub["ll_v0"]).to_numpy(float), sub)
        if len(sub)
        else paired(np.array([]), sub)
    )
    if len(sub):
        y = (sub["result"] > 0).to_numpy(float)
        s["log_loss_arm"] = float(np.mean(B._ll(sub["p_s"].to_numpy(float), y)))
        s["log_loss_control"] = float(np.mean(B._ll(sub["p_v0"].to_numpy(float), y)))
        d["log_loss_arm"] = float(np.mean(B._ll(sub["p_d"].to_numpy(float), y)))
        d["log_loss_control"] = s["log_loss_control"]
    hp = holm(s["p_two_sided"], d["p_two_sided"]) if s["p_two_sided"] is not None else {}
    return {
        "slice": name,
        "gating": name == "global",
        "S": s,
        "D": d,
        "holm_m2": hp,
    }


def inputs_clean() -> bool:
    """True when HEAD contains this script unchanged and no other path is dirty.

    The report this script writes is ignored, because it does not exist until the run finishes.
    """
    porcelain = git("status", "--porcelain")
    dirty = []
    for line in porcelain.splitlines():
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path == "docs/audit/weather-imputation.md":
            continue
        dirty.append(path)
    try:
        head_blob = subprocess.check_output(
            ["git", "rev-parse", "HEAD:scripts/diag_weather_imputation.py"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except subprocess.CalledProcessError:
        return False
    file_oid = subprocess.check_output(
        ["git", "hash-object", "scripts/diag_weather_imputation.py"], cwd=ROOT, text=True
    ).strip()
    return (not dirty) and file_oid == head_blob


def fmt_ci(row: dict) -> str:
    if not row or row.get("ci95") is None:
        return "n=0"
    lo, hi = row["ci95"]
    return (
        f"{row['delta_log_loss']:+.4f} [{lo:+.4f}, {hi:+.4f}] "
        f"p={row['p_two_sided']:.4f} n={row['n']}"
    )


def render(res: dict) -> str:
    prov = res["provenance"]
    lines = [
        "# Weather imputation diagnosis",
        "",
        "Read-only measurement of how schedule weather enters `MODEL_ONLY`. "
        "Nothing in this file authorizes a production code change or `P3.4`.",
        "",
        "## Temporal Validity Restriction",
        "",
        "1. **Control (V0) lookahead risk.** Historical nflverse `temp` and `wind` must not be "
        "treated as Tuesday pre-game forecasts.",
        "   - Temperature: class **(c) observation with unknown temporal provenance**. "
        "The nflverse play-by-play dictionary (nflreadr `dictionary_pbp.csv`, field `temp`) says "
        "\"The temperature at the stadium only for 'roof' = 'outdoors' or 'open'. "
        '(Source: Pro-Football-Reference)". The nfldata `DATASETS.md` games table says '
        '"The temperature at the stadium (for `outdoors` and `open` only)". '
        "Neither text says the value is a pre-kickoff forecast, and neither stores the clock time "
        "of the reading. It is also not proven to be the kickoff observation.",
        "   - Wind: class **(c) observation with unknown temporal provenance**. "
        "The same dictionary says \"The speed of the wind in miles/hour only for 'roof' = "
        "'outdoors' or 'open'. (Source: Pro-Football-Reference)\". "
        '`DATASETS.md` says "The speed of the wind in miles/hour (for `outdoors` and `open` only)". '
        "Same gap: no forecast label and no observation timestamp.",
        "   - Because both fields are class (c), **V0 log loss on 2018-2025 is potentially "
        "contaminated by lookahead** relative to Tuesday live inference. A kickoff reading, or a "
        "value filled after the game, was not available on Tuesday.",
        "2. **Arm S** is a train/serve skew diagnostic: LightGBM trains on the historical filled "
        "weather and is served the static 2026 defaults at prediction time. It is not an estimate "
        "of point-in-time weather performance.",
        "3. **Arm D** is an ablation of the current historical pipeline: `temp` and `wind` are "
        "dropped and `dome` is kept in both train and eval. It is not an evaluation of "
        "point-in-time weather.",
        "4. **Non-authorization.** This report authorizes neither any production code change nor `P3.4`.",
        "",
        "## Code path",
        "",
        "Proven by reading the lines below and by `assert_source_contract()` in "
        "`scripts/diag_weather_imputation.py` on this run.",
        "",
        "- `src/ensemblitz/features/build.py:170` sets dome and closed-roof games to 70 F and "
        "outdoor missing temperature to 58 F.",
        "- `src/ensemblitz/features/build.py:171` sets dome and closed-roof wind to 0 mph and "
        "outdoor missing wind to 7 mph.",
        "- `src/ensemblitz/features/build.py:173` sets `weather_known` only when raw `temp` and "
        "raw `wind` are both non-missing. `feature_columns(False)` does not include "
        "`weather_known`. The model-only LightGBM columns that are weather are `dome`, `temp`, "
        "`wind` (`features/build.py:256-258`).",
        "- Live 2026 inference: `predict.py:134-136` fits LightGBM with `feature_columns(False)` "
        "on the unplayed target. Those rows already carry the fill from `build.py:170-171`. "
        "`predict.py:316-317` then stores `temp` and `wind` as null in the published context when "
        "`weather_known` is 0, so the snapshot hides a value the model still received.",
        "- `build_frame` (`predict.py:119-126`) never reads `pit/`. PIT weather is a forecast "
        "archive (`observation_type` on the stored records) and is not a model input.",
        "",
        "## Provenance",
        "",
        f"- `repository_commit_sha`: `{prov['repository_commit_sha']}`",
        f"- `inputs_clean_at_run`: `{str(prov['inputs_clean_at_run']).lower()}`",
        f"- Download started `{prov['download_started_utc']}`, finished `{prov['download_finished_utc']}`.",
        f"- Observed PBP vintage id: `{prov['pbp_vintage_id']}`.",
        f"- Reference vintage `af7d6ab19259fb2a` match: `{str(prov['vintage_matches_reference']).lower()}`.",
        f"- `reports/baseline_components.parquet` SHA-256 before and after: `{prov['baseline_components_sha256']}`.",
        f"- Untouched: `{str(prov['baseline_components_untouched']).lower()}`.",
        "",
        "Per-file SHA-256 of the `/tmp/nflverse` drop (not committed):",
        "",
        f"- schedules: `{prov['schedules_sha256']}`",
        f"- injuries: `{prov['injuries_sha256']}`",
    ]
    for row in prov["pbp"]:
        lines.append(f"- pbp {row['season']}: `{row['sha256']}` ({row['rows']} rows)")
    lines += [
        "",
        "Assumptions checked in code on this run:",
        "",
        "- Fill counts use raw `temp`/`wind` before `build.py:170`. A missing raw value is never "
        "counted as observed.",
        "- Dome follows `roof in ('dome', 'closed')`. A missing `roof` is outdoor in that function. "
        "Those rows are counted inside the outdoor-missing class and also listed as `roof_missing`.",
        "- Arm S replaces weather only on the LightGBM test batch, from the 2016 warmup fold "
        "through 2025. Training rows keep historical filled weather. The stack is then "
        "`walk_forward_model_only` on that frame.",
        "- Arm D uses `feature_columns(False)` minus `temp` and `wind`.",
        "- No `Ensemble` object is constructed. `spread_line` and `market_*` are absent from the "
        "stack frame.",
        "- Kalman hyperparameters are the checked-in `models/kf_params.json` (read, not rewritten).",
        "- Extreme weather reuses `odds/report.py:75-84`: outdoor and (observed temp <= 32 F or "
        "observed wind >= 15 mph). A missing field does not trip its threshold.",
        "- Holm-Bonferroni uses m = 2 inside each reported family (Arm S vs V0 and Arm D vs V0). "
        "The global family is the only gating comparison this diagnosis defines, and it does not "
        "authorize a model change. Slice families are labelled non-gating.",
        "- Paired delta is arm log loss minus V0 log loss. A negative delta is a lower log loss "
        "than V0. Intervals are the 2.5 and 97.5 percentiles of 10,000 stratified 2-week block "
        "bootstrap means, seed 20260. The two-sided p-value is the p3.1 bootstrap p "
        "(`(count + 1) / (reps + 1)`, doubled, capped at 1).",
        "",
        "## Raw fill accounting",
        "",
        "Counts are games after `clean_schedules` (0 rows dropped on this drop). "
        "Rates are the count divided by the season's games. "
        f"Partial missingness (temp missing XOR wind missing), all seasons: "
        f"**{res['partial_missing_rows']}**.",
        "",
        "| season | n | dome/closed -> 70 F / 0 mph | outdoor both missing -> 58 F / 7 mph | outdoor both observed | temp missing only | wind missing only | roof missing | outdoor raw temp = 58 | outdoor raw wind = 7 | both raw = 58 and 7 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in res["fill_by_season"]:
        lines.append(
            "| {season} | {n} | {dome} | {miss} | {obs} | {t} | {w} | {roof} | {e58} | {e7} | {both} |".format(
                season=row["season"],
                n=row["n"],
                dome=_cell(row["dome_closed_filled_70_0"]),
                miss=_cell(row["outdoor_both_missing_filled_58_7"]),
                obs=_cell(row["outdoor_observed"]),
                t=_cell(row["outdoor_temp_missing_only"]),
                w=_cell(row["outdoor_wind_missing_only"]),
                roof=row["roof_missing_counted_outdoor"],
                e58=row["outdoor_temp_equals_58"],
                e7=row["outdoor_wind_equals_7"],
                both=row["outdoor_both_equal_58_and_7"],
            )
        )
    hist = res["fill_hist"]
    live = res["fill_2026"]
    lines += [
        "",
        f"2015-2025 pooled: n={hist['n']}, dome/closed filled {hist['dome_n']} "
        f"({hist['dome_rate']:.4f}), outdoor both missing {hist['miss_n']} ({hist['miss_rate']:.4f}), "
        f"outdoor both observed {hist['obs_n']} ({hist['obs_rate']:.4f}).",
        f"2026 raw schedules: n={live['n']}, played {live['played']}, dome/closed filled {live['dome_n']} "
        f"({live['dome_rate']:.4f}), outdoor both missing {live['miss_n']} ({live['miss_rate']:.4f}), "
        f"outdoor both observed {live['obs_n']} ({live['obs_rate']:.4f}), "
        f"roof missing (counted outdoor by `build.py`) {live['roof_missing']}.",
        "",
        "Outdoor games whose raw reading is exactly 58 F or exactly 7 mph are observed, not fills. "
        f"2015-2026: temp = 58 on {res['equals']['temp_58']} outdoor games, "
        f"wind = 7 on {res['equals']['wind_7']} outdoor games, "
        f"both on {res['equals']['both']} outdoor games. "
        "After `build.py`, `weather_known` stays 1 on those rows, so the site can tell them from a "
        "fill, and the model still sees the same 58 / 7 numbers.",
        "",
        "Dome or closed-roof games are forced to 70 F / 0 mph even if a raw reading exists. "
        f"Raw temp was present on {res['dome_with_raw_temp']} such games in this drop.",
        "",
        "### 2026 published snapshots and PIT",
        "",
        f"Snapshot files: {len(res['snapshots']['snapshots'])}. "
        f"Game rows across files (a game can appear in more than one snapshot): "
        f"{res['snapshots']['snapshot_games']}. "
        f"Dome {res['snapshots']['snapshot_dome']}, "
        f"outdoor with `weather_known` {res['snapshots']['snapshot_weather_known_outdoor']}, "
        f"outdoor with `weather_known` false {res['snapshots']['snapshot_weather_unknown_outdoor']}. "
        "On the unknown outdoor rows the published `temp_f` / `wind_mph` are null "
        "(`predict.py:316-317`) while LightGBM was served 58 F / 7 mph.",
        "",
        f"PIT weather JSONL records under `pit/2026`: {res['snapshots']['pit_weather_records']}. "
        f"observation_type values: {res['snapshots']['pit_observation_types']}. "
        "`predict.py` `build_frame` does not read them.",
        "",
        "| snapshot | week | n | dome | outdoor known | outdoor unknown |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for f in res["snapshots"]["snapshots"]:
        lines.append(
            f"| `{f['path']}` | {f['week']} | {f['n']} | {f['dome']} | "
            f"{f['weather_known_outdoor']} | {f['weather_unknown_outdoor']} |"
        )
    lines += [
        "",
        "## Delete-and-measure (`MODEL_ONLY`)",
        "",
        f"One PBP vintage, scoring frame n = {res['n']}. "
        f"V0 log loss {res['ll_v0']:.6f}. Arm S log loss {res['ll_s']:.6f}. "
        f"Arm D log loss {res['ll_d']:.6f}.",
        "",
        "Global Holm is over the two comparisons against V0 (m = 2). "
        "A slice Holm is the same formula on that slice only and is not a gate.",
        "",
        "| slice | gating | n | Arm S delta LL (95% CI) | Arm S p | Arm S Holm m=2 | Arm D delta LL (95% CI) | Arm D p | Arm D Holm m=2 |",
        "| --- | --- | ---: | --- | ---: | ---: | --- | ---: | ---: |",
    ]
    for sl in res["slices"]:
        lines.append(_slice_line(sl))
    lines += [
        "",
        "Scored-game class counts (raw, before fill), which are the slice denominators:",
        "",
    ]
    for key, n in res["scored_class_counts"].items():
        lines.append(f"- `{key}`: {n}")
    lines += [
        "",
        "## What this does not say",
        "",
        "Arm S does not estimate a point-in-time weather model. Arm D does not either. "
        "V0 is the historical pipeline, with the lookahead restriction above. "
        "No production change and no `P3.4` follow from these deltas.",
        "",
    ]
    return "\n".join(lines) + "\n"


def _cell(part: dict) -> str:
    return f"{part['n']} ({part['rate']:.3f})"


def _slice_line(sl: dict) -> str:
    s, d = sl["S"], sl["D"]
    if s["ci95"] is None:
        return f"| {sl['slice']} | {str(sl['gating']).lower()} | 0 |  |  |  |  |  |  |"
    slo, shi = s["ci95"]
    dlo, dhi = d["ci95"]
    return (
        f"| {sl['slice']} | {str(sl['gating']).lower()} | {s['n']} | "
        f"{s['delta_log_loss']:+.4f} [{slo:+.4f}, {shi:+.4f}] | {s['p_two_sided']:.4f} | "
        f"{sl['holm_m2']['S']:.4f} | "
        f"{d['delta_log_loss']:+.4f} [{dlo:+.4f}, {dhi:+.4f}] | {d['p_two_sided']:.4f} | "
        f"{sl['holm_m2']['D']:.4f} |"
    )


def pooled(flags: pd.DataFrame, seasons: range | list[int]) -> dict:
    g = flags[flags["season"].isin(list(seasons))]
    n = int(len(g))
    dome_n = int((g["class"] == "dome_closed_filled_70_0").sum())
    miss_n = int((g["class"] == "outdoor_both_missing_filled_58_7").sum())
    obs_n = int((g["class"] == "outdoor_observed").sum())
    return {
        "n": n,
        "played": int(g["played"].sum()),
        "dome_n": dome_n,
        "dome_rate": dome_n / n,
        "miss_n": miss_n,
        "miss_rate": miss_n / n,
        "obs_n": obs_n,
        "obs_rate": obs_n / n,
        "roof_missing": int(g["roof_missing"].sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()
    contract = assert_source_contract()
    manifest = load_manifest()
    cache_before = sha256_file(CACHE)
    clean = inputs_clean()
    raw, inj, team, qb = load_inputs()
    assert_no_synthetic(raw)
    games, flags = weather_table(raw)
    if flags["class"].isin(["outdoor_temp_missing_only", "outdoor_wind_missing_only"]).any():
        partial = int(
            flags["class"].isin(["outdoor_temp_missing_only", "outdoor_wind_missing_only"]).sum()
        )
    else:
        partial = 0
    print(f"fill rows {len(flags)} partial {partial}", flush=True)
    inj_counts = injury_counts(inj)
    feats = build_features(games, team, qb, inj_counts)
    # Confirm the fill matches the raw class on a sample of ids.
    merged = feats.merge(
        flags[["game_id", "class", "dome", "temp", "wind", "temp_missing", "wind_missing"]],
        on="game_id",
        suffixes=("", "_raw"),
    )
    dome_rows = merged["class"] == "dome_closed_filled_70_0"
    if not np.allclose(merged.loc[dome_rows, "temp"], 70.0) or not np.allclose(
        merged.loc[dome_rows, "wind"], 0.0
    ):
        raise SystemExit("dome fill is not 70/0")
    miss = merged["class"] == "outdoor_both_missing_filled_58_7"
    if not np.allclose(merged.loc[miss, "temp"], 58.0) or not np.allclose(
        merged.loc[miss, "wind"], 7.0
    ):
        raise SystemExit("outdoor missing fill is not 58/7")
    known = merged["class"] == "outdoor_observed"
    if not np.allclose(merged.loc[known, "temp"], merged.loc[known, "temp_raw"]):
        raise SystemExit("observed outdoor temp was overwritten")
    feats, _ = add_kf(feats, 2025, tune=True, stored=load_kf_params())
    base_cols = feature_columns(False)
    arm_d_cols = [c for c in base_cols if c not in ("temp", "wind")]
    if arm_d_cols == base_cols or "dome" not in arm_d_cols:
        raise SystemExit("Arm D column edit failed")
    print("fitting V0", flush=True)
    v0 = component_frame(feats, base_cols, serve=False)
    print("fitting Arm S", flush=True)
    arm_s = component_frame(feats, base_cols, serve=True)
    print("fitting Arm D", flush=True)
    arm_d = component_frame(feats, arm_d_cols, serve=False)
    compared = compare_arms(v0, arm_s, arm_d)
    frame = compared["frame"].merge(
        flags[
            [
                "game_id",
                "class",
                "extreme",
                "dome",
                "temp_missing",
                "wind_missing",
            ]
        ],
        on="game_id",
        how="left",
        validate="one_to_one",
    )
    if frame["class"].isna().any():
        raise SystemExit("scored game missing a raw weather class")
    masks = {
        "global": np.ones(len(frame), dtype=bool),
        "outdoor_observed": (frame["class"] == "outdoor_observed").to_numpy(),
        "outdoor_missing_filled": (frame["class"] == "outdoor_both_missing_filled_58_7").to_numpy(),
        "dome": frame["dome"].to_numpy(),
        "extreme_weather": frame["extreme"].to_numpy(),
    }
    slices = [eval_slice(frame, name, mask) for name, mask in masks.items()]
    for season in range(2018, 2026):
        slices.append(eval_slice(frame, f"season_{season}", (frame["season"] == season).to_numpy()))
    cache_after = sha256_file(CACHE)
    if cache_after != cache_before:
        raise SystemExit("baseline_components.parquet changed during the run")
    counts = frame["class"].value_counts().to_dict()
    counts["extreme_weather"] = int(frame["extreme"].sum())
    prov = {
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "inputs_clean_at_run": clean,
        "download_started_utc": manifest["download_started_utc"],
        "download_finished_utc": manifest["download_finished_utc"],
        "pbp_vintage_id": manifest["vintage_id"],
        "vintage_matches_reference": manifest["vintage_id"] == REFERENCE_VINTAGE,
        "reference_vintage": REFERENCE_VINTAGE,
        "baseline_components_sha256": cache_before,
        "baseline_components_untouched": cache_before == cache_after,
        "schedules_sha256": manifest["schedules_sha256"],
        "injuries_sha256": manifest["injuries_sha256"],
        "pbp": manifest["pbp"],
        "source_contract": contract,
    }
    hist = pooled(flags, range(2015, 2026))
    y2026 = pooled(flags, [2026])
    equals = flags[~flags["dome"]]
    result = {
        "provenance": prov,
        "partial_missing_rows": partial,
        "fill_by_season": season_fill_rows(flags),
        "fill_hist": hist,
        "fill_2026": y2026,
        "equals": {
            "temp_58": int(equals["temp_equals_58"].sum()),
            "wind_7": int(equals["wind_equals_7"].sum()),
            "both": int(equals["both_equal_defaults"].sum()),
        },
        "dome_with_raw_temp": int((flags["dome"] & ~flags["temp_missing"]).sum()),
        "snapshots": snapshot_accounting(),
        "n": int(len(frame)),
        "ll_v0": float(frame["ll_v0"].mean()),
        "ll_s": float(frame["ll_s"].mean()),
        "ll_d": float(frame["ll_d"].mean()),
        "slices": slices,
        "scored_class_counts": {k: int(v) for k, v in counts.items()},
    }
    text = render(result)
    if "\u2014" in text or "\u2013" in text:
        raise SystemExit("report contains a dash character banned by the project")
    if not args.no_write:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(text)
        print(f"wrote {REPORT}", flush=True)
    print(
        f"n={result['n']} ll_v0={result['ll_v0']:.6f} "
        f"S={slices[0]['S']['delta_log_loss']:+.4f} "
        f"D={slices[0]['D']['delta_log_loss']:+.4f} "
        f"clean={clean}",
        flush=True,
    )


if __name__ == "__main__":
    sys.exit(main())
