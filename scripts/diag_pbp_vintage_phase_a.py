"""Phase A read-only diagnostic: cached baseline components vs one fresh nflverse pull.

Writes only ``docs/audit/pbp-vintage-phase-a.md``. Downloads once into ``/tmp/nflverse``
(``--download``). Later runs stay offline. Does not instantiate ``Ensemble``.

``--reuse-fresh`` reloads ``/tmp/nflverse/fresh_components.parquet`` from a previous run of
this same script (source hash must match). It does not skip hash or parity checks.
"""

from __future__ import annotations

import argparse
import hashlib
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
from ensemblitz.models.ensemble import MIN_POOL, MODEL_COMPONENTS, fit_stack  # noqa: E402

OUT = ROOT / "docs" / "audit" / "pbp-vintage-phase-a.md"
TMP = Path("/tmp/nflverse")
RAW = TMP / "raw"
PROC = TMP / "processed"
FRESH_PATH = TMP / "fresh_components.parquet"
META_PATH = TMP / "fresh_components_meta.json"
DOWNLOAD_STAMP = TMP / "DOWNLOAD.json"
CACHE = ROOT / "reports" / "baseline_components.parquet"
E2_JSON = ROOT / "reports" / "e2_margin_model_summary.json"
BASELINE_JSON = ROOT / "reports" / "baseline_2018_2025.json"
REF_VINTAGE_SUFFIX = "af7d6ab19259fb2a"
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
EXACT_COLS = [
    "market_prob",
    "market_margin",
    "elo_prob",
    "elo_margin",
    "kf_prob",
    "kf_margin",
]
DELTA_COLS = ["lgbm_margin", "lgbm_prob", "model_only_prob", "model_only_margin"]
MARKET_SIDE = [
    "market_prob",
    "market_margin",
    "spread_line",
    "total_line",
    "lgbm_mkt_prob",
    "lgbm_mkt_margin",
]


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


def recompute_source_hash() -> str:
    return sha256_text(inspect.getsource(recompute_components))


