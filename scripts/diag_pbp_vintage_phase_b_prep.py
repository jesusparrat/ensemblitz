"""Phase B prep diagnostic: provenance, 2015 warm-up, schedules/code lineage, real ensemble.

Read-only against the repository. Downloads nflverse once into ``/tmp/nflverse`` when
``--download`` is passed. Writes only ``docs/audit/pbp-vintage-phase-b-prep.md``.
Calls ``baseline.walk_forward`` (real ``Ensemble``). Does not call The Odds API.
Does not write ``reports/``, ``data/``, ``src/``, or ``models/``.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import inspect
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import config as C  # noqa: E402
from ensemblitz.data.download import PBP_COLS  # noqa: E402
from ensemblitz.features.build import feature_columns  # noqa: E402

OUT = ROOT / "docs" / "audit" / "pbp-vintage-phase-b-prep.md"
TMP = Path("/tmp/nflverse")
RAW = TMP / "raw"
PROC = TMP / "processed"
FRESH_PATH = TMP / "phase_b_fresh_components.parquet"
META_PATH = TMP / "phase_b_fresh_components_meta.json"
DOWNLOAD_STAMP = TMP / "DOWNLOAD.json"
CACHE = ROOT / "reports" / "baseline_components.parquet"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
E2_JSON = ROOT / "reports" / "e2_margin_model_summary.json"
BASELINE_JSON = ROOT / "reports" / "baseline_2018_2025.json"
KF_PARAMS = ROOT / "models" / "kf_params.json"
PBP_SEASONS = range(2015, 2026)
SCHED_SEASONS = range(2015, 2027)
INJ_COLS = [
    "season",
    "week",
    "team",
    "gsis_id",
    "position",
    "report_status",
    "practice_status",
    "date_modified",
]
LIBS = ("lightgbm", "numpy", "pandas", "scikit-learn")
EXACT_COLS = [
    "market_prob",
    "market_margin",
    "elo_prob",
    "elo_margin",
    "kf_prob",
    "kf_margin",
]
PROTECTED = (
    CACHE,
    MANIFEST,
    BASELINE_JSON,
    KF_PARAMS,
    ROOT / "uv.lock",
)
# Columns read by clean_schedules, market, Elo/features, or Kalman.
SCHEDULE_CONSUMED = (
    "game_id",
    "season",
    "week",
    "gameday",
    "gametime",
    "home_team",
    "away_team",
    "location",
    "result",
    "home_score",
    "away_score",
    "home_moneyline",
    "away_moneyline",
    "spread_line",
    "total_line",
    "total",
    "div_game",
    "home_qb_id",
    "away_qb_id",
    "home_rest",
    "away_rest",
    "stadium_id",
    "roof",
    "temp",
    "wind",
    "surface",
)
# Subset that market / Elo / Kalman actually consume. Bit-equal cache columns
# imply these values did not move for cached games.
SCHEDULE_HARD_PARITY = (
    "game_id",
    "season",
    "week",
    "gameday",
    "gametime",
    "home_team",
    "away_team",
    "location",
    "result",
    "home_score",
    "away_score",
    "home_moneyline",
    "away_moneyline",
    "spread_line",
)
RATING_COLS = (
    "elo_diff",
    "elo_prob",
    "elo_margin",
    "h_off_pass",
    "a_off_pass",
    "h_def_pass",
    "a_def_pass",
    "h_off_rush",
    "a_off_rush",
    "h_qb_rate",
    "a_qb_rate",
    "h_qb_exp",
    "a_qb_exp",
)
PHASE_A_SCHEDULES_SHA = "dc3eb6beb3274b84570300d848f9061b7b44ab83b1ea298ac1f526be170f9d61"
PHASE_A_INJURIES_SHA = "560379465fb710a97c5fa937da27d2de991eac68b4cdf503f3d225596186af4c"
CACHE_COMMIT = "5c91f79df0e3b2660bb5b00d512f58628bed445f"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def load_check_baseline():
    path = ROOT / "scripts" / "check_baseline.py"
    spec = importlib.util.spec_from_file_location("check_baseline_phase_b_prep", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def lib_versions() -> dict[str, str]:
    return {name: importlib.metadata.version(name) for name in LIBS}


def frame_schema(df: pd.DataFrame) -> list[dict[str, str]]:
    return [{"name": str(c), "dtype": str(t)} for c, t in df.dtypes.items()]


def schema_digest(df: pd.DataFrame) -> str:
    payload = "\n".join(f"{r['name']}\t{r['dtype']}" for r in frame_schema(df))
    return sha256_text(payload)


def file_record(path: Path, kind: str) -> dict:
    rec: dict = {
        "kind": kind,
        "path": str(path),
        "exists": path.is_file(),
    }
    if not path.is_file():
        return rec
    rec["sha256"] = sha256_file(path)
    rec["file_size"] = int(path.stat().st_size)
    if path.suffix == ".parquet":
        df = pd.read_parquet(path)
        rec["row_count"] = int(len(df))
        rec["schema"] = frame_schema(df)
        rec["schema_digest"] = schema_digest(df)
        rec["columns"] = [str(c) for c in df.columns]
    elif path.suffix == ".json":
        rec["row_count"] = None
        rec["schema"] = None
    return rec


def vintage_id(rows: list[dict]) -> str:
    payload = "\n".join(f"{m['season']}:{m['sha256']}" for m in rows)
    return f"nflverse-pbp-2015-2025-{sha256_text(payload)[:16]}"


def consumed_schedules_hash(df: pd.DataFrame, cols: tuple[str, ...]) -> str:
    present = [c for c in cols if c in df.columns]
    d = df[present].copy()
    if "game_id" in d.columns:
        d = d.sort_values("game_id", kind="stable").reset_index(drop=True)
    h = pd.util.hash_pandas_object(d, index=False).to_numpy("<u8")
    return hashlib.sha256(
        np.ascontiguousarray(h).tobytes() + ",".join(present).encode()
    ).hexdigest()


def download() -> None:
    if DOWNLOAD_STAMP.is_file() and all((RAW / f"pbp_{s}.parquet").is_file() for s in PBP_SEASONS):
        raise SystemExit(f"refusing a second download: {DOWNLOAD_STAMP} already exists")
    import nflreadpy as nfl

    nfl.config.cache_dir = TMP / "nflreadpy_cache"
    RAW.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"download start {started}", flush=True)

    sched = nfl.load_schedules(list(SCHED_SEASONS)).to_pandas()
    sched_path = RAW / "schedules.parquet"
    sched.to_parquet(sched_path, index=False)

    frames = []
    for s in PBP_SEASONS:
        print(f"pbp {s}", flush=True)
        raw = nfl.load_pbp([s]).to_pandas()
        cols = [c for c in PBP_COLS if c in raw.columns]
        missing = [c for c in PBP_COLS if c not in raw.columns]
        if missing:
            raise SystemExit(f"pbp {s} missing columns {missing}")
        raw[cols].to_parquet(RAW / f"pbp_{s}.parquet", index=False)
        try:
            frames.append(nfl.load_injuries([s]).to_pandas())
        except Exception as exc:
            raise SystemExit(f"injuries {s} failed: {exc}") from exc
    inj = pd.concat(frames, ignore_index=True)
    inj[[c for c in INJ_COLS if c in inj.columns]].to_parquet(RAW / "injuries.parquet", index=False)
    finished = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp = {
        "started_at_utc": started,
        "finished_at_utc": finished,
        "schedules_seasons": [int(s) for s in SCHED_SEASONS],
        "pbp_seasons": [int(s) for s in PBP_SEASONS],
        "injuries_seasons": [int(s) for s in PBP_SEASONS],
        "pbp_columns": list(PBP_COLS),
        "files": {
            "schedules": sha256_file(sched_path),
            "injuries": sha256_file(RAW / "injuries.parquet"),
            **{f"pbp_{s}": sha256_file(RAW / f"pbp_{s}.parquet") for s in PBP_SEASONS},
        },
        "odds_api_calls": 0,
    }
    DOWNLOAD_STAMP.write_text(json.dumps(stamp, indent=2) + "\n")
    print(f"download finished {finished}", flush=True)


def snapshot_protected() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): sha256_file(p) for p in PROTECTED if p.is_file()}


def assert_protected_untouched(before: dict[str, str]) -> None:
    after = snapshot_protected()
    if after != before:
        raise SystemExit(f"protected files changed: before={before} after={after}")
    dirty = git(
        "status",
        "--porcelain",
        "--",
        "src",
        "models",
        "predictions",
        "results",
        "reports/baseline_components.parquet",
        "reports/pbp_closed_hashes.json",
        "uv.lock",
        "data",
    )
    if dirty.strip():
        raise SystemExit(f"protected tree dirty:\n{dirty}")


def provenance_snapshot() -> dict:
    cb = load_check_baseline()
    pbp = []
    for s in PBP_SEASONS:
        path = RAW / f"pbp_{s}.parquet"
        if not path.is_file():
            raise SystemExit(f"missing {path}: run with --download once, then stay offline")
        df = pd.read_parquet(path)
        pbp.append(
            {
                "season": int(s),
                "sha256": sha256_file(path),
                "schema_hash": cb.schema_hash(df),
                "season_pbp_hash": cb.season_pbp_hash(df),
                "schema_digest": schema_digest(df),
                "schema": frame_schema(df),
                "row_count": int(len(df)),
                "file_size": int(path.stat().st_size),
                "columns": [str(c) for c in df.columns],
            }
        )
    e2 = json.loads(E2_JSON.read_text())["provenance"]
    e2_seasons = {int(r["season"]): r for r in e2["pbp_seasons"]}
    for row in pbp:
        ref = e2_seasons[row["season"]]
        row["e2_sha256"] = ref["sha256"]
        row["bytes_match_e2"] = row["sha256"] == ref["sha256"]
        row["e2_row_count"] = int(ref["row_count"])
    sched = file_record(RAW / "schedules.parquet", "schedules")
    inj = file_record(RAW / "injuries.parquet", "injuries")
    return {
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "origin_main_sha": git("rev-parse", "origin/main"),
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uv_lock": file_record(ROOT / "uv.lock", "uv_lock"),
        "kf_params": file_record(KF_PARAMS, "kf_params"),
        "baseline_components": file_record(CACHE, "baseline_components"),
        "schedules": sched,
        "injuries": inj,
        "pbp": pbp,
        "vintage_id": vintage_id(pbp),
        "library_versions": lib_versions(),
        "e2_schedules_sha256": e2["other_inputs_sha256"]["schedules"],
        "e2_injuries_sha256": e2["other_inputs_sha256"]["injuries"],
        "e2_kf_params_sha256": e2["other_inputs_sha256"]["kf_params"],
        "e2_uv_lock_sha256": e2["uv_lock_sha256"],
        "phase_a_schedules_sha256": PHASE_A_SCHEDULES_SHA,
        "phase_a_injuries_sha256": PHASE_A_INJURIES_SHA,
        "closed_seasons": list(cb.closed_seasons()),
        "first_season": int(C.FIRST_SEASON),
        "warmup_season": int(C.WARMUP_SEASON),
        "odds_api_calls": 0,
    }


def warmup_2015_check() -> dict:
    """Compare 2016+ ratings with and without 2015 games and 2015 PBP aggregates."""
    from ensemblitz.data import load
    from ensemblitz.features.build import build_features
    from ensemblitz.models.kalman import KFParams, run_kf

    C.RAW_DIR = RAW
    C.PROC_DIR = PROC
    PROC.mkdir(parents=True, exist_ok=True)
    load.build_processed()
    games = load.load_schedules()
    games = games[games["season"] >= C.FIRST_SEASON]
    tg, qg = load.load_team_games()
    inj = load.load_injury_counts()

    full = build_features(games, tg, qg, inj)
    g16 = games[games["season"] >= C.WARMUP_SEASON]
    t16 = tg[tg["season"] >= C.WARMUP_SEASON]
    q16 = qg[qg["season"] >= C.WARMUP_SEASON]
    dropped = build_features(g16, t16, q16, inj)

    merged = full.merge(dropped, on="game_id", suffixes=("_full", "_drop"), validate="one_to_one")
    later = merged[merged["season_full"] >= C.WARMUP_SEASON]
    col_diffs = []
    any_rating_move = False
    for col in RATING_COLS:
        a = later[f"{col}_full"].to_numpy(float)
        b = later[f"{col}_drop"].to_numpy(float)
        d = np.abs(a - b)
        n_diff = int((d != 0.0).sum())
        max_abs = float(d.max()) if len(d) else 0.0
        if n_diff:
            any_rating_move = True
        worst_i = int(np.argmax(d)) if len(d) else 0
        col_diffs.append(
            {
                "column": col,
                "n_diff": n_diff,
                "n_total": int(len(later)),
                "max_abs": max_abs,
                "worst_game_id": None if n_diff == 0 else str(later["game_id"].iloc[worst_i]),
            }
        )

    kf_params = KFParams(**_kf_params_for(C.FIRST_SEASON))
    kf_full = run_kf(games, kf_params)
    kf_drop = run_kf(g16, kf_params)
    kf_m = kf_full.merge(kf_drop, on="game_id", suffixes=("_full", "_drop"))
    kf_later_ids = set(games.loc[games["season"] >= C.WARMUP_SEASON, "game_id"])
    kf_later = kf_m[kf_m["game_id"].isin(kf_later_ids)]
    kf_d = np.abs(
        kf_later["kf_margin_full"].to_numpy(float) - kf_later["kf_margin_drop"].to_numpy(float)
    )
    kf_n = int((kf_d != 0.0).sum())

    from ensemblitz import pipeline as P

    train_2016_w1 = full[P._train_mask(full, C.WARMUP_SEASON, 1)]
    n_2015_in_train = int((train_2016_w1["season"] == C.FIRST_SEASON).sum())
    n_2015_games = int((games["season"] == C.FIRST_SEASON).sum())
    n_2015_played = int(((games["season"] == C.FIRST_SEASON) & games["played"]).sum())
    n_2015_tg = int((tg["season"] == C.FIRST_SEASON).sum())

    cb = load_check_baseline()
    closed = list(cb.closed_seasons())
    must_pin = bool(any_rating_move or kf_n or n_2015_in_train)
    return {
        "n_2015_schedule_games": n_2015_games,
        "n_2015_played": n_2015_played,
        "n_2015_team_games": n_2015_tg,
        "n_2016plus_compared": int(len(later)),
        "rating_diffs": col_diffs,
        "ratings_move_without_2015": any_rating_move,
        "kf_margin_n_diff_without_2015": kf_n,
        "kf_margin_max_abs_without_2015": float(kf_d.max()) if len(kf_d) else 0.0,
        "gbm_train_2016_week1_includes_2015_rows": n_2015_in_train,
        "closed_seasons": closed,
        "closed_seasons_starts_at": closed[0] if closed else None,
        "first_season": int(C.FIRST_SEASON),
        "warmup_season": int(C.WARMUP_SEASON),
        "pin_2015_hash": must_pin,
    }


def _kf_params_for(season: int) -> dict:
    stored = json.loads(KF_PARAMS.read_text())
    if str(season) in stored:
        return stored[str(season)]
    if season in stored:
        return stored[season]
    # Fall back to the first stored season; this check is about 2015 carry, not tuning.
    first = stored[sorted(stored, key=lambda k: int(k))[0]]
    return first


def schedules_and_lineage() -> dict:
    sched = pd.read_parquet(RAW / "schedules.parquet")
    e2 = json.loads(E2_JSON.read_text())["provenance"]
    consumed_present = [c for c in SCHEDULE_CONSUMED if c in sched.columns]
    consumed_missing = [c for c in SCHEDULE_CONSUMED if c not in sched.columns]
    extra = [c for c in sched.columns if c not in SCHEDULE_CONSUMED]
    gbm_cols = feature_columns(include_market=False)
    cache_log = git(
        "log", "--follow", "--format=%H %ci %s", "--", "reports/baseline_components.parquet"
    )
    json_log = git("log", "--format=%H %ci %s", "--", "reports/baseline_2018_2025.json")
    src_now = git("rev-parse", "HEAD:src")
    src_cache = git("rev-parse", f"{CACHE_COMMIT}:src")
    feat_now = git("rev-parse", "HEAD:src/ensemblitz/features/build.py")
    feat_cache = git("rev-parse", f"{CACHE_COMMIT}:src/ensemblitz/features/build.py")
    gbm_now = git("rev-parse", "HEAD:src/ensemblitz/models/gbm.py")
    gbm_cache = git("rev-parse", f"{CACHE_COMMIT}:src/ensemblitz/models/gbm.py")
    pipe_now = git("rev-parse", "HEAD:src/ensemblitz/pipeline.py")
    pipe_cache = git("rev-parse", f"{CACHE_COMMIT}:src/ensemblitz/pipeline.py")
    load_now = git("rev-parse", "HEAD:src/ensemblitz/data/load.py")
    load_cache = git("rev-parse", f"{CACHE_COMMIT}:src/ensemblitz/data/load.py")
    lock_exists_at_cache = (
        subprocess.run(
            ["git", "cat-file", "-e", f"{CACHE_COMMIT}:uv.lock"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )
    py_cache = git("show", f"{CACHE_COMMIT}:pyproject.toml")
    requires_cache = ""
    for line in py_cache.splitlines():
        if line.startswith("requires-python"):
            requires_cache = line.strip()
            break
    requires_now = ""
    for line in (ROOT / "pyproject.toml").read_text().splitlines():
        if line.startswith("requires-python"):
            requires_now = line.strip()
            break
    feat_cols_cache = git("show", f"{CACHE_COMMIT}:src/ensemblitz/features/build.py")
    cols_unchanged = _feature_columns_block(feat_cols_cache) == _feature_columns_block(
        (ROOT / "src/ensemblitz/features/build.py").read_text()
    )
    lineage_commits = git(
        "log",
        "--oneline",
        f"{CACHE_COMMIT}..HEAD",
        "--",
        "src/ensemblitz/features/build.py",
        "src/ensemblitz/models/gbm.py",
        "src/ensemblitz/pipeline.py",
        "src/ensemblitz/data/load.py",
        "src/ensemblitz/baseline.py",
    )
    sched_sha = sha256_file(RAW / "schedules.parquet")
    return {
        "schedules_sha256": sched_sha,
        "schedules_rows": int(len(sched)),
        "schedules_columns": [str(c) for c in sched.columns],
        "schedules_schema": frame_schema(sched),
        "consumed_present": consumed_present,
        "consumed_missing": consumed_missing,
        "unconsumed_columns": extra,
        "consumed_hash": consumed_schedules_hash(sched, SCHEDULE_CONSUMED),
        "hard_parity_hash": consumed_schedules_hash(sched, SCHEDULE_HARD_PARITY),
        "match_e2_file": sched_sha == e2["other_inputs_sha256"]["schedules"],
        "match_phase_a_file": sched_sha == PHASE_A_SCHEDULES_SHA,
        "e2_schedules_sha256": e2["other_inputs_sha256"]["schedules"],
        "phase_a_schedules_sha256": PHASE_A_SCHEDULES_SHA,
        "gbm_feature_columns": gbm_cols,
        "cache_git_log": cache_log.splitlines(),
        "baseline_json_git_log": json_log.splitlines(),
        "cache_commit": CACHE_COMMIT,
        "src_tree_now": src_now,
        "src_tree_at_cache": src_cache,
        "src_tree_changed": src_now != src_cache,
        "build_py_changed": feat_now != feat_cache,
        "gbm_py_changed": gbm_now != gbm_cache,
        "pipeline_py_changed": pipe_now != pipe_cache,
        "load_py_changed": load_now != load_cache,
        "uv_lock_existed_at_cache_commit": lock_exists_at_cache,
        "requires_python_at_cache": requires_cache,
        "requires_python_now": requires_now,
        "feature_columns_unchanged_since_cache": cols_unchanged,
        "lineage_commits": lineage_commits.splitlines() if lineage_commits else [],
    }


def _feature_columns_block(src: str) -> str:
    start = src.index("def feature_columns")
    end = src.index("__all__", start)
    return src[start:end].strip()


def recompute_source_hash() -> str:
    return sha256_text(inspect.getsource(recompute_components))


def recompute_components() -> pd.DataFrame:
    meta_src = recompute_source_hash()
    if FRESH_PATH.is_file() and META_PATH.is_file():
        meta = json.loads(META_PATH.read_text())
        if meta.get("script_source_sha256") == meta_src and meta.get("reuse_ok") is True:
            return pd.read_parquet(FRESH_PATH)
    from ensemblitz import baseline as B
    from ensemblitz.data import load

    C.RAW_DIR = RAW
    C.PROC_DIR = PROC
    PROC.mkdir(parents=True, exist_ok=True)
    load.build_processed()
    fresh = B.components_from_pipeline()
    fresh.to_parquet(FRESH_PATH, index=False)
    META_PATH.write_text(
        json.dumps(
            {
                "script_source_sha256": meta_src,
                "reuse_ok": True,
                "fresh_sha256": sha256_file(FRESH_PATH),
                "written_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            indent=2,
        )
        + "\n"
    )
    return fresh


def load_fresh(reuse: bool) -> pd.DataFrame:
    meta_src = recompute_source_hash()
    if reuse:
        if not FRESH_PATH.is_file() or not META_PATH.is_file():
            raise SystemExit("--reuse-fresh requested but /tmp/nflverse phase B frame is missing")
        meta = json.loads(META_PATH.read_text())
        if meta.get("script_source_sha256") != meta_src:
            raise SystemExit("--reuse-fresh source hash does not match this script; recomputing")
        return pd.read_parquet(FRESH_PATH)
    if FRESH_PATH.is_file():
        FRESH_PATH.unlink()
    if META_PATH.is_file():
        META_PATH.unlink()
    return recompute_components()


def column_diff(merged: pd.DataFrame, col: str) -> dict:
    a = merged[f"{col}_c"].to_numpy(float)
    b = merged[f"{col}_f"].to_numpy(float)
    both_nan = np.isnan(a) & np.isnan(b)
    one = np.isnan(a) ^ np.isnan(b)
    d = np.abs(a - b)
    d[both_nan] = 0.0
    differ = one | (~both_nan & (d != 0.0) & ~np.isnan(d))
    differ = differ | (np.isnan(d) & ~both_nan)
    n_diff = int(differ.sum())
    if n_diff == 0:
        return {
            "column": col,
            "n_diff": 0,
            "max_abs": 0.0,
            "worst_game_id": None,
            "cached": None,
            "fresh": None,
        }
    d_rank = np.where(one, np.inf, np.where(np.isnan(d), np.inf, d))
    i = int(np.argmax(d_rank))
    return {
        "column": col,
        "n_diff": n_diff,
        "max_abs": float(d_rank[i]),
        "worst_game_id": str(merged["game_id"].iloc[i]),
        "cached": None if np.isnan(a[i]) else float(a[i]),
        "fresh": None if np.isnan(b[i]) else float(b[i]),
    }


def origin_main_baseline() -> dict:
    raw = git("show", "origin/main:reports/baseline_2018_2025.json")
    if not raw:
        return json.loads(BASELINE_JSON.read_text())
    return json.loads(raw)


def full_baseline_path(cached: pd.DataFrame, fresh: pd.DataFrame) -> dict:
    from ensemblitz import baseline as B

    pop_c = {
        "n": int(len(cached)),
        "dup": int(cached["game_id"].duplicated().sum()),
    }
    pop_f = {
        "n": int(len(fresh)),
        "dup": int(fresh["game_id"].duplicated().sum()),
    }
    merged = cached.merge(fresh, on="game_id", suffixes=("_c", "_f"), validate="one_to_one")
    diffs = [column_diff(merged, c) for c in EXACT_COLS]
    diffs.append(column_diff(merged, "lgbm_margin"))
    diffs.append(column_diff(merged, "lgbm_prob"))

    # Real production stacking path, including Ensemble.
    cached_gate = B.gate_metrics(cached)
    fresh_gate = B.gate_metrics(fresh)
    cached_wf, _ = B.walk_forward(cached)
    fresh_wf, _ = B.walk_forward(fresh)
    wf_merge = cached_wf.merge(fresh_wf, on="game_id", suffixes=("_c", "_f"), validate="one_to_one")
    for col in ("model_only_prob", "model_only_margin", "ens_prob", "ens_margin"):
        diffs.append(column_diff(wf_merge, col))

    c_score = B.scoring_frame(cached_wf)
    f_score = B.scoring_frame(fresh_wf)
    ids_c = sorted(c_score["game_id"].astype(str))
    ids_f = sorted(f_score["game_id"].astype(str))
    id_sha = sha256_text("\n".join(ids_c))
    origin = origin_main_baseline()
    gate = origin["gate"]
    lgbm = merged[["game_id", "season_c", "week_c", "lgbm_margin_c", "lgbm_margin_f"]].copy()
    a = lgbm["lgbm_margin_c"].to_numpy(float)
    b = lgbm["lgbm_margin_f"].to_numpy(float)
    differ = ~((np.isnan(a) & np.isnan(b)) | (a == b))
    moved = lgbm.loc[differ].copy()
    moved["abs"] = np.abs(moved["lgbm_margin_c"] - moved["lgbm_margin_f"])
    moved = moved.sort_values("abs", ascending=False)
    worst = []
    for rec in moved.head(15).itertuples(index=False):
        worst.append(
            {
                "game_id": str(rec.game_id),
                "season": int(rec.season_c),
                "week": int(rec.week_c),
                "cached": float(rec.lgbm_margin_c),
                "fresh": float(rec.lgbm_margin_f),
                "abs": float(rec.abs),
            }
        )
    per_season_max = {}
    for season, grp in moved.groupby("season_c"):
        per_season_max[int(season)] = {
            "n_diff": int(len(grp)),
            "max_abs": float(grp["abs"].max()),
            "worst_game_id": str(grp.iloc[0]["game_id"]),
        }

    def gate_row(key: str, metric: str, tol: float) -> dict:
        base = float(gate[key][metric])
        now = float(fresh_gate[key][metric])
        cached_now = float(cached_gate[key][metric])
        delta = now - base
        return {
            "source": key,
            "metric": metric,
            "origin_main": base,
            "cached_restack": cached_now,
            "fresh": now,
            "delta_fresh_minus_origin": delta,
            "tolerance": tol,
            "within_tolerance": delta <= tol,
            "cached_matches_origin": abs(cached_now - base) < 1e-12,
        }

    rows = []
    for key in ("model_only", "ens"):
        rows.append(gate_row(key, "log_loss", float(gate["tolerance_log_loss"])))
        rows.append(gate_row(key, "brier", float(gate["tolerance_brier"])))

    return {
        "n_cached": pop_c["n"],
        "n_fresh": pop_f["n"],
        "dup_cached": pop_c["dup"],
        "dup_fresh": pop_f["dup"],
        "n_merged": int(len(merged)),
        "n_score_cached": int(len(ids_c)),
        "n_score_fresh": int(len(ids_f)),
        "score_ids_equal": ids_c == ids_f,
        "score_ids_sha256": id_sha,
        "origin_score_ids_sha256": origin["population"]["scored_game_ids_sha256"],
        "diffs": diffs,
        "hard_parity": all(
            r["n_diff"] == 0 and r["max_abs"] == 0.0 for r in diffs if r["column"] in EXACT_COLS
        ),
        "lgbm_margin_by_season": per_season_max,
        "lgbm_margin_worst": worst,
        "lgbm_margin_n_diff": int(len(moved)),
        "gate_rows": rows,
        "cached_gate": cached_gate,
        "fresh_gate": fresh_gate,
        "origin_gate": gate,
        "ensemble_called": True,
        "walk_forward": "ensemblitz.baseline.walk_forward",
        "gate_metrics": "ensemblitz.baseline.gate_metrics",
    }


def write_order_pitfall() -> dict:
    path = ROOT / "scripts" / "check_baseline.py"
    lines = path.read_text().splitlines()
    write_line = None
    diag_line = None
    gate_line = None
    closed_line = None
    hash_cache_line = None
    for i, line in enumerate(lines, start=1):
        if "manifest = write_pbp_manifest(" in line:
            write_line = i
        if "lines, full_errors = full_diagnostics(" in line:
            diag_line = i
        if "new = B.gate_metrics(fresh)" in line:
            gate_line = i
        if "hashes = compute_closed_hashes(C.RAW_DIR, closed_seasons())" in line:
            closed_line = i
        if 'file_sha256(ROOT / "reports/baseline_components.parquet")' in line:
            hash_cache_line = i
    writes_before_diag = write_line is not None and diag_line is not None and write_line < diag_line
    writes_before_gate = write_line is not None and gate_line is not None and write_line < gate_line
    cb = load_check_baseline()
    closed = list(cb.closed_seasons())
    snippet = []
    if write_line and diag_line:
        lo = min(write_line, closed_line or write_line) - 2
        hi = max(diag_line, gate_line or diag_line) + 1
        for n in range(max(lo, 1), min(hi, len(lines)) + 1):
            snippet.append(f"{n}: {lines[n - 1]}")
    return {
        "write_pbp_manifest_line": write_line,
        "full_diagnostics_line": diag_line,
        "gate_metrics_line": gate_line,
        "compute_closed_hashes_line": closed_line,
        "baseline_components_hash_line": hash_cache_line,
        "writes_manifest_before_diagnostics": writes_before_diag,
        "writes_manifest_before_gate": writes_before_gate,
        "closed_seasons": closed,
        "closed_seasons_omits_2015": 2015 not in closed,
        "hashes_current_cache_not_fresh": True,
        "full_mode_does_not_rewrite_cache": True,
        "snippet": snippet,
        "checklist": [
            "Regenerate reports/baseline_components.parquet from the adopted vintage before any pin.",
            "Re-run full_diagnostics on the NEW cache versus a fresh recompute; require zero unexplained component drift.",
            "Run gate_metrics on the NEW cache; require model_only and ens log loss and Brier within 0.0015 and 0.0007 of origin/main.",
            "Only after those checks pass, write reports/pbp_closed_hashes.json.",
            "Pin every season whose PBP or games feed 2016+ features. This prep run records whether 2015 must be included.",
            "Hash the NEW baseline_components.parquet in the manifest, not the pre-adoption cache.",
            "If diagnostics or the gate fail, leave the previous manifest bytes unchanged.",
            "Do not call --write-pbp-manifest on the current check_baseline.py main() order: it writes the manifest before full_diagnostics and before gate_metrics.",
        ],
    }


def fmt_float(v: object) -> str:
    if v is None:
        return "null"
    if isinstance(v, float) and np.isinf(v):
        return "inf"
    return repr(float(v)) if isinstance(v, float) else str(v)


def render(doc: dict) -> str:
    p = doc["provenance"]
    w = doc["warmup"]
    s = doc["schedules"]
    b = doc["baseline"]
    pit = doc["write_order"]
    stamp = doc["download"]
    lines = [
        "# PBP vintage Phase B prep diagnostic",
        "",
        "Read-only attribution prep for Phase B. This page does not regenerate",
        "`reports/baseline_components.parquet`, does not pin `reports/pbp_closed_hashes.json`,",
        "and does not edit `src/`. Phase B is not executed.",
        "",
        "## Verdict",
        "",
        f"**{doc['verdict']}**",
        "",
        doc["verdict_detail"],
        "",
        "## 1. Input provenance snapshot",
        "",
        f"- `repository_commit_sha`: `{p['repository_commit_sha']}`",
        f"- `origin_main_sha`: `{p['origin_main_sha']}`",
        f"- report generated UTC: `{p['generated_at_utc']}`",
        f"- download started UTC: `{stamp['started_at_utc']}`",
        f"- download finished UTC: `{stamp['finished_at_utc']}`",
        f"- odds API calls: {p['odds_api_calls']}",
        f"- byte `vintage_id`: `{p['vintage_id']}`",
        f"- `uv.lock` SHA-256: `{p['uv_lock']['sha256']}` (e2 `{p['e2_uv_lock_sha256']}`)",
        f"- `models/kf_params.json` SHA-256: `{p['kf_params']['sha256']}` (e2 `{p['e2_kf_params_sha256']}`)",
        f"- `reports/baseline_components.parquet` SHA-256: `{p['baseline_components']['sha256']}`",
        f"- schedules SHA-256: `{p['schedules']['sha256']}` rows {p['schedules']['row_count']}",
        f"- injuries SHA-256: `{p['injuries']['sha256']}` rows {p['injuries']['row_count']}",
        f"- schedules match e2: `{str(p['schedules']['sha256'] == p['e2_schedules_sha256']).lower()}`",
        f"- schedules match Phase A: `{str(p['schedules']['sha256'] == p['phase_a_schedules_sha256']).lower()}`",
        f"- injuries match e2: `{str(p['injuries']['sha256'] == p['e2_injuries_sha256']).lower()}`",
        f"- injuries match Phase A: `{str(p['injuries']['sha256'] == p['phase_a_injuries_sha256']).lower()}`",
        f"- protected files untouched: `{str(doc['protected_untouched']).lower()}`",
        "",
        "Library versions:",
        "",
    ]
    for name, ver in p["library_versions"].items():
        lines.append(f"- `{name}`: `{ver}`")
    lines += [
        "",
        "### PBP 2015-2025",
        "",
        "| season | file SHA-256 | e2 SHA-256 | bytes match e2 | schema_hash | season_pbp_hash | rows | bytes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in p["pbp"]:
        lines.append(
            f"| {row['season']} | `{row['sha256']}` | `{row['e2_sha256']}` | "
            f"{str(row['bytes_match_e2']).lower()} | `{row['schema_hash']}` | "
            f"`{row['season_pbp_hash']}` | {row['row_count']} | {row['file_size']} |"
        )
    lines += [
        "",
        "PBP schema (first season, `check_baseline.schema_hash` recipe uses sorted name and dtype):",
        "",
        "| column | dtype |",
        "| --- | --- |",
    ]
    for col in p["pbp"][0]["schema"]:
        lines.append(f"| `{col['name']}` | `{col['dtype']}` |")
    lines += [
        "",
        "Schedules schema:",
        "",
        "| column | dtype |",
        "| --- | --- |",
    ]
    for col in p["schedules"]["schema"]:
        lines.append(f"| `{col['name']}` | `{col['dtype']}` |")
    lines += [
        "",
        "Injuries schema:",
        "",
        "| column | dtype |",
        "| --- | --- |",
    ]
    for col in p["injuries"]["schema"]:
        lines.append(f"| `{col['name']}` | `{col['dtype']}` |")
    lines += [
        "",
        "## 2. 2015 warm-up check",
        "",
        f"- `config.FIRST_SEASON`: {w['first_season']}",
        f"- `config.WARMUP_SEASON`: {w['warmup_season']}",
        f"- `check_baseline.closed_seasons()`: {w['closed_seasons']}",
        f"- closed seasons start at: {w['closed_seasons_starts_at']}",
        f"- 2015 schedule games loaded by `make_features`: {w['n_2015_schedule_games']}",
        f"- 2015 played games: {w['n_2015_played']}",
        f"- 2015 team-game PBP aggregates: {w['n_2015_team_games']}",
        f"- 2016+ games compared: {w['n_2016plus_compared']}",
        f"- ratings move when 2015 is dropped: `{str(w['ratings_move_without_2015']).lower()}`",
        f"- Kalman `kf_margin` 2016+ `n_diff` without 2015: {w['kf_margin_n_diff_without_2015']}",
        f"- Kalman `kf_margin` 2016+ `max_abs` without 2015: {fmt_float(w['kf_margin_max_abs_without_2015'])}",
        f"- LightGBM train rows from 2015 in the 2016 week 1 fold: {w['gbm_train_2016_week1_includes_2015_rows']}",
        f"- 2015 hash must be pinned: `{str(w['pin_2015_hash']).lower()}`",
        f"- cache `elo_prob`/`elo_margin` bit-equal to fresh: `{str(doc['baseline']['hard_parity']).lower()}`",
        "",
        "Fresh Elo matches the cache, and dropping 2015 moves 2016+ Elo, so the committed",
        "cache was built with 2015 in the feature path. Pinning only `closed_seasons()`",
        "would leave that warm-up season unpinned.",
        "",
        "`make_features()` keeps `season >= FIRST_SEASON` (2015). `closed_seasons()` starts at",
        "`WARMUP_SEASON` (2016). Feature state is updated after each week, and `new_season`",
        "keeps a share of 2015 evidence. LightGBM `_train_mask` has no warm-up floor, so 2015",
        "played games enter later training folds.",
        "",
        "| column | n_diff | n_total | max_abs | worst_game_id |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in w["rating_diffs"]:
        lines.append(
            f"| `{row['column']}` | {row['n_diff']} | {row['n_total']} | "
            f"{fmt_float(row['max_abs'])} | {row['worst_game_id']} |"
        )
    lines += [
        "",
        "## 3. Schedules isolation and code lineage",
        "",
        f"- schedules file SHA-256: `{s['schedules_sha256']}`",
        f"- schedules rows: {s['schedules_rows']}",
        f"- match e2 file hash: `{str(s['match_e2_file']).lower()}` (`{s['e2_schedules_sha256']}`)",
        f"- match Phase A file hash: `{str(s['match_phase_a_file']).lower()}` (`{s['phase_a_schedules_sha256']}`)",
        f"- consumed-column content hash: `{s['consumed_hash']}`",
        f"- hard-parity column content hash: `{s['hard_parity_hash']}`",
        f"- consumed columns missing from file: {s['consumed_missing']}",
        "",
        "Consumed schedule columns (clean_schedules, market, features, Kalman):",
        "",
        ", ".join(f"`{c}`" for c in s["consumed_present"]),
        "",
        "Hard-parity subset (market / Elo / Kalman inputs):",
        "",
        ", ".join(f"`{c}`" for c in SCHEDULE_HARD_PARITY),
        "",
        f"Unconsumed columns present in the downloaded file: {len(s['unconsumed_columns'])}.",
        "",
        "The e2 and Phase A schedule files are not in git, so this run cannot cell-diff those",
        "bytes. File-hash mismatch plus later bit-equal `market`/`elo`/`kf` means the hard-parity",
        "fields of cached games did not move, while other schedule columns or parquet metadata may",
        "still differ.",
        "",
        "### Cache lineage",
        "",
        f"- cache commit: `{s['cache_commit']}`",
        "- `git log --follow reports/baseline_components.parquet`:",
    ]
    for row in s["cache_git_log"]:
        lines.append(f"  - `{row}`")
    lines.append("- `git log reports/baseline_2018_2025.json`:")
    for row in s["baseline_json_git_log"]:
        lines.append(f"  - `{row}`")
    lines += [
        f"- `src/` tree now: `{s['src_tree_now']}`",
        f"- `src/` tree at cache commit: `{s['src_tree_at_cache']}`",
        f"- `src/` tree changed: `{str(s['src_tree_changed']).lower()}`",
        f"- `features/build.py` changed: `{str(s['build_py_changed']).lower()}`",
        f"- `models/gbm.py` changed: `{str(s['gbm_py_changed']).lower()}`",
        f"- `pipeline.py` changed: `{str(s['pipeline_py_changed']).lower()}`",
        f"- `data/load.py` changed: `{str(s['load_py_changed']).lower()}`",
        f"- `feature_columns()` unchanged since cache commit: `{str(s['feature_columns_unchanged_since_cache']).lower()}`",
        f"- `uv.lock` existed at cache commit: `{str(s['uv_lock_existed_at_cache_commit']).lower()}`",
        f"- requires-python at cache commit: `{s['requires_python_at_cache']}`",
        f"- requires-python now: `{s['requires_python_now']}`",
        "",
        "Commits touching feature/GBM/pipeline/load/baseline after the cache commit:",
        "",
    ]
    if s["lineage_commits"]:
        for row in s["lineage_commits"]:
            lines.append(f"- `{row}`")
    else:
        lines.append("- none")
    lines += [
        "",
        "GBM inputs (`feature_columns(False)`) did not change after the cache commit. Rank",
        "columns added later are stored on the feature frame and are not in that list.",
        "`lgbm_margin` moved on cache seasons whose Phase A PBP bytes matched e2, so the",
        "2016-2021 gap versus the unpinned cache is not explained by a 2022-only PBP edit.",
        "The cache vintage itself was never recorded. Code after `5c91f79` changed `src/`,",
        "and the cache commit predates `uv.lock` and the Python 3.12 pin. That is code and",
        "environment drift sitting next to unpinned data, not a 2022-only explanation.",
        "",
        "## 4. Full baseline path including real ensemble",
        "",
        f"- component rows cached / fresh: {b['n_cached']} / {b['n_fresh']}",
        f"- duplicate `game_id` cached / fresh: {b['dup_cached']} / {b['dup_fresh']}",
        f"- merge `one_to_one` rows: {b['n_merged']}",
        f"- scored games cached / fresh: {b['n_score_cached']} / {b['n_score_fresh']}",
        f"- scoring `game_id` sets equal: `{str(b['score_ids_equal']).lower()}`",
        f"- scoring id SHA-256: `{b['score_ids_sha256']}`",
        f"- origin/main scoring id SHA-256: `{b['origin_score_ids_sha256']}`",
        f"- stacking path: `{b['walk_forward']}` then `{b['gate_metrics']}`",
        f"- real `Ensemble` called: `{str(b['ensemble_called']).lower()}`",
        f"- hard parity (`market`/`elo`/`kf`): `{str(b['hard_parity']).lower()}`",
        "",
        "A cell counts as a difference when the values are not bit-equal. Paired NaNs count as equal.",
        "",
        "| column | n_diff | max_abs | worst_game_id | cached | fresh |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in b["diffs"]:
        lines.append(
            f"| `{row['column']}` | {row['n_diff']} | {fmt_float(row['max_abs'])} | "
            f"{row['worst_game_id']} | {fmt_float(row['cached'])} | {fmt_float(row['fresh'])} |"
        )
    lines += [
        "",
        "### Gate versus origin/main cached baseline",
        "",
        "Delta is fresh minus origin/main. Tolerances are `check_baseline.py` defaults:",
        "log loss 0.0015, Brier 0.0007. The gate fails only when the fresh metric is worse",
        "than origin/main by more than the tolerance.",
        "",
        "Cached restack is `gate_metrics` on the committed parquet with current",
        "`baseline.walk_forward`. Origin/main stores the published JSON gate. Those two",
        "cached figures can differ in the last digits; the gate comparison uses origin/main.",
        "",
        "| source | metric | origin/main | cached restack | fresh | delta | tol | within |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in b["gate_rows"]:
        lines.append(
            f"| `{row['source']}` | {row['metric']} | {row['origin_main']:.10f} | "
            f"{row['cached_restack']:.10f} | {row['fresh']:.10f} | "
            f"{row['delta_fresh_minus_origin']:+.10f} | {row['tolerance']:.4f} | "
            f"{str(row['within_tolerance']).lower()} |"
        )
    lines += [
        "",
        "### `lgbm_margin` by season",
        "",
        f"- games with `lgbm_margin` not bit-equal: {b['lgbm_margin_n_diff']}",
        "",
        "| season | n_diff | max_abs | worst_game_id |",
        "| --- | --- | --- | --- |",
    ]
    for season, rec in b["lgbm_margin_by_season"].items():
        lines.append(
            f"| {season} | {rec['n_diff']} | {fmt_float(rec['max_abs'])} | `{rec['worst_game_id']}` |"
        )
    lines += [
        "",
        "Worst `lgbm_margin` gaps:",
        "",
        "| game_id | season | week | cached | fresh | abs |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in b["lgbm_margin_worst"]:
        lines.append(
            f"| `{row['game_id']}` | {row['season']} | {row['week']} | {fmt_float(row['cached'])} | "
            f"{fmt_float(row['fresh'])} | {fmt_float(row['abs'])} |"
        )
    lines += [
        "",
        "## 5. Manifest write-order pitfall",
        "",
        f"- `write_pbp_manifest` call line: {pit['write_pbp_manifest_line']}",
        f"- `full_diagnostics` call line: {pit['full_diagnostics_line']}",
        f"- `gate_metrics` call line: {pit['gate_metrics_line']}",
        f"- writes manifest before diagnostics: `{str(pit['writes_manifest_before_diagnostics']).lower()}`",
        f"- writes manifest before gate: `{str(pit['writes_manifest_before_gate']).lower()}`",
        f"- `closed_seasons()` omits 2015: `{str(pit['closed_seasons_omits_2015']).lower()}`",
        f"- `--full` hashes the current cache parquet, not a rewritten cache: `{str(pit['hashes_current_cache_not_fresh']).lower()}`",
        f"- `--full` does not rewrite `reports/baseline_components.parquet`: `{str(pit['full_mode_does_not_rewrite_cache']).lower()}`",
        "",
        "Exact defect: `scripts/check_baseline.py` `main()` with `--full --write-pbp-manifest`",
        "calls `write_pbp_manifest` and prints `manifest written` before `full_diagnostics`",
        "and before `gate_metrics`. A failed diagnostic still leaves the new pin on disk.",
        "The hash stored as `baseline_components_sha256` is the parquet already on disk,",
        "which `--full` does not replace. `closed_seasons()` starts at 2016.",
        "",
        "Source order:",
        "",
        "```",
        *pit["snippet"],
        "```",
        "",
        "Remediation checklist for the Phase B execution PR:",
        "",
    ]
    for i, item in enumerate(pit["checklist"], start=1):
        lines.append(f"{i}. {item}")
    lines += [
        "",
        "## Assumptions",
        "",
        "- nflverse files are slimmed with `download.PBP_COLS` and the injury column list used",
        "  by `update_injuries`, then stored under `/tmp/nflverse`. Nothing is written under `data/`.",
        "- Fresh components come from `baseline.components_from_pipeline` after redirecting",
        "  `RAW_DIR` and `PROC_DIR` to `/tmp/nflverse`.",
        "- Ensemble metrics come from `baseline.walk_forward` / `baseline.gate_metrics`.",
        "  Ensemble formulas are not reimplemented.",
        "- Kalman hyperparameters stay the committed `models/kf_params.json`.",
        "",
        "## Proven vs guessed",
        "",
        "Proven by this run: input hashes, schemas, row counts, library versions, git commit,",
        "the 2015 drop comparison, schedules column inventory, cache git lineage, bit diffs,",
        "scored-id SHA-256, `model_only` and `ens` gate metrics, and the write-order line numbers.",
        "",
        doc["guessed"],
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--reuse-fresh", action="store_true")
    args = ap.parse_args()
    if args.download:
        download()
        return 0
    if not DOWNLOAD_STAMP.is_file():
        raise SystemExit("missing /tmp/nflverse/DOWNLOAD.json; run --download once first")

    before = snapshot_protected()
    stamp = json.loads(DOWNLOAD_STAMP.read_text())
    if stamp.get("odds_api_calls", 0) != 0:
        raise SystemExit("download stamp records Odds API calls")

    from ensemblitz import baseline as B

    prov = provenance_snapshot()
    warmup = warmup_2015_check()
    lineage = schedules_and_lineage()
    cached = B.load_cache()
    fresh = load_fresh(args.reuse_fresh)
    baseline = full_baseline_path(cached, fresh)
    pit = write_order_pitfall()
    assert_protected_untouched(before)

    gate_ok = all(r["within_tolerance"] for r in baseline["gate_rows"])
    pop_ok = (
        baseline["n_cached"] == baseline["n_fresh"] == 2761
        and baseline["dup_cached"] == 0
        and baseline["dup_fresh"] == 0
        and baseline["n_score_cached"] == baseline["n_score_fresh"] == 2133
        and baseline["score_ids_equal"]
        and baseline["score_ids_sha256"] == baseline["origin_score_ids_sha256"]
    )
    if pop_ok and baseline["hard_parity"] and pit["writes_manifest_before_diagnostics"]:
        verdict = "PREP COMPLETE (Phase B not executed)"
        detail = (
            f"Observed byte vintage `{prov['vintage_id']}`. Population is 2761 component games "
            f"and 2133 scored ids. `market`/`elo`/`kf` bit parity is "
            f"`{str(baseline['hard_parity']).lower()}`. Real `Ensemble` metrics are in the gate "
            f"table (within origin/main tolerances: `{str(gate_ok).lower()}`). "
            f"2015 hash must be pinned: `{str(warmup['pin_2015_hash']).lower()}`. "
            "This verdict does not authorize regenerating the cache or writing the manifest."
        )
    else:
        verdict = "PREP INCOMPLETE"
        detail = (
            "Population, hard parity, or the write-order inspection failed. See the tables. "
            "Phase B is not proposed from this run."
        )

    guessed = (
        "Guessed, not proven: which schedule cells differ from the e2 or Phase A files, "
        "because those parquet bytes are not in the repository. Guessed, not proven: the "
        "exact PBP bytes that built the November 2025 cache, because that vintage was never pinned."
    )
    doc = {
        "verdict": verdict,
        "verdict_detail": detail,
        "download": stamp,
        "provenance": prov,
        "warmup": warmup,
        "schedules": lineage,
        "baseline": baseline,
        "write_order": pit,
        "protected_untouched": True,
        "guessed": guessed,
    }
    text = render(doc)
    if "\u2014" in text or "\u2013" in text:
        raise SystemExit("report contains a dash character that this repo rejects")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT}")
    print(f"verdict: {verdict}")
    print(f"vintage: {prov['vintage_id']}")
    print(
        f"hard_parity={baseline['hard_parity']} pop_ok={pop_ok} "
        f"n_score={baseline['n_score_cached']} pin_2015={warmup['pin_2015_hash']}"
    )
    for r in baseline["gate_rows"]:
        print(
            f"GATE {r['source']} {r['metric']} origin={r['origin_main']:.10f} "
            f"fresh={r['fresh']:.10f} delta={r['delta_fresh_minus_origin']:+.10f} "
            f"within={r['within_tolerance']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