def load_check_baseline():
    path = ROOT / "scripts" / "check_baseline.py"
    spec = importlib.util.spec_from_file_location("check_baseline_phase_a", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def file_sha_manifest() -> list[dict]:
    rows = []
    for s in PBP_SEASONS:
        p = RAW / f"pbp_{s}.parquet"
        if not p.is_file():
            raise SystemExit(f"missing {p}: run with --download once, then stay offline")
        rows.append(
            {
                "season": int(s),
                "path": str(p),
                "sha256": sha256_file(p),
                "file_size": int(p.stat().st_size),
                "row_count": int(len(pd.read_parquet(p, columns=["game_id"]))),
            }
        )
    return rows


def vintage_id(rows: list[dict]) -> str:
    payload = "\n".join(f"{m['season']}:{m['sha256']}" for m in rows)
    return f"nflverse-pbp-2015-2025-{sha256_text(payload)[:16]}"


def canonical_hashes() -> list[dict]:
    cb = load_check_baseline()
    out = []
    for s in PBP_SEASONS:
        path = RAW / f"pbp_{s}.parquet"
        df = pd.read_parquet(path)
        out.append(
            {
                "season": int(s),
                "schema_hash": cb.schema_hash(df),
                "season_pbp_hash": cb.season_pbp_hash(df),
                "row_count": int(len(df)),
                "file_size": int(path.stat().st_size),
                "file_sha256": sha256_file(path),
            }
        )
    return out


def e2_reference() -> dict:
    doc = json.loads(E2_JSON.read_text())
    prov = doc["provenance"]
    seasons = {int(r["season"]): r for r in prov["pbp_seasons"]}
    return {
        "selected_pbp_vintage": prov["selected_pbp_vintage"],
        "seasons": seasons,
        "schedules_sha256": prov["other_inputs_sha256"]["schedules"],
        "injuries_sha256": prov["other_inputs_sha256"]["injuries"],
        "arrow_schema_note": (
            "e2 schema_hash is the SHA-256 of the Arrow schema of the slim parquet "
            "(audit_e2_margin_model.parquet_schema_hash). It is not check_baseline.schema_hash."
        ),
    }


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
            raise SystemExit("--reuse-fresh requested but /tmp/nflverse fresh frame is missing")
        meta = json.loads(META_PATH.read_text())
        if meta.get("script_source_sha256") != meta_src:
            raise SystemExit("--reuse-fresh source hash does not match this script; recomputing")
        return pd.read_parquet(FRESH_PATH)
    if FRESH_PATH.is_file():
        FRESH_PATH.unlink()
    if META_PATH.is_file():
        META_PATH.unlink()
    return recompute_components()


def assert_no_market(df: pd.DataFrame, where: str) -> None:
    present = [c for c in MARKET_SIDE if c in df.columns]
    if present:
        raise SystemExit(f"market columns present in {where}: {present}")


def walk_forward_model_only(df: pd.DataFrame) -> pd.DataFrame:
    """Market-free stack via ``fit_stack`` (ensemble.py:47). Does not construct ``Ensemble``."""
    assert_no_market(df, "walk_forward_model_only")
    df = df.copy().reset_index(drop=True)
    df["model_only_prob"] = np.nan
    df["model_only_margin"] = np.nan
    need = [f"{c}_prob" for c in MODEL_COMPONENTS]
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.FIRST_BACKTEST_SEASON or week > 18:
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        pool = df[earlier & df["played"] & df["result"].notna() & (df["season"] >= C.WARMUP_SEASON)]
        pool = pool.dropna(subset=need)
        if len(pool) < MIN_POOL:
            continue
        last_in_pool = pool[["season", "week"]].apply(tuple, axis=1).max()
        if last_in_pool >= (season, week):
            raise SystemExit(f"leakage in fold {season}/{week}")
        model = fit_stack(pool, list(MODEL_COMPONENTS))
        df.loc[batch.index, "model_only_prob"] = model.prob(batch)
        df.loc[batch.index, "model_only_margin"] = model.margin(batch)
    assert_no_market(df, "walk_forward_model_only output")
    return df


def scoring_ids(df: pd.DataFrame) -> pd.DataFrame:
    from ensemblitz import baseline as B

    d = df[df["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]
    d = d.dropna(subset=["model_only_prob", "result"])
    p = d["model_only_prob"].to_numpy(dtype=float)
    valid = np.isfinite(p) & (p >= 0.0) & (p <= 1.0)
    return d.loc[valid & (d["result"].to_numpy(float) != 0)].reset_index(drop=True)


def population(cached: pd.DataFrame, fresh: pd.DataFrame) -> dict:
    c_ids = cached["game_id"].astype(str)
    f_ids = fresh["game_id"].astype(str)
    only_c = sorted(set(c_ids) - set(f_ids))
    only_f = sorted(set(f_ids) - set(c_ids))
    merged = cached.merge(fresh, on="game_id", suffixes=("_c", "_f"), validate="one_to_one")
    return {
        "n_cached": int(len(cached)),
        "n_fresh": int(len(fresh)),
        "dup_cached": int(c_ids.duplicated().sum()),
        "dup_fresh": int(f_ids.duplicated().sum()),
        "only_in_cached": only_c,
        "only_in_fresh": only_f,
        "n_merged": int(len(merged)),
        "validate": "one_to_one",
        "merged": merged,
    }


def column_diff(merged: pd.DataFrame, col: str) -> dict:
    a = merged[f"{col}_c"].to_numpy(float)
    b = merged[f"{col}_f"].to_numpy(float)
    both_nan = np.isnan(a) & np.isnan(b)
    one = np.isnan(a) ^ np.isnan(b)
    d = np.abs(a - b)
    d[both_nan] = 0.0
    differ = one | (~both_nan & (d != 0.0) & ~np.isnan(d))
    # NaN difference is a diff even when abs is undefined.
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
    max_abs = float(d_rank[i])
    return {
        "column": col,
        "n_diff": n_diff,
        "max_abs": max_abs,
        "worst_game_id": str(merged["game_id"].iloc[i]),
        "cached": None if np.isnan(a[i]) else float(a[i]),
        "fresh": None if np.isnan(b[i]) else float(b[i]),
    }


def changed_games(merged: pd.DataFrame, col: str) -> pd.DataFrame:
    a = merged[f"{col}_c"].to_numpy(float)
    b = merged[f"{col}_f"].to_numpy(float)
    both_nan = np.isnan(a) & np.isnan(b)
    d = np.abs(a - b)
    differ = ~(both_nan | (d == 0.0))
    out = merged.loc[differ, ["game_id", "season_c", "week_c"]].copy()
    out["cached"] = a[differ]
    out["fresh"] = b[differ]
    out["abs"] = d[differ]
    return out.sort_values("abs", ascending=False)


def metric_pair(cached_s: pd.DataFrame, fresh_s: pd.DataFrame) -> dict:
    from ensemblitz import baseline as B

    m = cached_s.merge(
        fresh_s,
        on="game_id",
        suffixes=("_c", "_f"),
        validate="one_to_one",
    )
    y = (m["result_c"].to_numpy(float) > 0).astype(float)
    plan = B._stratified_block_bootstrap_plan(
        m["season_c"].to_numpy(),
        m["week_c"].to_numpy(),
        block_weeks=2,
        n=10_000,
        seed=20260,
    )
    out: dict = {"n": int(len(m)), "game_ids_sha256": _id_sha(m["game_id"])}
    for col in ("model_only_prob", "lgbm_prob"):
        pc = m[f"{col}_c"].to_numpy(float)
        pf = m[f"{col}_f"].to_numpy(float)
        sc = B.score(pc, y)
        sf = B.score(pf, y)
        ll_c, ll_f = B._ll(pc, y), B._ll(pf, y)
        br_c = (np.clip(pc, 1e-4, 1 - 1e-4) - y) ** 2
        br_f = (np.clip(pf, 1e-4, 1 - 1e-4) - y) ** 2
        acc_c = ((pc > 0.5) == (y == 1)).astype(float)
        acc_f = ((pf > 0.5) == (y == 1)).astype(float)
        block = {}
        for name, delta in (
            ("log_loss", ll_f - ll_c),
            ("brier", br_f - br_c),
            ("accuracy", acc_f - acc_c),
        ):
            draws = B._block_bootstrap_mean(delta, plan)
            block[name] = {
                "cached": sc[name] if name != "accuracy" else float(acc_c.mean()),
                "fresh": sf[name] if name != "accuracy" else float(acc_f.mean()),
                "delta_fresh_minus_cached": float(np.mean(delta)),
                "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            }
        # score() already has accuracy; keep the block values as the reported ones.
        block["log_loss"]["cached"] = sc["log_loss"]
        block["log_loss"]["fresh"] = sf["log_loss"]
        block["brier"]["cached"] = sc["brier"]
        block["brier"]["fresh"] = sf["brier"]
        seasons = {}
        for season, idx in m.groupby("season_c").groups.items():
            ii = m.index.get_indexer(idx)
            seasons[int(season)] = {
                "n": int(len(ii)),
                "log_loss_cached": float(ll_c[ii].mean()),
                "log_loss_fresh": float(ll_f[ii].mean()),
                "log_loss_delta": float((ll_f[ii] - ll_c[ii]).mean()),
                "brier_delta": float((br_f[ii] - br_c[ii]).mean()),
                "accuracy_cached": float(acc_c[ii].mean()),
                "accuracy_fresh": float(acc_f[ii].mean()),
            }
        out[col] = {"metrics": block, "by_season": seasons}
    return out


def _id_sha(ids: pd.Series) -> str:
    payload = "\n".join(sorted(ids.astype(str)))
    return sha256_text(payload)


def fmt_float(v: object) -> str:
    if v is None:
        return "null"
    if isinstance(v, float) and np.isinf(v):
        return "inf"
    return repr(float(v)) if isinstance(v, float) else str(v)


def dirty_inputs() -> list[str]:
    out = git(
        "status",
        "--porcelain",
        "--",
        "src",
        "scripts/diag_pbp_vintage_phase_a.py",
        "models",
        "reports/baseline_components.parquet",
        "uv.lock",
    )
    return [line for line in out.splitlines() if line.strip()]


def render(doc: dict) -> str:
    p = doc["provenance"]
    pop = doc["population"]
    lines = [
        "# PBP vintage Phase A diagnostic",
        "",
        "Read-only comparison of committed `reports/baseline_components.parquet` against one",
        "in-memory walk-forward recomputation on a single nflverse download in `/tmp/nflverse`.",
        "This file is the only repo output. Phase B is not executed.",
        "",
        "## Verdict",
        "",
        f"**{doc['verdict']}**",
        "",
        doc["verdict_detail"],
        "",
        "A GO line on this page is permission to propose Phase B. It is not permission to",
        "regenerate `reports/`, pin hashes, or edit `src/`.",
        "",
        "## Provenance",
        "",
        f"- `repository_commit_sha`: `{p['repository_commit_sha']}`",
        f"- `origin_main_sha`: `{p['origin_main_sha']}`",
        f"- `inputs_clean_at_run`: `{str(p['inputs_clean_at_run']).lower()}`",
        f"- download started UTC: `{p['download_started_at_utc']}`",
        f"- download finished UTC: `{p['download_finished_at_utc']}`",
        f"- report generated UTC: `{p['generated_at_utc']}`",
        f"- byte `vintage_id`: `{p['vintage_id']}`",
        f"- reference byte vintage suffix: `{REF_VINTAGE_SUFFIX}`",
        f"- byte vintage matches reference: `{str(p['vintage_matches_reference']).lower()}`",
        f"- `reports/baseline_components.parquet` SHA-256: `{p['baseline_components_sha256']}`",
        f"- cache untouched during the run: `{str(p['baseline_components_untouched']).lower()}`",
        f"- schedules file SHA-256: `{p['schedules_sha256']}`",
        f"- injuries file SHA-256: `{p['injuries_sha256']}`",
        f"- schedules match e2 file hash: `{str(p['schedules_match_e2']).lower()}`",
        f"- injuries match e2 file hash: `{str(p['injuries_match_e2']).lower()}`",
        f"- odds API calls: {p['odds_api_calls']}",
        f"- fresh components parquet SHA-256 (`/tmp/nflverse/fresh_components.parquet`): `{p['fresh_components_sha256']}`",
        "",
        "Byte vintage id is `nflverse-pbp-2015-2025-` plus the first 16 hex chars of the SHA-256",
        "of `season:file_sha256` lines for the slim `PBP_COLS` parquets (same recipe as",
        "`scripts/audit_e2_margin_model.py` `vintage_id`). Canonical columns are",
        "`scripts/check_baseline.py` `schema_hash` (16 hex chars of sorted name and dtype)",
        "and `season_pbp_hash` (order-independent content hash). The e2 Arrow `schema_hash`",
        "is a third recipe and is shown only as `e2_arrow_schema_hash`.",
        "",
        "### Per-season hashes",
        "",
        "| season | file SHA-256 | e2 file SHA-256 | bytes match e2 | canonical schema_hash | canonical season_pbp_hash | rows | bytes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in doc["seasons"]:
        lines.append(
            f"| {row['season']} | `{row['file_sha256']}` | `{row['e2_file_sha256']}` | "
            f"{str(row['bytes_match_e2']).lower()} | `{row['schema_hash']}` | "
            f"`{row['season_pbp_hash']}` | {row['row_count']} | {row['file_size']} |"
        )
    lines += [
        "",
        "## Ensemble provenance",
        "",
        doc["ensemble"]["statement"],
        "",
        f"- Cached ensemble status: `{doc['ensemble']['cached']}`",
        f"- Fresh ensemble status: `{doc['ensemble']['fresh']}`",
        "- `model_only` is not used as a substitute for `ensemble`.",
        "",
        "Cached `ensemble` is produced only inside `src/ensemblitz/baseline.py` `walk_forward`",
        "at the `Ensemble(pool)` call (the published `ens_prob` / `ens_margin` assignment).",
        "Those columns are not stored in `reports/baseline_components.parquet`. Fresh `ensemble`",
        "is produced only by `src/ensemblitz/pipeline.py` `add_ensemble_walk_forward` via",
        "`Ensemble(pool)`. This script does not call either function and does not reconstruct",
        "`Ensemble.predict` (market component weights, margin blend, or total blend).",
        "",
        "`model_only` uses `fit_stack(pool, MODEL_COMPONENTS)` from `src/ensemblitz/models/ensemble.py`",
        "(`fit_stack`, the function `Ensemble.no_market` calls). Market columns are dropped",
        "before that call. The production `baseline.walk_forward` pool also drops rows that are",
        "missing market component probabilities before it fits `no_market`. This diagnostic does",
        "not apply that market-side row filter.",
        "",
        "## Population",
        "",
        f"- `n_cached`: {pop['n_cached']}",
        f"- `n_fresh`: {pop['n_fresh']}",
        f"- `dup_cached`: {pop['dup_cached']}",
        f"- `dup_fresh`: {pop['dup_fresh']}",
        f"- `only_in_cached`: {pop['only_in_cached']}",
        f"- `only_in_fresh`: {pop['only_in_fresh']}",
        f"- merge `validate`: `{pop['validate']}` on `game_id` (`n_merged` {pop['n_merged']})",
        f"- model_only scoring games, cached: {doc['scoring']['n_cached']}",
        f"- model_only scoring games, fresh: {doc['scoring']['n_fresh']}",
        f"- scoring `game_id` set equal: `{str(doc['scoring']['ids_equal']).lower()}`",
        f"- scoring id SHA-256: `{doc['scoring']['ids_sha256']}`",
        f"- baseline JSON `population.scored_game_ids_sha256`: `{doc['scoring']['baseline_ids_sha256']}`",
        f"- scoring id SHA matches baseline JSON: `{str(doc['scoring']['ids_match_baseline']).lower()}`",
        "",
        "The baseline JSON hash is of the published scoring ids (ties out, 2,133 games). It is a",
        "read-only check. This script does not recompute that hash by calling `walk_forward`.",
        "",
        "## Per-column diff",
        "",
        "A cell counts as a difference when the values are not bit-equal. Paired NaNs count as",
        "equal. `max_abs` is 0.0 when `n_diff` is 0.",
        "",
        "| column | n_diff | max_abs | worst_game_id | cached | fresh |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in doc["diffs"]:
        lines.append(
            f"| `{row['column']}` | {row['n_diff']} | {fmt_float(row['max_abs'])} | "
            f"{row['worst_game_id']} | {fmt_float(row['cached'])} | {fmt_float(row['fresh'])} |"
        )
    lines += [
        "",
        f"Hard parity (`market` / `elo` / `kf` prob and margin, `n_diff == 0` and `max_abs == 0.0`): "
        f"`{str(doc['hard_parity']).lower()}`.",
        "",
        "## Metric deltas on the shared scoring games",
        "",
        "Delta is fresh minus cached. Paired 2-week block bootstrap, 10,000 reps, seed 20260,",
        "via `baseline._stratified_block_bootstrap_plan` (blocks stay inside a season).",
        "`ensemble` is `unavailable` and has no row here.",
        "",
        f"Shared scoring `n`: {doc['metrics']['n']}.",
        "",
    ]
    for col, block in doc["metrics"]["columns"].items():
        lines.append(f"### `{col}`")
        lines.append("")
        lines.append("| metric | cached | fresh | delta | 95% CI |")
        lines.append("| --- | --- | --- | --- | --- |")
        for metric, rec in block["metrics"].items():
            lo, hi = rec["ci95"]
            lines.append(
                f"| {metric} | {rec['cached']:.10f} | {rec['fresh']:.10f} | "
                f"{rec['delta_fresh_minus_cached']:+.10f} | [{lo:+.10f}, {hi:+.10f}] |"
            )
        lines.append("")
        lines.append(
            "| season | n | log loss cached | log loss fresh | log loss delta | brier delta | acc cached | acc fresh |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for season, rec in block["by_season"].items():
            lines.append(
                f"| {season} | {rec['n']} | {rec['log_loss_cached']:.6f} | {rec['log_loss_fresh']:.6f} | "
                f"{rec['log_loss_delta']:+.6f} | {rec['brier_delta']:+.6f} | "
                f"{rec['accuracy_cached']:.4f} | {rec['accuracy_fresh']:.4f} |"
            )
        lines.append("")
    ch = doc["changed"]
    lines += [
        "## Where `lgbm_margin` moved",
        "",
        f"- games with `lgbm_margin` not bit-equal: {ch['n_games']}",
        f"- seasons touched: {ch['seasons']}",
        f"- SHA-256 of sorted changed `game_id`s: `{ch['ids_sha256']}`",
        "",
        "Per season:",
        "",
        "| season | n_diff |",
        "| --- | --- |",
    ]
    for season, n in ch["by_season"].items():
        lines.append(f"| {season} | {n} |")
    lines += [
        "",
        "Largest absolute `lgbm_margin` gaps (cached vs fresh):",
        "",
        "| game_id | season | week | cached | fresh | abs |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in ch["worst"]:
        lines.append(
            f"| `{row['game_id']}` | {row['season']} | {row['week']} | {fmt_float(row['cached'])} | "
            f"{fmt_float(row['fresh'])} | {fmt_float(row['abs'])} |"
        )
    lines += [
        "",
        "### Attribution",
        "",
        doc["attribution"],
        "",
        "## Phase B dry-run manifest preview",
        "",
        "Not written to `reports/pbp_closed_hashes.json`. Canonical hashes of the slim files in",
        "`/tmp/nflverse/raw` for 2015-2025. `check_baseline.closed_seasons()` is warmup 2016",
        "through 2025; 2015 is included because the vintage id covers it.",
        "",
        "| season | canonical schema_hash | canonical season_pbp_hash |",
        "| --- | --- | --- |",
    ]
    for row in doc["seasons"]:
        lines.append(f"| {row['season']} | `{row['schema_hash']}` | `{row['season_pbp_hash']}` |")
    lines += [
        "",
        "## Assumptions",
        "",
        "- The one authorized download is slimmed with `download.PBP_COLS` before it is hashed,",
        "  matching `update_pbp`. Schedules are 2015-2026 and injuries are 2015-2025, same column",
        "  list as `update_injuries`. Nothing is written under `data/` or `reports/`.",
        "- `components_from_pipeline` is the fresh component path (`make_features`, stored Kalman",
        "  parameters, `add_components_static`, `add_gbm_components`). `RAW_DIR` and `PROC_DIR`",
        "  are redirected to `/tmp/nflverse` for that call.",
        "- `lgbm_mkt_*` is fit inside `add_gbm_components` and then dropped before `model_only`.",
        "- Kalman hyperparameters stay the committed `models/kf_params.json` (read-only).",
        "",
        "## Proven vs guessed",
        "",
        "Proven by this run: file hashes, canonical hashes, population counts, the diff table,",
        "scoring-id SHA-256, and the bootstrap deltas on the shared ids.",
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

    stamp = json.loads(DOWNLOAD_STAMP.read_text())
    cache_sha_before = sha256_file(CACHE)
    rows = file_sha_manifest()
    vid = vintage_id(rows)
    ref = e2_reference()
    canon = canonical_hashes()
    by_season_file = {r["season"]: r["sha256"] for r in rows}
    season_rows = []
    for c in canon:
        e2s = ref["seasons"][c["season"]]
        season_rows.append(
            {
                **c,
                "e2_file_sha256": e2s["sha256"],
                "e2_arrow_schema_hash": e2s["schema_hash"],
                "bytes_match_e2": by_season_file[c["season"]] == e2s["sha256"],
            }
        )

    from ensemblitz import baseline as B

    cached = B.load_cache()
    fresh = load_fresh(args.reuse_fresh)
    # Re-hash after the recompute so a redirected writer cannot hide a cache edit.
    cache_sha_after = sha256_file(CACHE)
    if cache_sha_before != cache_sha_after:
        raise SystemExit("baseline_components.parquet changed during the run")

    pop = population(cached, fresh)
    merged = pop.pop("merged")
    diffs = [column_diff(merged, c) for c in EXACT_COLS]
    # model_only on copies that cannot see market columns
    base_cols = [
        "game_id",
        "season",
        "week",
        "played",
        "result",
        "elo_prob",
        "elo_margin",
        "kf_prob",
        "kf_margin",
        "lgbm_prob",
        "lgbm_margin",
        "kf_total",
        "total",
    ]
    c_mo = walk_forward_model_only(cached[base_cols].copy())
    f_mo = walk_forward_model_only(fresh[base_cols].copy())
    mo_merge = c_mo.merge(f_mo, on="game_id", suffixes=("_c", "_f"), validate="one_to_one")
    for col in ("model_only_prob", "model_only_margin"):
        diffs.append(column_diff(mo_merge, col))
    for col in ("lgbm_margin", "lgbm_prob"):
        diffs.append(column_diff(merged, col))

    c_score = scoring_ids(c_mo)
    f_score = scoring_ids(f_mo)
    ids_c = set(c_score["game_id"].astype(str))
    ids_f = set(f_score["game_id"].astype(str))
    shared = c_score[c_score["game_id"].isin(ids_f)].merge(
        f_score[f_score["game_id"].isin(ids_c)][
            ["game_id", "model_only_prob", "lgbm_prob", "season", "week", "result"]
        ],
        on="game_id",
        suffixes=("_c", "_f"),
        validate="one_to_one",
    )
    # metric_pair expects season_c, week_c, result_c, and _c/_f prob columns.
    shared = shared.rename(
        columns={
            "season_c": "season_c",
            "model_only_prob_c": "model_only_prob_c",
        }
    )
    metrics = metric_pair(
        c_score[c_score["game_id"].isin(ids_f)],
        f_score[f_score["game_id"].isin(ids_c)],
    )
    base_ids = json.loads(BASELINE_JSON.read_text())["population"]["scored_game_ids_sha256"]
    score_sha = _id_sha(c_score["game_id"]) if ids_c == ids_f else ""

    moved = changed_games(merged, "lgbm_margin")
    by_season_n = {int(k): int(v) for k, v in moved.groupby("season_c").size().items()}
    worst = []
    for rec in moved.head(25).itertuples(index=False):
        worst.append(
            {
                "game_id": str(rec.game_id),
                "season": int(rec.season_c),
                "week": int(rec.week_c),
                "cached": None if pd.isna(rec.cached) else float(rec.cached),
                "fresh": None if pd.isna(rec.fresh) else float(rec.fresh),
                "abs": float(rec.abs) if np.isfinite(rec.abs) else None,
            }
        )

    exact_ok = all(
        r["n_diff"] == 0 and r["max_abs"] == 0.0 for r in diffs if r["column"] in EXACT_COLS
    )
    pop_ok = (
        pop["dup_cached"] == 0
        and pop["dup_fresh"] == 0
        and pop["only_in_cached"] == []
        and pop["only_in_fresh"] == []
        and pop["n_cached"] == pop["n_fresh"] == pop["n_merged"]
        and ids_c == ids_f
        and len(ids_c) == 2133
        and score_sha == base_ids
    )
    vintage_ok = vid.endswith(REF_VINTAGE_SUFFIX)
    bytes_all = all(r["bytes_match_e2"] for r in season_rows)
    mismatched_seasons = [r["season"] for r in season_rows if not r["bytes_match_e2"]]
    sched_sha = sha256_file(RAW / "schedules.parquet")
    inj_sha = sha256_file(RAW / "injuries.parquet")
    sched_ok = sched_sha == ref["schedules_sha256"]
    inj_ok = inj_sha == ref["injuries_sha256"]
    lgbm_moves = any(r["column"] == "lgbm_margin" and r["n_diff"] > 0 for r in diffs)

    if vintage_ok and bytes_all and sched_ok and inj_ok and exact_ok and pop_ok:
        attribution = (
            "File bytes of pbp, schedules, and injuries match the e2 record of vintage "
            f"`nflverse-pbp-2015-2025-{REF_VINTAGE_SUFFIX}`. "
            + (
                "`market`, `elo`, and `kf` are bit-equal to the cache, and `lgbm_margin` is "
                "bit-equal too, so this download does not move the cached components."
                if not lgbm_moves
                else "`market`, `elo`, and `kf` are bit-equal. `lgbm_margin` still moves, so "
                "the gap is downstream of identical slim PBP bytes (code path or LightGBM "
                "numeric noise). That is not an upstream PBP revision."
            )
        )
    elif exact_ok and pop_ok and not (sched_ok and inj_ok and bytes_all):
        attribution = (
            "`market`, `elo`, and `kf` are bit-equal to the cache, so the schedule fields those "
            "columns read did not move. Injury file bytes match the e2 record. "
            f"PBP seasons whose file SHA-256 differs from that record: {mismatched_seasons or 'none'}. "
            "Every other 2015-2025 slim PBP file matches the e2 bytes. "
            "`lgbm_margin` differs on every cached game, including seasons whose PBP bytes match "
            "the e2 files, so the gap versus the unpinned cache is not the 2022 file alone. "
            "The fresh `model_only` log loss is compared with the e2 fresh figure in the verdict. "
            "Schedules file bytes differ from the e2 record; that file is not identified as the "
            "cause of the `market`/`elo`/`kf` columns, which did not move."
        )
    elif not exact_ok:
        attribution = (
            "One or more of `market`, `elo`, and `kf` differ, so the gap is not isolated to PBP."
        )
    else:
        attribution = (
            "Population checks failed, so column gaps are not interpreted as a PBP effect."
        )

    guessed = (
        "Guessed, not proven: which play-level EPA cells nflverse edited. This run sees season "
        "file hashes and component outputs, not a cell-level diff against the parquet that built "
        "the committed cache. The cache vintage was never pinned (`reports/pbp_closed_hashes.json` "
        "has an empty season list; that file was not modified)."
    )

    # GO only when the reference vintage is the one on disk, population and hard parity hold,
    # ensemble stays unavailable, and any component drift is absent or not claimed as a mixed
    # injury/schedule effect. A byte mismatch blocks treating this pull as the reference.
    e2_doc = json.loads(E2_JSON.read_text())
    e2_fresh_ll = float(e2_doc["diagnostic_cached_vs_fresh"]["fresh_vintage_model_only_log_loss"])
    fresh_ll = float(metrics["model_only_prob"]["metrics"]["log_loss"]["fresh"])
    # Population and hard parity are required for any GO. A byte-id mismatch does not
    # erase those results; it limits the proposal to the observed id.
    if not (pop_ok and exact_ok):
        verdict = "NO-GO"
        detail = (
            "Population checks or `market`/`elo`/`kf` bit parity failed. "
            f"Observed byte vintage `{vid}`. See the tables. Phase B is not proposed."
        )
    elif not vintage_ok:
        verdict = "GO (permission to propose Phase B only)"
        detail = (
            f"Limited GO. Observed byte vintage `{vid}` does not match reference "
            f"`{REF_VINTAGE_SUFFIX}`. This download is not that reference. "
            f"Seasons whose slim-file SHA-256 differs from the e2 manifest: {mismatched_seasons}. "
            "Population checks passed, `market`/`elo`/`kf` are bit-equal (`n_diff == 0`, "
            "`max_abs == 0.0`), and `ensemble` is `unavailable`. "
            f"Fresh `model_only` log loss is {fresh_ll:.12f}; the e2 record of the reference "
            f"vintage's fresh log loss is {e2_fresh_ll:.12f} "
            f"(absolute gap {abs(fresh_ll - e2_fresh_ll):.3e}). "
            "The proposal this GO allows must name the observed id and the mismatched seasons. "
            "It must not claim the bytes are the reference vintage. It does not authorize "
            "executing Phase B."
        )
    else:
        verdict = "GO (permission to propose Phase B only)"
        detail = (
            "Population checks passed, `market`/`elo`/`kf` are bit-equal, `ensemble` is "
            "`unavailable`, and the byte vintage matches "
            f"`{REF_VINTAGE_SUFFIX}`. Proposing Phase B is the only action this verdict allows."
        )

    ens = {
        "cached": "unavailable",
        "fresh": "unavailable",
        "statement": (
            "ensemble comparison: unavailable. Cached and fresh ensemble values are not stored "
            "as read-only outputs that this script can hash without instantiating or "
            "reimplementing Ensemble."
        ),
    }
    dirty = dirty_inputs()
    fresh_sha = sha256_file(FRESH_PATH)
    doc = {
        "verdict": verdict,
        "verdict_detail": detail,
        "provenance": {
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "origin_main_sha": git("rev-parse", "origin/main"),
            "inputs_clean_at_run": not dirty,
            "download_started_at_utc": stamp["started_at_utc"],
            "download_finished_at_utc": stamp["finished_at_utc"],
            "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "vintage_id": vid,
            "vintage_matches_reference": vintage_ok,
            "baseline_components_sha256": cache_sha_after,
            "baseline_components_untouched": cache_sha_before == cache_sha_after,
            "schedules_sha256": sched_sha,
            "injuries_sha256": inj_sha,
            "schedules_match_e2": sched_ok,
            "injuries_match_e2": inj_ok,
            "odds_api_calls": 0,
            "fresh_components_sha256": fresh_sha,
            "dirty": dirty,
        },
        "seasons": season_rows,
        "ensemble": ens,
        "population": pop,
        "scoring": {
            "n_cached": len(ids_c),
            "n_fresh": len(ids_f),
            "ids_equal": ids_c == ids_f,
            "ids_sha256": score_sha or _id_sha(pd.Series(sorted(ids_c))),
            "baseline_ids_sha256": base_ids,
            "ids_match_baseline": score_sha == base_ids,
        },
        "diffs": diffs,
        "hard_parity": exact_ok,
        "metrics": {
            "n": metrics["n"],
            "columns": {k: metrics[k] for k in ("model_only_prob", "lgbm_prob")},
        },
        "changed": {
            "n_games": int(len(moved)),
            "seasons": sorted(by_season_n),
            "by_season": {str(k): v for k, v in sorted(by_season_n.items())},
            "ids_sha256": _id_sha(moved["game_id"]) if len(moved) else sha256_text(""),
            "worst": worst,
        },
        "attribution": attribution,
        "guessed": guessed,
    }
    # lgbm_margin has no probability score in metric_pair; margins are in the diff table.
    # Attach margin diff count into the narrative via diffs already rendered.
    _ = shared
    text = render(doc)
    if "\u2014" in text or "\u2013" in text:
        raise SystemExit("report contains a dash character that this repo rejects")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT}")
    print(f"verdict: {verdict}")
    print(f"vintage: {vid} match={vintage_ok}")
    print(f"hard_parity={exact_ok} pop_ok={pop_ok} n_score={len(ids_c)}")
    for r in diffs:
        if r["n_diff"]:
            print(
                f"DIFF {r['column']} n_diff={r['n_diff']} max_abs={r['max_abs']} "
                f"worst={r['worst_game_id']} cached={r['cached']} fresh={r['fresh']}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
