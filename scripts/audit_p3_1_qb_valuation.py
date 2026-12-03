"""P3.1 pre-registered offline experiment: QB valuation, replacement-level prior, starter continuity.

Offline and read-only with respect to ``src/``, ``predictions/`` and every existing report. It writes
only ``reports/p3_1_qb_valuation.json`` and the generated blocks of
``docs/audit/p3-1-qb-valuation.md``.

Closed menu (no sweep, no un-registered arm):

* ``V0``  Control: the production MODEL_ONLY QB pipeline (DecayedMean, k = 200, prior mean 0.0).
* ``A``   Replacement-level prior, k = 200 fixed.
* ``B``   Replacement-level prior, k = 100 fixed.
* ``C``   Arm A plus ``qb_starter_changed`` and ``qb_log_eff_dropbacks`` in the LightGBM features.

Two starter-identity regimes: ``R1`` the kickoff starter (oracle upper bound, the identity the
production features use) and ``R2`` a pure prior-game carry-forward baseline that never consults
``home_qb_id`` / ``away_qb_id`` of the evaluated game, not even as a candidate. The control and
every arm are built in the same harness, from one local PBP vintage, and scored with the
``walk_forward_model_only`` pattern of PR #38 and PR #40: the market stack is never instantiated
and no ``spread_line`` or ``market_*`` column reaches a model. ``market_prob`` is read from the
committed cache only to label the >= 10 pp discrepancy slice, never as an input.

Usage:
  python scripts/audit_p3_1_qb_valuation.py [--no-write] [--allow-dirty] [--skip-e2e-leakage]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz import pipeline as P  # noqa: E402
from ensemblitz.data import load  # noqa: E402
from ensemblitz.features.build import FeatureParams, build_features, feature_columns  # noqa: E402
from ensemblitz.models import gbm  # noqa: E402
from ensemblitz.models.ensemble import MIN_POOL, MODEL_COMPONENTS, fit_stack  # noqa: E402
from ensemblitz.models.market import margin_to_prob  # noqa: E402

EXPERIMENT_ID = "P3.1"
JSON_OUT = ROOT / "reports" / "p3_1_qb_valuation.json"
MD_OUT = ROOT / "docs" / "audit" / "p3-1-qb-valuation.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
ORIGINAL_CACHE_SHA256 = "b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6"
E2_VINTAGE = "nflverse-pbp-2015-2025-af7d6ab19259fb2a"
EXPECTED_N = 2133
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
ALPHA = 0.05
PBP_SEASONS = list(range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1))
EVAL_SEASONS = list(range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1))
FIRST_MU_SEASON = C.FIRST_BACKTEST_SEASON - 1
BURN_IN_SEASON = C.FIRST_SEASON  # QB state starts empty in 2015: used for state only
LOW_SAMPLE_EFF_DROPBACKS = 100.0
GAP_PTS = 10
R2_LOOKAHEAD_CUTS = ((2019, 5), (2021, 1), (2023, 10))
R2_PRED_CUT = (2023, 10)
MARKET_SIDE_COLS = [
    "spread_line",
    "total_line",
    "market_prob",
    "market_margin",
    "home_moneyline",
    "away_moneyline",
    "lgbm_mkt_prob",
    "lgbm_mkt_margin",
]
REGIMES = ("R1", "R2")
ARMS = {
    "V0": {"k": 200.0, "replacement_prior": False, "continuity_features": False},
    "A": {"k": 200.0, "replacement_prior": True, "continuity_features": False},
    "B": {"k": 100.0, "replacement_prior": True, "continuity_features": False},
    "C": {"k": 200.0, "replacement_prior": True, "continuity_features": True},
}
CANDIDATES = ("A", "B", "C")
ARM_LABELS = {
    "V0": "Control (V0)",
    "A": "Arm A: replacement-level prior, k = 200",
    "B": "Arm B: replacement-level prior, k = 100",
    "C": "Arm C: Arm A + QB continuity features",
}
CONTINUITY_COLS = [
    "h_qb_starter_changed",
    "a_qb_starter_changed",
    "h_qb_log_eff_dropbacks",
    "a_qb_log_eff_dropbacks",
]
GEN_RE = r"<!-- BEGIN GENERATED:{name} -->.*?<!-- END GENERATED:{name} -->"


# ------------------------------------------------------------------ provenance
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def dirty_inputs() -> list[str]:
    paths = ["src", "scripts", "reports/baseline_components.parquet", "uv.lock", "models"]
    out = git("status", "--porcelain", "--", *paths)
    return [line for line in out.splitlines() if line.strip()]


def input_paths() -> dict[str, Path]:
    return {
        "schedules": C.RAW_DIR / "schedules.parquet",
        "injuries": C.RAW_DIR / "injuries.parquet",
        "team_games": C.PROC_DIR / "team_games.parquet",
        "qb_games": C.PROC_DIR / "qb_games.parquet",
        "kf_params": ROOT / "models" / "kf_params.json",
    }


def pbp_manifest() -> list[dict]:
    rows = []
    for s in PBP_SEASONS:
        p = C.RAW_DIR / f"pbp_{s}.parquet"
        if not p.is_file():
            raise SystemExit(f"missing {p}: fill data/ first (see the report, section 5)")
        rows.append(
            {
                "season": s,
                "sha256": sha256_file(p),
                "row_count": int(pq.ParquetFile(p).metadata.num_rows),
                "file_size": int(p.stat().st_size),
            }
        )
    return rows


def vintage_id(manifest: list[dict]) -> str:
    payload = "\n".join(f"{m['season']}:{m['sha256']}" for m in manifest)
    digest = hashlib.sha256(payload.encode()).hexdigest()[:16]
    return f"nflverse-pbp-{PBP_SEASONS[0]}-{PBP_SEASONS[-1]}-{digest}"


def frame_content_sha256(df: pd.DataFrame) -> str:
    """Stable SHA-256 of a DataFrame, independent of Parquet metadata or row order."""
    cols = list(sorted(df.columns))
    canonical = df.reindex(cols, axis=1).sort_values(cols).reset_index(drop=True)
    return hashlib.sha256(canonical.to_csv(index=False).encode()).hexdigest()


def rebuild_processed_from_manifest(manifest: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregate team_games and qb_games from the exact raw PBP files in ``manifest``."""
    tgs, qgs = [], []
    for m in manifest:
        path = C.RAW_DIR / f"pbp_{m['season']}.parquet"
        digest = sha256_file(path)
        if digest != m["sha256"]:
            raise SystemExit(f"PBP file {path} hash {digest} != manifest {m['sha256']}")
        tg, qg = load.aggregate_pbp(pd.read_parquet(path))
        tgs.append(tg)
        qgs.append(qg)
    return pd.concat(tgs, ignore_index=True), pd.concat(qgs, ignore_index=True)


def load_processed_with_lineage(
    manifest: list[dict],
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Rebuild processed tables from the hashed raw PBP and record the verified lineage.

    The experiment uses the in-memory rebuild. Nothing under ``data/processed/`` is written.
    If on-disk Parquet files are present they are compared to the rebuild and their hashes
    are recorded; a mismatch does not replace the rebuilt frames.
    """
    rebuilt_tg, rebuilt_qg = rebuild_processed_from_manifest(manifest)
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        rt, rq = td_path / "team_games.parquet", td_path / "qb_games.parquet"
        rebuilt_tg.to_parquet(rt, index=False)
        rebuilt_qg.to_parquet(rq, index=False)
        rebuilt_file = {
            "team_games_sha256": sha256_file(rt),
            "qb_games_sha256": sha256_file(rq),
        }
    content = {
        "team_games_content_sha256": frame_content_sha256(rebuilt_tg),
        "qb_games_content_sha256": frame_content_sha256(rebuilt_qg),
    }
    disk_file: dict[str, str | None] = {}
    matched = True
    for name, rebuilt in (("team_games", rebuilt_tg), ("qb_games", rebuilt_qg)):
        p = C.PROC_DIR / f"{name}.parquet"
        if not p.is_file():
            matched = False
            disk_file[f"{name}_sha256"] = None
            continue
        disk_file[f"{name}_sha256"] = sha256_file(p)
        disk = pd.read_parquet(p)
        cols = list(sorted(rebuilt.columns))
        try:
            pd.testing.assert_frame_equal(
                rebuilt.reindex(cols, axis=1).sort_values(cols).reset_index(drop=True),
                disk.reindex(cols, axis=1).sort_values(cols).reset_index(drop=True),
                check_dtype=True,
                check_exact=True,
            )
        except (AssertionError, ValueError):
            matched = False
    if not matched:
        raise SystemExit(
            "on-disk team_games/qb_games do not match a fresh aggregate_pbp rebuild from the "
            "hashed raw PBP files; refusing to run on an unverified processed cache"
        )
    lineage = {
        "pbp_to_processed_verified": True,
        "pbp_to_processed_method": (
            "In-memory rebuild of team_games and qb_games via load.aggregate_pbp on the exact "
            "raw PBP files whose SHA-256 hashes are recorded in pbp_seasons. The experiment uses "
            "those rebuilt frames. Production files under data/processed/ are not overwritten."
        ),
        "rebuilt_processed_file_sha256": rebuilt_file,
        "rebuilt_processed_content_sha256": content,
        "on_disk_processed_sha256": disk_file,
        "on_disk_processed_matched_rebuild": True,
    }
    return rebuilt_tg, rebuilt_qg, lineage


def provenance(allow_dirty: bool) -> dict:
    dirty = dirty_inputs()
    if dirty and not allow_dirty:
        raise SystemExit(f"uncommitted changes in inputs, commit first or --allow-dirty: {dirty}")
    import lightgbm
    import nflreadpy

    manifest = pbp_manifest()
    paths = input_paths()
    required = ("schedules", "injuries", "kf_params")
    for name in required:
        if not paths[name].is_file():
            raise SystemExit(f"missing {name}: {paths[name]}")
    present = {k: p for k, p in paths.items() if p.is_file()}
    return {
        "experiment_id": EXPERIMENT_ID,
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "origin_main_sha": git("rev-parse", "origin/main"),
        "inputs_clean_at_run": not dirty,
        "src_tree_sha": git("rev-parse", "HEAD:src"),
        "uv_lock_sha256": sha256_file(ROOT / "uv.lock"),
        "model_version": C.MODEL_VERSION,
        "pbp_vintage_id": vintage_id(manifest),
        "e2_audit_vintage_id": E2_VINTAGE,
        "pbp_seasons": manifest,
        "team_games_sha256": sha256_file(present["team_games"])
        if "team_games" in present
        else None,
        "qb_games_sha256": sha256_file(present["qb_games"]) if "qb_games" in present else None,
        "other_inputs_sha256": {k: sha256_file(p) for k, p in present.items()},
        "baseline_components_sha256": sha256_file(CACHE),
        "baseline_components_untouched": sha256_file(CACHE) == ORIGINAL_CACHE_SHA256,
        "library_versions": {"nflreadpy": nflreadpy.__version__, "lightgbm": lightgbm.__version__},
        "odds_api_calls": 0,
        "reproducibility_vs_pit": (
            "Reproducible against the frozen retrospective vintage identified by the hashes. This is "
            "not point-in-time fidelity: nflverse files are retrospective and may have been corrected."
        ),
        "bootstrap": {
            "n_reps": N_BOOT,
            "seed": SEED,
            "block_weeks": BLOCK_WEEKS,
            "scheme": "paired, stratified within season, contiguous 2-week blocks, percentile CI",
        },
    }


# ------------------------------------------------------------------ QB state layer
def _primary(starters: list[str]) -> str | None:
    """Most frequent starter, ties to the most recent."""
    if not starters:
        return None
    counts: dict[str, int] = {}
    for q in starters:
        counts[q] = counts.get(q, 0) + 1
    top = max(counts.values())
    for q in reversed(starters):
        if counts[q] == top:
            return q
    return None


def identifiable_qb_id(kick: object) -> str | None:
    """Kickoff starter id only when it is a non-empty string; otherwise unknown."""
    if isinstance(kick, str) and kick:
        return kick
    return None


def qb_state_pass(sched: pd.DataFrame, qbg: pd.DataFrame, fp: FeatureParams | None = None) -> dict:
    """One chronological pass that exposes the QB rating state before every game.

    Mirrors ``features.build`` exactly: batches are (season, week), the state of a batch is read
    before any result of that batch is applied, and ``DecayedMean`` is replicated with the same
    float operations so regime R1 with k = 200 and prior mean 0 reproduces the production columns
    bit for bit (asserted in ``main``). For each game and side it records, under both starter
    regimes, the starter id, the pre-game decayed dropbacks ``sw`` and decayed EPA sum ``swx``, the
    production change flag and the continuity flag of Arm C. Regime 1 reads the schedule's kickoff
    starter of the evaluated game (the production identity, an oracle upper bound). Regime 2 never
    consults ``home_qb_id`` or ``away_qb_id`` of the evaluated game, not even as a candidate: it
    carries forward the starter of the team's most recent completed game in the same season
    (strictly earlier weeks), and on a team's first game of the season (or when no prior game in
    ``S`` exists) it uses the previous season's primary starter, or ``None`` if that is unknown.
    If that most recent completed game in ``S`` has no identifiable starter, Regime 2 assigns
    ``None`` rather than reusing an older starter from earlier in ``S`` or from ``S - 1``.
    """
    fp = fp or FeatureParams()
    games = sched.sort_values(["season", "week", "kickoff_utc", "game_id"]).reset_index(drop=True)
    by_game: dict[str, list] = {}
    for r in qbg.itertuples(index=False):
        by_game.setdefault(r.game_id, []).append(r)
    sw: dict[str, float] = defaultdict(float)
    swx: dict[str, float] = defaultdict(float)
    last_qb: dict[str, str | None] = {}
    hist: dict[str, list[tuple[int, str]]] = {}
    last_season: dict[str, int] = {}
    rows: dict[str, list[dict]] = {"R1": [], "R2": []}
    obs: list[dict] = []
    cur = None
    for (season, week), batch in games.groupby(["season", "week"], sort=True):
        if season != cur:
            if cur is not None:
                for q in list(sw):
                    sw[q] *= fp.qb_keep
                    swx[q] *= fp.qb_keep
            cur = season
        for g in batch.itertuples(index=False):
            rec: dict[str, dict] = {"R1": {"game_id": g.game_id}, "R2": {"game_id": g.game_id}}
            for side, team, kick in (
                ("h", g.home_team, g.home_qb_id),
                ("a", g.away_team, g.away_qb_id),
            ):
                kickoff = identifiable_qb_id(kick)
                prev = last_qb.get(team)
                first = last_season.get(team) != season
                a1 = kickoff if kickoff else prev
                # Regime 2: zero evaluated-game starter lookahead. Do not read kick / kickoff.
                # last_season == S means the team already completed a game in S: use that game's
                # starter, which is explicitly None when it was unidentifiable (do not fall back
                # to an older QB). Otherwise the team has not played in S yet.
                if last_season.get(team) == season:
                    a2 = last_qb[team]
                else:
                    a2 = _primary([q for s, q in hist.get(team, []) if s == season - 1])
                for reg, a in (("R1", a1), ("R2", a2)):
                    if first:
                        primary = _primary([q for s, q in hist.get(team, []) if s == season - 1])
                        changed = int(bool(a) and primary is not None and a != primary)
                    else:
                        changed = int(bool(a) and prev is not None and a != prev)
                    r = rec[reg]
                    r[f"{side}_qb_id"] = a
                    r[f"{side}_sw"] = sw[a] if a else 0.0
                    r[f"{side}_swx"] = swx[a] if a else 0.0
                    r[f"{side}_qb_change"] = int(bool(a) and team in last_qb and a != last_qb[team])
                    r[f"{side}_qb_starter_changed"] = changed
                if kickoff and g.played:
                    row = [q for q in by_game.get(g.game_id, []) if q.qb_id == kickoff]
                    n_db = float(sum(q.n_db for q in row))
                    if n_db > 0:
                        obs.append(
                            {
                                "game_id": g.game_id,
                                "season": int(season),
                                "week": int(week),
                                "qb_id": kickoff,
                                "sw_before": sw[kickoff],
                                "non_incumbent": int(prev is not None and kickoff != prev),
                                "n_db": n_db,
                                "epa_db": float(sum(q.epa_db for q in row)),
                            }
                        )
            for reg in REGIMES:
                rows[reg].append(rec[reg])
        for g in batch.itertuples(index=False):
            if not g.played:
                continue
            for q in by_game.get(g.game_id, []):
                if q.n_db:
                    x = q.epa_db / q.n_db
                    sw[q.qb_id] = sw[q.qb_id] * fp.qb_decay + q.n_db
                    swx[q.qb_id] = swx[q.qb_id] * fp.qb_decay + q.n_db * x
            for team, kick in ((g.home_team, g.home_qb_id), (g.away_team, g.away_qb_id)):
                starter = identifiable_qb_id(kick)
                # Always write last_qb when last_season advances, including starter is None,
                # so a missing kick is not silently replaced by an older QB.
                last_qb[team] = starter
                if starter is not None:
                    hist.setdefault(team, []).append((int(season), starter))
                last_season[team] = season
    return {
        "R1": pd.DataFrame(rows["R1"]),
        "R2": pd.DataFrame(rows["R2"]),
        "obs": pd.DataFrame(obs),
    }


def replacement_priors(obs: pd.DataFrame, seasons: list[int]) -> dict[int, dict]:
    """Replacement-level EPA per dropback for season S from starter-games of seasons < S only.

    A starter-game is replacement-level when the starter had fewer than 100 pre-game effective
    (decayed) dropbacks, or was not the team's previous starter. The 2015 season is burn-in for the
    QB state and is excluded from the pool; with an empty pool the prior is the neutral 0.0.
    """
    flag = (obs["sw_before"] < LOW_SAMPLE_EFF_DROPBACKS) | (obs["non_incumbent"] == 1)
    out: dict[int, dict] = {}
    for s in seasons:
        pool = obs[flag & (obs["season"] > BURN_IN_SEASON) & (obs["season"] < s)]
        n_db = float(pool["n_db"].sum())
        out[s] = {
            "season": s,
            "training_seasons": sorted(int(x) for x in pool["season"].unique()),
            "n_starter_games": int(len(pool)),
            "n_dropbacks": n_db,
            "replacement_epa_per_dropback": float(pool["epa_db"].sum() / n_db) if n_db else 0.0,
        }
    return out


def apply_arm(
    base: pd.DataFrame, layer: pd.DataFrame, arm: str, priors: dict[int, dict]
) -> pd.DataFrame:
    """Overwrite the QB columns of the production feature table for one arm and regime."""
    spec = ARMS[arm]
    lay = layer.set_index("game_id").loc[base["game_id"]].reset_index(drop=True)
    out = base.copy()
    m = (
        out["season"].map(lambda s: priors[int(s)]["replacement_epa_per_dropback"]).to_numpy(float)
        if spec["replacement_prior"]
        else np.zeros(len(out))
    )
    k = spec["k"]
    for side in ("h", "a"):
        sw, swx = lay[f"{side}_sw"].to_numpy(float), lay[f"{side}_swx"].to_numpy(float)
        out[f"{side}_qb_rate"] = (swx + k * m) / (sw + k)
        out[f"{side}_qb_exp"] = sw
        out[f"{side}_qb_change"] = lay[f"{side}_qb_change"].to_numpy()
        out[f"{side}_qb_id"] = lay[f"{side}_qb_id"].to_numpy()
        if spec["continuity_features"]:
            out[f"{side}_qb_starter_changed"] = lay[f"{side}_qb_starter_changed"].to_numpy()
            out[f"{side}_qb_log_eff_dropbacks"] = np.log1p(sw)
    out["qb_diff"] = out["h_qb_rate"] - out["a_qb_rate"]
    return out


# ------------------------------------------------------------------ model-only stack
def assert_no_market(df: pd.DataFrame, where: str) -> None:
    present = [c for c in MARKET_SIDE_COLS if c in df.columns]
    if present:
        raise SystemExit(f"market columns present in {where}: {present}")


def arm_columns(arm: str) -> list[str]:
    cols = feature_columns(False)
    return cols + CONTINUITY_COLS if ARMS[arm]["continuity_features"] else cols


def add_gbm_model_only(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Walk-forward market-free LightGBM: refit before each batch on strictly earlier games."""
    df = df.copy()
    assert not any(c in cols for c in MARKET_SIDE_COLS), "market column in feature list"
    df["lgbm_margin"] = np.nan
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.WARMUP_SEASON or not batch["played"].all():
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        train = df[earlier & df["played"] & df["result"].notna()]
        if len(train) < 200:
            continue
        df.loc[batch.index, "lgbm_margin"] = gbm.fit_predict(train, batch, cols, market=False)
    df["lgbm_prob"] = margin_to_prob(df["lgbm_margin"])
    return df


STACK_COLS = [
    "game_id",
    "season",
    "week",
    "played",
    "result",
    "total",
    "kf_total",
    "elo_prob",
    "elo_margin",
    "kf_prob",
    "kf_margin",
    "lgbm_prob",
    "lgbm_margin",
]


def walk_forward_model_only(df: pd.DataFrame, first: int = FIRST_MU_SEASON) -> pd.DataFrame:
    """Refit the market-free stack before each (season, week). Never instantiates Ensemble."""
    assert_no_market(df, "walk_forward_model_only input")
    df = df.copy().reset_index(drop=True)
    df["model_only_prob"] = np.nan
    need = [f"{c}_prob" for c in MODEL_COMPONENTS]
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < first or week > 18:
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        pool = df[earlier & df["played"] & df["result"].notna() & (df["season"] >= C.WARMUP_SEASON)]
        pool = pool.dropna(subset=need)
        if len(pool) < MIN_POOL:
            continue
        last = pool[["season", "week"]].apply(tuple, axis=1).max()
        assert last < (season, week), f"leakage in fold {season}/{week}"
        df.loc[batch.index, "model_only_prob"] = fit_stack(pool, list(MODEL_COMPONENTS)).prob(batch)
    assert_no_market(df, "walk_forward_model_only output")
    return df


def scoring_frame(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)].dropna(
        subset=["model_only_prob", "result"]
    )
    p = d["model_only_prob"].to_numpy(float)
    ok = np.isfinite(p) & (p >= 0) & (p <= 1) & (d["result"].to_numpy(float) != 0)
    return d.loc[ok].sort_values("game_id").reset_index(drop=True)


def prepare(sched: pd.DataFrame, tg: pd.DataFrame, qg: pd.DataFrame, inj: pd.DataFrame) -> dict:
    """Everything that does not depend on the arm: production features, Kalman, QB state."""
    feats = build_features(sched, tg, qg, inj)
    feats, _ = P.add_kf(feats, int(feats["season"].max()), tune=False, stored=P.load_kf_params())
    layers = qb_state_pass(sched, qg)
    priors = replacement_priors(layers["obs"], sorted(feats["season"].unique().tolist()))
    return {"feats": feats, "layers": layers, "priors": priors}


def run_variant(prep: dict, arm: str, regime: str) -> pd.DataFrame:
    feats = apply_arm(prep["feats"], prep["layers"][regime], arm, prep["priors"])
    feats = add_gbm_model_only(feats, arm_columns(arm))
    d = feats[feats["season"].between(C.WARMUP_SEASON, C.LAST_BACKTEST_SEASON) & feats["played"]]
    d = d[STACK_COLS].sort_values(["season", "week", "game_id"]).reset_index(drop=True)
    assert_no_market(d, "stack input")
    return scoring_frame(walk_forward_model_only(d))


# ------------------------------------------------------------------ leakage checks
def perturb_from(
    cut: tuple[int, int], sched: pd.DataFrame, tg: pd.DataFrame, qg: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Change results, starters, team EPA and QB dropbacks from (season, week) ``cut`` on."""
    rng = np.random.default_rng(0)

    def later(df: pd.DataFrame) -> np.ndarray:
        s, w = df["season"].to_numpy(), df["week"].to_numpy()
        return (s > cut[0]) | ((s == cut[0]) & (w >= cut[1]))

    s2, t2, q2 = sched.copy(), tg.copy(), qg.copy()
    m = later(s2)
    for c in ("home_qb_id", "away_qb_id"):
        s2.loc[m, c] = rng.permutation(s2.loc[m, c].to_numpy())
    s2.loc[m, "result"] = -s2.loc[m, "result"]
    s2.loc[m, ["home_score", "away_score"]] = s2.loc[m, ["away_score", "home_score"]].to_numpy()
    mt = later(t2)
    for c in ("epa_pass", "epa_rush", "succ"):
        t2.loc[mt, c] = t2.loc[mt, c] * -3.0 + 5.0
    mq = later(q2)
    q2.loc[mq, "n_db"] = q2.loc[mq, "n_db"] * 7 + 1000
    q2.loc[mq, "epa_db"] = q2.loc[mq, "epa_db"] * -5.0 + 40.0
    return s2, t2, q2


def layer_leakage_check(sched, tg, qg, inj, layer_fn=qb_state_pass) -> dict:
    """QB state, replacement priors and every arm's QB columns must not move before the cut."""
    base = prepare_light(sched, qg, layer_fn)
    checked = 0
    for cut in ((2019, 5), (2021, 1), (2023, 10)):
        s2, _, q2 = perturb_from(cut, sched, tg, qg)
        alt = prepare_light(s2, q2, layer_fn)
        early = sched[
            (sched["season"] < cut[0]) | ((sched["season"] == cut[0]) & (sched["week"] < cut[1]))
        ]
        ids = set(early["game_id"])
        for reg in REGIMES:
            a = base["layers"][reg][base["layers"][reg]["game_id"].isin(ids)].reset_index(drop=True)
            b = alt["layers"][reg][alt["layers"][reg]["game_id"].isin(ids)].reset_index(drop=True)
            pd.testing.assert_frame_equal(a, b)
            checked += len(a)
        for s in range(C.FIRST_SEASON, cut[0] + 1):
            # The prior of season S uses seasons < S, so the prior of the cut season is untouched too.
            assert base["priors"][s] == alt["priors"][s], f"replacement prior of {s} moved"
    return {
        "cuts": [[2019, 5], [2021, 1], [2023, 10]],
        "rows_compared": int(checked),
        "scope": "QB state, R1 and R2 starter identity, continuity flags, replacement priors",
        "passed": True,
    }


def prepare_light(sched: pd.DataFrame, qg: pd.DataFrame, layer_fn=qb_state_pass) -> dict:
    layers = layer_fn(sched, qg)
    return {
        "layers": layers,
        "priors": replacement_priors(layers["obs"], list(range(C.FIRST_SEASON, 2027))),
    }


def e2e_leakage_check(sched, tg, qg, inj, a: pd.DataFrame, arm: str, regime: str) -> dict:
    """Full harness (features, Kalman, LightGBM, stack): earlier predictions must not move.

    ``a`` is the unperturbed run of the same arm and regime; it is rerun on perturbed inputs.
    """
    cut = (2023, 10)
    s2, t2, q2 = perturb_from(cut, sched, tg, qg)
    prep_alt = prepare(s2, t2, q2, inj)
    b = run_variant(prep_alt, arm, regime)
    before = (a["season"] < cut[0]) | ((a["season"] == cut[0]) & (a["week"] < cut[1]))
    ids = a.loc[before, "game_id"]
    pa = a.set_index("game_id").loc[ids, "model_only_prob"].to_numpy()
    pb = b.set_index("game_id").loc[ids, "model_only_prob"].to_numpy()
    if not np.array_equal(pa, pb):
        raise SystemExit("end-to-end leakage: an earlier prediction moved")
    after = ~before
    moved = (
        a.loc[after, "model_only_prob"].to_numpy()
        != b.set_index("game_id").loc[a.loc[after, "game_id"], "model_only_prob"].to_numpy()
    )
    if not moved.any():
        raise SystemExit("perturbation had no effect on later predictions: check is vacuous")
    return {
        "arm": arm,
        "regime": regime,
        "cut": list(cut),
        "earlier_predictions_compared": int(len(ids)),
        "earlier_predictions_identical": True,
        "later_predictions_moved": int(moved.sum()),
        "passed": True,
    }


def _week_ids(sched: pd.DataFrame, season: int, week: int) -> list:
    m = (sched["season"] == season) & (sched["week"] == week)
    ids = sched.loc[m, "game_id"].tolist()
    if not ids:
        raise SystemExit(f"no games in {season} week {week}")
    return ids


def _mask_week_starters(sched: pd.DataFrame, season: int, week: int, mode: str) -> pd.DataFrame:
    """Blank or scramble kickoff starter IDs on week W only. Other weeks are untouched."""
    s2 = sched.copy()
    m = (s2["season"] == season) & (s2["week"] == week)
    if not bool(m.any()):
        raise SystemExit(f"no games in {season} week {week} to mask")
    if mode == "blank":
        s2.loc[m, "home_qb_id"] = None
        s2.loc[m, "away_qb_id"] = None
    elif mode == "scramble":
        rng = np.random.default_rng(SEED + 1000 * int(season) + int(week))
        orig_h = s2.loc[m, "home_qb_id"].to_numpy()
        orig_a = s2.loc[m, "away_qb_id"].to_numpy()
        rolled_h = np.roll(orig_h, 1)
        rolled_a = np.roll(orig_a, 1)
        if np.array_equal(rolled_h, orig_h) and np.array_equal(rolled_a, orig_a):
            rolled_h = np.array(["__scrambled_qb__"] * len(orig_h), dtype=object)
        s2.loc[m, "home_qb_id"] = rolled_h
        s2.loc[m, "away_qb_id"] = rolled_a
        del rng
    else:
        raise SystemExit(f"unknown mask mode {mode}")
    return s2


def r2_no_lookahead_layer_check(sched: pd.DataFrame, qg: pd.DataFrame) -> dict:
    """R2 week-W starter assignments must not move if week W kickoff IDs are blanked or scrambled."""
    base = qb_state_pass(sched, qg)
    n_compared = 0
    r1_moved = 0
    for season, week in R2_LOOKAHEAD_CUTS:
        ids = _week_ids(sched, season, week)
        b2 = (
            base["R2"][base["R2"]["game_id"].isin(ids)]
            .sort_values("game_id")
            .reset_index(drop=True)
        )
        b1 = (
            base["R1"][base["R1"]["game_id"].isin(ids)]
            .sort_values("game_id")
            .reset_index(drop=True)
        )
        for mode in ("blank", "scramble"):
            alt = qb_state_pass(_mask_week_starters(sched, season, week, mode), qg)
            a2 = (
                alt["R2"][alt["R2"]["game_id"].isin(ids)]
                .sort_values("game_id")
                .reset_index(drop=True)
            )
            a1 = (
                alt["R1"][alt["R1"]["game_id"].isin(ids)]
                .sort_values("game_id")
                .reset_index(drop=True)
            )
            pd.testing.assert_frame_equal(b2, a2)
            n_compared += len(b2)
            if b1.equals(a1):
                raise SystemExit(
                    f"R1 starters for {season} week {week} did not move after {mode} of "
                    "kickoff IDs: the lookahead self-test would be vacuous"
                )
            r1_moved += 1
    return {
        "cuts": [list(c) for c in R2_LOOKAHEAD_CUTS],
        "modes": ["blank", "scramble"],
        "r2_week_rows_compared": int(n_compared),
        "r2_week_assignments_identical": True,
        "r1_week_assignments_moved": int(r1_moved),
        "passed": True,
        "rule": (
            "Blanking or scrambling home_qb_id and away_qb_id on the evaluated week W leaves "
            "Regime 2 starter assignments for week W bit-for-bit identical; Regime 1 assignments "
            "for week W move, so the check is not vacuous."
        ),
    }


def r2_no_lookahead_prediction_check(
    sched: pd.DataFrame,
    tg: pd.DataFrame,
    qg: pd.DataFrame,
    inj: pd.DataFrame,
    ref: pd.DataFrame,
    arm: str,
) -> dict:
    """R2 predictions for week W must not move if week W kickoff IDs are blanked."""
    season, week = R2_PRED_CUT
    prep_alt = prepare(_mask_week_starters(sched, season, week, "blank"), tg, qg, inj)
    alt = run_variant(prep_alt, arm, "R2")
    ids = ref.loc[(ref["season"] == season) & (ref["week"] == week), "game_id"]
    pa = ref.set_index("game_id").loc[ids, "model_only_prob"].to_numpy()
    pb = alt.set_index("game_id").loc[ids, "model_only_prob"].to_numpy()
    if not np.array_equal(pa, pb):
        raise SystemExit(
            "R2 predictions for the blanked week moved: evaluated-game starter lookahead"
        )
    return {
        "arm": arm,
        "regime": "R2",
        "cut": [season, week],
        "mode": "blank",
        "week_predictions_compared": int(len(ids)),
        "week_predictions_identical": True,
        "passed": True,
        "rule": (
            "Blanking home_qb_id and away_qb_id on the evaluated week W leaves Regime 2 "
            "model_only_prob for week W bit-for-bit identical."
        ),
    }


def _team_game_sides(sched: pd.DataFrame) -> pd.DataFrame:
    """One row per completed team-side, with the identifiable kickoff starter (or None)."""
    played = sched.loc[
        sched["played"],
        ["game_id", "season", "week", "home_team", "away_team", "home_qb_id", "away_qb_id"],
    ]
    sides = []
    for team_col, kick_col, side in (
        ("home_team", "home_qb_id", "h"),
        ("away_team", "away_qb_id", "a"),
    ):
        part = played[["game_id", "season", "week", team_col, kick_col]].rename(
            columns={team_col: "team", kick_col: "kick"}
        )
        part["side"] = side
        part["qb_id"] = part["kick"].map(identifiable_qb_id)
        sides.append(part)
    return pd.concat(sides, ignore_index=True)


def count_missing_kicks(sched: pd.DataFrame) -> dict:
    """Invariant: how many completed team-games have a missing/null kickoff starter."""
    sides = _team_game_sides(sched)
    missing = sides["qb_id"].isna()
    eval_mask = (
        sides["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)
        & (sides["week"] <= 18)
        & sides["game_id"].str.contains(B.REG_ID)
    )
    later_same_season = 0
    for r in sides.loc[missing, ["team", "season", "week", "game_id"]].itertuples(index=False):
        later = sides[
            (sides["team"] == r.team)
            & (sides["season"] == r.season)
            & (
                (sides["week"] > r.week)
                | ((sides["week"] == r.week) & (sides["game_id"] > r.game_id))
            )
        ]
        later_same_season += int(len(later) > 0)
    return {
        "dataset_completed_team_games": int(len(sides)),
        "dataset_missing_kick": int(missing.sum()),
        "eval_2018_2025_regular_team_games": int(eval_mask.sum()),
        "eval_2018_2025_regular_missing_kick": int((missing & eval_mask).sum()),
        "missing_kick_with_later_game_same_season": int(later_same_season),
        "definition": (
            "A team-game kick is missing when home_qb_id / away_qb_id is not a non-empty string "
            "on a completed game. The evaluated window is 2018-2025 regular-season weeks 1-18 "
            "(same REG_ID filter as the scoring frame). That window includes tied games "
            "(result == 0) that the 2,133-game scoring frame drops. "
            "missing_kick_with_later_game_same_season counts missing-kick team-games that are "
            "followed by another completed game for that team in the same season (the case the "
            "R2 null-kick rule changes)."
        ),
    }


def _next_completed_side(sched: pd.DataFrame, team: str, season: int, week: int, game_id: str):
    sides = _team_game_sides(sched)
    later = sides[
        (sides["team"] == team)
        & (sides["season"] == season)
        & ((sides["week"] > week) | ((sides["week"] == week) & (sides["game_id"] > game_id)))
    ].sort_values(["week", "game_id"])
    if later.empty:
        raise SystemExit(f"no later completed game for {team} in {season} after {game_id}")
    row = later.iloc[0]
    return str(row.game_id), str(row.side)


def r2_null_prior_kick_check(sched: pd.DataFrame, qg: pd.DataFrame) -> dict:
    """If the previous completed game in S has a missing kick, R2 is None, not an older QB."""
    base = qb_state_pass(sched, qg)
    cases = []

    def side_col(side: str) -> str:
        return f"{side}_qb_id"

    def r2_id(layers: dict, game_id: str, side: str):
        row = layers["R2"].loc[layers["R2"]["game_id"] == game_id].iloc[0]
        val = row[side_col(side)]
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return None
        return val

    # Mid-season: null the team's prior completed game and check the next one in S.
    mid_season, mid_week = 2023, 5
    mid = sched[
        (sched["season"] == mid_season) & (sched["week"] == mid_week) & sched["played"]
    ].iloc[0]
    mid_team, mid_kick_col = mid.home_team, "home_qb_id"
    if identifiable_qb_id(mid[mid_kick_col]) is None:
        raise SystemExit("mid-season fixture itself has a missing kick; pick another game")
    next_id, next_side = _next_completed_side(sched, mid_team, mid_season, mid_week, mid.game_id)
    older = r2_id(base, next_id, next_side)
    if older is None:
        raise SystemExit("mid-season baseline R2 starter is already None: vacuous check")
    s_mid = sched.copy()
    s_mid.loc[s_mid["game_id"] == mid.game_id, mid_kick_col] = None
    alt_mid = qb_state_pass(s_mid, qg)
    got_mid = r2_id(alt_mid, next_id, next_side)
    if got_mid is not None:
        raise SystemExit(
            f"R2 carried {got_mid!r} into {next_id} after a null kick in {mid.game_id}; expected None"
        )
    if got_mid == older:
        raise SystemExit("R2 reused the older starter after a null prior kick")
    cases.append(
        {
            "label": "mid_season",
            "nulled_game_id": str(mid.game_id),
            "season": mid_season,
            "week": int(mid_week),
            "team": mid_team,
            "next_game_id": next_id,
            "baseline_r2_starter": older,
            "r2_after_null_prior": got_mid,
        }
    )

    # Season opener: null the first completed game of S; the next game must not fall back to S-1.
    open_season = 2021
    first = (
        sched[(sched["season"] == open_season) & sched["played"]]
        .sort_values(["week", "kickoff_utc", "game_id"])
        .iloc[0]
    )
    open_team, open_kick_col = first.home_team, "home_qb_id"
    next_open_id, next_open_side = _next_completed_side(
        sched, open_team, open_season, int(first.week), first.game_id
    )
    older_open = r2_id(base, next_open_id, next_open_side)
    if older_open is None:
        raise SystemExit("season-opener baseline R2 starter is already None: vacuous check")
    s_open = sched.copy()
    s_open.loc[s_open["game_id"] == first.game_id, open_kick_col] = None
    alt_open = qb_state_pass(s_open, qg)
    got_open = r2_id(alt_open, next_open_id, next_open_side)
    if got_open is not None:
        raise SystemExit(
            f"R2 carried {got_open!r} into {next_open_id} after a null opening kick in "
            f"{first.game_id}; expected None (must not reuse the S-1 primary)"
        )
    cases.append(
        {
            "label": "season_opener",
            "nulled_game_id": str(first.game_id),
            "season": open_season,
            "week": int(first.week),
            "team": open_team,
            "next_game_id": next_open_id,
            "baseline_r2_starter": older_open,
            "r2_after_null_prior": got_open,
        }
    )
    return {
        "cases": cases,
        "r2_next_game_is_none": True,
        "passed": True,
        "rule": (
            "When a team's most recent completed game in season S has a missing/null kickoff "
            "starter, Regime 2 assigns None on the next game in S rather than carrying forward "
            "an older QB (including the S-1 primary after a null season opener)."
        ),
    }


# ------------------------------------------------------------------ statistics
def shown_pct(x: float) -> int:
    return int(f"{x * 100:.0f}")


def plan_for(d: pd.DataFrame) -> dict:
    return B._stratified_block_bootstrap_plan(
        d["season"].to_numpy(),
        d["week"].to_numpy(),
        block_weeks=BLOCK_WEEKS,
        n=N_BOOT,
        seed=SEED,
    )


def paired(diff: np.ndarray, d: pd.DataFrame) -> dict:
    """Paired log-loss difference (arm minus control) with the 2-week block bootstrap."""
    n = int(len(diff))
    if n == 0:
        return {"n": 0}
    draws = B._block_bootstrap_mean(diff, plan_for(d))
    lo, hi = B._percentile_ci(draws)
    degenerate = bool(lo == hi)
    return {
        "n": n,
        "delta_log_loss": float(diff.mean()),
        "ci95_low": None if degenerate else lo,
        "ci95_high": None if degenerate else hi,
        "ci_note": "undefined: one 2-week block per season" if degenerate else None,
        "_draws": draws,
    }


def gate_row(diff: np.ndarray, d: pd.DataFrame) -> dict:
    r = paired(diff, d)
    draws = r.pop("_draws")
    below = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    above = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    r["p_two_sided"] = float(min(1.0, 2 * min(below, above)))
    r["bonferroni_ci95_low"], r["bonferroni_ci95_high"] = (
        float(np.percentile(draws, 100 * ALPHA / 2 / len(CANDIDATES))),
        float(np.percentile(draws, 100 * (1 - ALPHA / 2 / len(CANDIDATES)))),
    )
    r["share_of_reps_below_zero"] = float(np.mean(draws < 0))
    r["unadjusted_ci_pass"] = bool(r["ci95_high"] is not None and r["ci95_high"] < 0.0)
    return r


def apply_multiplicity_gate(arms: dict[str, dict]) -> dict[str, dict]:
    """Set Holm-adjusted p-values and the adoption-gate flag on every pre-registered arm.

    ``passes_gate`` is True only when both conditions hold: the unadjusted 95% CI upper bound
    is strictly below 0.0000, and the Holm-Bonferroni adjusted p-value is strictly below 0.05
    across the three pre-registered arms. The same rule is used for Regime 1 adoption and for
    Regime 2 survival.
    """
    hp = holm({a: arms[a]["p_two_sided"] for a in CANDIDATES})
    for a in CANDIDATES:
        arms[a]["holm_p"] = hp[a]
        arms[a]["holm_pass"] = bool(hp[a] < ALPHA)
        arms[a]["passes_gate"] = bool(arms[a]["unadjusted_ci_pass"] and arms[a]["holm_pass"])
    return arms


def holm(p: dict[str, float]) -> dict[str, float]:
    order = sorted(p, key=lambda k: p[k])
    adj: dict[str, float] = {}
    running = 0.0
    for i, k in enumerate(order):
        running = max(running, min(1.0, (len(order) - i) * p[k]))
        adj[k] = running
    return adj


def slim_ci(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


# ------------------------------------------------------------------ slices
def load_label_module():
    spec = importlib.util.spec_from_file_location(
        "audit_model_only_errors", ROOT / "scripts" / "audit_model_only_errors.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["audit_model_only_errors"] = mod
    spec.loader.exec_module(mod)
    return mod


def slice_masks(d: pd.DataFrame, labels: pd.DataFrame, market: pd.DataFrame) -> dict:
    """Realized-starter slices, fixed by the control (V0, R1) and the stored market benchmark."""
    x = d[["game_id", "season", "week", "model_only_prob"]].merge(
        labels, on="game_id", how="left", validate="one_to_one"
    )
    x = x.merge(market, on="game_id", how="left", validate="one_to_one")
    if x["market_prob"].isna().any():
        raise SystemExit("frame rows without a benchmark market probability")
    hc, ac = x["h_qb_change"].to_numpy(float), x["a_qb_change"].to_numpy(float)
    known = ~(np.isnan(hc) | np.isnan(ac))
    chg = known & ((hc == 1) | (ac == 1))
    stable = known & (hc == 0) & (ac == 0)
    pm, pk = x["model_only_prob"].to_numpy(float), x["market_prob"].to_numpy(float)
    pick_home = pm >= 0.5
    gap = np.array(
        [
            abs(shown_pct(a) - shown_pct(b))
            for a, b in zip(
                np.where(pick_home, pm, 1 - pm), np.where(pick_home, pk, 1 - pk), strict=True
            )
        ]
    )
    return {
        "all_games": np.ones(len(x), bool),
        "qb_change_games": chg,
        "qb_change_and_gap_ge_10pp": chg & (gap >= GAP_PTS),
        "stable_qb_games": stable,
        "gap_ge_10pp_all": gap >= GAP_PTS,
    }


# ------------------------------------------------------------------ rendering helpers
def f4(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.4f}"


def ci_txt(r: dict) -> str:
    if r.get("ci95_low") is None:
        return "n/a"
    return f"[{r['ci95_low']:+.4f}, {r['ci95_high']:+.4f}]"


def replace_block(text: str, name: str, body: str) -> str:
    block = f"<!-- BEGIN GENERATED:{name} -->\n{body}\n<!-- END GENERATED:{name} -->"
    new, n = re.subn(GEN_RE.format(name=name), lambda _: block, text, flags=re.S)
    if n != 1:
        raise SystemExit(f"markdown marker block {name!r} not found exactly once")
    return new


def clean(o: object) -> object:
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def render_provenance(res: dict) -> str:
    p = res["provenance"]
    lines = [
        "| item | value |",
        "|---|---|",
        f"| repository_commit_sha | `{p['repository_commit_sha']}` |",
        f"| inputs_clean_at_run | {str(p['inputs_clean_at_run']).lower()} |",
        f"| generated_at_utc | {p['generated_at_utc']} |",
        f"| PBP vintage id | `{p['pbp_vintage_id']}` |",
        f"| E2 audit vintage id (PR #38) | `{p['e2_audit_vintage_id']}` |",
        f"| pbp_to_processed_verified | {str(p['pbp_to_processed_verified']).lower()} |",
        f"| on-disk processed matched rebuild | {str(p['on_disk_processed_matched_rebuild']).lower()} |",
        f"| team_games SHA-256 (on-disk) | `{p['team_games_sha256']}` |",
        f"| qb_games SHA-256 (on-disk) | `{p['qb_games_sha256']}` |",
        f"| team_games SHA-256 (rebuilt Parquet) | `{p['rebuilt_processed_file_sha256']['team_games_sha256']}` |",
        f"| qb_games SHA-256 (rebuilt Parquet) | `{p['rebuilt_processed_file_sha256']['qb_games_sha256']}` |",
        f"| team_games content SHA-256 (rebuild used in run) | `{p['rebuilt_processed_content_sha256']['team_games_content_sha256']}` |",
        f"| qb_games content SHA-256 (rebuild used in run) | `{p['rebuilt_processed_content_sha256']['qb_games_content_sha256']}` |",
        f"| baseline_components.parquet SHA-256 | `{p['baseline_components_sha256']}` |",
        f"| baseline_components.parquet untouched | {str(p['baseline_components_untouched']).lower()} |",
        f"| src tree SHA | `{p['src_tree_sha']}` |",
        f"| uv.lock SHA-256 | `{p['uv_lock_sha256']}` |",
        f"| library versions | nflreadpy {p['library_versions']['nflreadpy']}, lightgbm {p['library_versions']['lightgbm']} |",
        f"| Odds API calls | {p['odds_api_calls']} |",
        "",
        "PBP season SHA-256 (slim `download.PBP_COLS` files):",
        "",
        "| season | rows | SHA-256 |",
        "|---|---:|---|",
    ]
    lines += [f"| {m['season']} | {m['row_count']} | `{m['sha256']}` |" for m in p["pbp_seasons"]]
    return "\n".join(lines)


def render_training(res: dict) -> str:
    lines = [
        "| evaluated season S | replacement-prior seasons (< S) | starter-games | dropbacks | replacement EPA/dropback | LightGBM training seasons | stack pool seasons |",
        "|---:|---|---:|---:|---:|---|---|",
    ]
    for s, v in res["training_seasons"].items():
        ts = v["replacement_prior"]["training_seasons"]
        rng = f"{ts[0]} to {ts[-1]}" if ts else "none (neutral 0.0)"
        lines.append(
            f"| {s} | {rng} | {v['replacement_prior']['n_starter_games']} | "
            f"{v['replacement_prior']['n_dropbacks']:.0f} | "
            f"{v['replacement_prior']['replacement_epa_per_dropback']:+.4f} | "
            f"{v['lgbm_training_seasons']} | {v['stack_pool_seasons']} |"
        )
    return "\n".join(lines)


def render_gate(res: dict) -> str:
    parts = []
    for reg, title in (
        ("R1", "Regime 1: kickoff starter (oracle-starter upper bound), GATING"),
        ("R2", "Regime 2: prior-game carry-forward baseline, within-regime control, stress test"),
    ):
        g = res["gate"][reg]
        parts += [
            f"**{title}** (n = {g['n']})",
            "",
            "| arm | log loss | delta vs control | 95% CI | p (two-sided) | Holm p | Bonferroni 98.33% CI | unadjusted 95% CI < 0 | Holm p < 0.05 | passes gate |",
            "|---|---:|---:|---|---:|---:|---|---|---|---|",
            f"| {ARM_LABELS['V0']} | {g['log_loss']['V0']:.4f} | 0 | | | | | |",
        ]
        for a in CANDIDATES:
            r = g["arms"][a]
            parts.append(
                f"| {ARM_LABELS[a]} | {g['log_loss'][a]:.4f} | {r['delta_log_loss']:+.4f} | "
                f"{ci_txt(r)} | {r['p_two_sided']:.4f} | {r['holm_p']:.4f} | "
                f"[{r['bonferroni_ci95_low']:+.4f}, {r['bonferroni_ci95_high']:+.4f}] | "
                f"{'PASS' if r['unadjusted_ci_pass'] else 'FAIL'} | "
                f"{'PASS' if r['holm_pass'] else 'FAIL'} | "
                f"{'PASS' if r['passes_gate'] else 'FAIL'} |"
            )
        parts.append("")
    cross = res["gate"]["R2_vs_oracle_control"]
    parts += [
        "Supplementary: Regime 2 arms against the Regime 1 oracle control (V0 with the kickoff starter):",
        "",
        "| arm (R2) | delta vs V0 (R1) | 95% CI |",
        "|---|---:|---|",
    ]
    for a in ("V0", *CANDIDATES):
        r = cross[a]
        parts.append(f"| {ARM_LABELS[a]} | {r['delta_log_loss']:+.4f} | {ci_txt(r)} |")
    return "\n".join(parts)


def render_slices(res: dict) -> str:
    parts = []
    names = {
        "qb_change_games": "Realized QB-change games",
        "qb_change_and_gap_ge_10pp": "QB-change and >= 10 pp discrepancy games",
        "stable_qb_games": "Stable-QB games (regression check)",
    }
    for reg in REGIMES:
        parts += [
            f"**{reg}**",
            "",
            "| slice | n | arm | delta vs control | 95% CI |",
            "|---|---:|---|---:|---|",
        ]
        for key, label in names.items():
            for a in CANDIDATES:
                r = res["slices"][reg][key][a]
                parts.append(
                    f"| {label} | {r['n']} | {a} | {r['delta_log_loss']:+.4f} | {ci_txt(r)} |"
                )
        parts.append("")
    parts += ["**Season by season (delta vs control, 95% CI)**", ""]
    for reg in REGIMES:
        parts += [
            f"{reg}:",
            "",
            "| season | n | A | B | C |",
            "|---:|---:|---|---|---|",
        ]
        for s in EVAL_SEASONS:
            row = res["seasons"][reg][str(s)]
            cells = [f"{row[a]['delta_log_loss']:+.4f} {ci_txt(row[a])}" for a in CANDIDATES]
            parts.append(f"| {s} | {row['A']['n']} | " + " | ".join(cells) + " |")
        parts.append("")
    return "\n".join(parts)


def render_verdict(res: dict) -> str:
    v = res["verdict"]
    lines = [
        "| arm | Regime 1 gate (n = 2,133) | Regime 1 delta [95% CI] | Holm p | Regime 2 survival | Regime 2 delta [95% CI] |",
        "|---|---|---|---:|---|---|",
    ]
    for a in CANDIDATES:
        r1, r2 = res["gate"]["R1"]["arms"][a], res["gate"]["R2"]["arms"][a]
        lines.append(
            f"| {ARM_LABELS[a]} | {'PASS' if v['arms'][a]['gate_r1_pass'] else 'FAIL'} | "
            f"{r1['delta_log_loss']:+.4f} {ci_txt(r1)} | {r1['holm_p']:.4f} | "
            f"{'SURVIVES' if v['arms'][a]['survives_r2'] else 'DOES NOT SURVIVE'} | "
            f"{r2['delta_log_loss']:+.4f} {ci_txt(r2)} |"
        )
    lines += ["", f"Recommendation: **{v['recommendation']}**. {v['rule']}"]
    return "\n".join(lines)


def render_parity(res: dict) -> str:
    p = res["parity"]
    lines = [
        "| check | value |",
        "|---|---|",
        f"| frame size n | {p['n']} |",
        f"| V0 (R1) MODEL_ONLY log loss, this vintage | `{p['v0_r1_log_loss']!r}` |",
        f"| QB columns of V0 reproduce `build_features` bit for bit | {str(p['qb_columns_bit_exact']).lower()} |",
        f"| `qb_starter_changed` (R1) equals the error-audit change label | {str(p['change_flag_matches_audit_label']).lower()} |",
        f"| E2 audit `current_production` log loss (same harness, other vintage id) | `{p['e2_current_production_log_loss']!r}` |",
        f"| V0 equals the E2 `current_production` value bit for bit | {str(p['v0_equals_e2_current_production']).lower()} |",
        f"| cache-only MODEL_ONLY log loss (informational, other vintage) | `{p['cache_only_log_loss']!r}` |",
        f"| R2 scored team-sides whose assumed starter differs from the kickoff starter | {p['r2_team_sides_changed']} of {p['r2_team_sides_total']} |",
        f"| completed team-games with missing/null kick (dataset) | {p['missing_kick']['dataset_missing_kick']} of {p['missing_kick']['dataset_completed_team_games']} |",
        f"| completed team-games with missing/null kick (2018-2025 regular window) | {p['missing_kick']['eval_2018_2025_regular_missing_kick']} of {p['missing_kick']['eval_2018_2025_regular_team_games']} |",
        f"| missing-kick team-games with a later game in the same season | {p['missing_kick']['missing_kick_with_later_game_same_season']} |",
    ]
    lc = res["leakage_checks"]
    lines += [
        "",
        f"Layer leakage check (QB state, identities, priors): rows compared {lc['layer']['rows_compared']}, passed {str(lc['layer']['passed']).lower()}.",
    ]
    if lc.get("end_to_end"):
        e = lc["end_to_end"]
        lines.append(
            f"End-to-end leakage check (arm {e['arm']}, {e['regime']}, cut {e['cut'][0]} week {e['cut'][1]}): "
            f"{e['earlier_predictions_compared']} earlier predictions identical, "
            f"{e['later_predictions_moved']} later predictions moved, passed {str(e['passed']).lower()}."
        )
    if lc.get("r2_no_lookahead_layer"):
        r = lc["r2_no_lookahead_layer"]
        lines.append(
            "Regime 2 no-lookahead layer check (blank and scramble home_qb_id / away_qb_id on "
            f"weeks {r['cuts']}): {r['r2_week_rows_compared']} R2 week-W rows identical, "
            f"R1 moved in {r['r1_week_assignments_moved']} masked weeks, "
            f"passed {str(r['passed']).lower()}."
        )
    if lc.get("r2_no_lookahead_predictions"):
        r = lc["r2_no_lookahead_predictions"]
        lines.append(
            f"Regime 2 no-lookahead prediction check (arm {r['arm']}, {r['mode']} "
            f"{r['cut'][0]} week {r['cut'][1]}): {r['week_predictions_compared']} week-W "
            f"predictions identical, passed {str(r['passed']).lower()}."
        )
    if lc.get("r2_null_prior_kick"):
        r = lc["r2_null_prior_kick"]
        labels = ", ".join(c["label"] for c in r["cases"])
        lines.append(
            f"Regime 2 null-prior-kick check ({labels}): next-game R2 starter is None after a "
            f"missing kick in the previous completed game of the same season, "
            f"passed {str(r['passed']).lower()}."
        )
    return "\n".join(lines)


# ------------------------------------------------------------------ main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--skip-e2e-leakage", action="store_true")
    ap.add_argument("--expect-vintage", default=None)
    args = ap.parse_args()

    cache_before = sha256_file(CACHE)
    prov = provenance(args.allow_dirty)
    if args.expect_vintage and prov["pbp_vintage_id"] != args.expect_vintage:
        raise SystemExit(f"vintage {prov['pbp_vintage_id']} != expected {args.expect_vintage}")

    sched = load.load_schedules()
    sched = sched[sched["season"] >= C.FIRST_SEASON]
    tg, qg, lineage = load_processed_with_lineage(prov["pbp_seasons"])
    prov.update(lineage)
    inj = load.load_injury_counts()
    prep = prepare(sched, tg, qg, inj)

    # V0 in regime R1 must reproduce the production QB columns exactly.
    v0_cols = apply_arm(prep["feats"], prep["layers"]["R1"], "V0", prep["priors"])
    for c in (
        "h_qb_rate",
        "a_qb_rate",
        "qb_diff",
        "h_qb_exp",
        "a_qb_exp",
        "h_qb_change",
        "a_qb_change",
    ):
        if not np.array_equal(v0_cols[c].to_numpy(float), prep["feats"][c].to_numpy(float)):
            raise SystemExit(f"V0 QB column {c} does not reproduce build_features")

    lab_mod = load_label_module()
    labels = lab_mod.pregame_labels(sched, qg)
    lay1 = prep["layers"]["R1"].set_index("game_id")
    lab = labels.set_index("game_id")
    both = lab.dropna(subset=["h_qb_change"]).index
    h_ok = (
        lay1.loc[both, "h_qb_starter_changed"] == lab.loc[both, "h_qb_change"].astype(int)
    ).all()
    a_both = lab.dropna(subset=["a_qb_change"]).index
    a_ok = (
        lay1.loc[a_both, "a_qb_starter_changed"] == lab.loc[a_both, "a_qb_change"].astype(int)
    ).all()
    match = bool(h_ok and a_ok)
    if not match:
        raise SystemExit("qb_starter_changed (R1) differs from the error-audit change label")

    layer_check = layer_leakage_check(sched, tg, qg, inj)
    r2_layer_check = r2_no_lookahead_layer_check(sched, qg)
    r2_null_kick_check = r2_null_prior_kick_check(sched, qg)
    missing_kick = count_missing_kicks(sched)

    runs: dict[str, dict[str, pd.DataFrame]] = {r: {} for r in REGIMES}
    for reg in REGIMES:
        for arm in ARMS:
            runs[reg][arm] = run_variant(prep, arm, reg)
            print(f"{reg} {arm}: n={len(runs[reg][arm])}", flush=True)

    ref = runs["R1"]["V0"]
    ids = ref["game_id"].tolist()
    if len(ref) != EXPECTED_N:
        raise SystemExit(f"frame n={len(ref)} != {EXPECTED_N}")
    for reg in REGIMES:
        for arm in ARMS:
            if runs[reg][arm]["game_id"].tolist() != ids:
                raise SystemExit(f"frame mismatch {reg} {arm}")
    y = B.outcomes(ref)
    ll = {
        reg: {arm: B._ll(runs[reg][arm]["model_only_prob"].to_numpy(float), y) for arm in ARMS}
        for reg in REGIMES
    }

    # Global gate.
    gate: dict = {}
    for reg in REGIMES:
        arms = apply_multiplicity_gate(
            {a: gate_row(ll[reg][a] - ll[reg]["V0"], ref) for a in CANDIDATES}
        )
        gate[reg] = {
            "n": len(ref),
            "log_loss": {a: float(ll[reg][a].mean()) for a in ARMS},
            "arms": arms,
        }
    gate["R2_vs_oracle_control"] = {
        a: slim_ci(paired(ll["R2"][a] - ll["R1"]["V0"], ref)) for a in ("V0", *CANDIDATES)
    }

    # Slices (fixed by control R1 and the benchmark market column, label metadata only).
    cache_frame = lab_mod.scoring_frame()
    market = cache_frame[["game_id", "market_prob"]]
    masks = slice_masks(ref, labels, market)
    slices: dict = {reg: {} for reg in REGIMES}
    for reg in REGIMES:
        for name, m in masks.items():
            sub = ref[m].reset_index(drop=True)
            slices[reg][name] = {
                "V0_log_loss": float(ll[reg]["V0"][m].mean()),
                **{
                    a: {
                        **slim_ci(paired((ll[reg][a] - ll[reg]["V0"])[m], sub)),
                        "arm_log_loss": float(ll[reg][a][m].mean()),
                    }
                    for a in CANDIDATES
                },
            }
    seasons: dict = {reg: {} for reg in REGIMES}
    for reg in REGIMES:
        for s in EVAL_SEASONS:
            m = (ref["season"] == s).to_numpy()
            sub = ref[m].reset_index(drop=True)
            seasons[reg][str(s)] = {
                a: slim_ci(paired((ll[reg][a] - ll[reg]["V0"])[m], sub)) for a in CANDIDATES
            }

    e2e = None
    r2_pred_check = None
    if not args.skip_e2e_leakage:
        e2e = e2e_leakage_check(sched, tg, qg, inj, runs["R2"]["C"], "C", "R2")
        r2_pred_check = r2_no_lookahead_prediction_check(sched, tg, qg, inj, runs["R2"]["C"], "C")

    in_frame = set(ids)
    r1, r2 = (prep["layers"][r][prep["layers"][r]["game_id"].isin(in_frame)] for r in REGIMES)
    changed_sides = int(
        sum((r2[f"{s}_qb_id"].to_numpy() != r1[f"{s}_qb_id"].to_numpy()).sum() for s in ("h", "a"))
    )
    total_sides = int(2 * len(r2))

    arms_v = {
        a: {
            "gate_r1_pass": gate["R1"]["arms"][a]["passes_gate"],
            "survives_r2": gate["R2"]["arms"][a]["passes_gate"],
            "holm_p_r1": gate["R1"]["arms"][a]["holm_p"],
        }
        for a in CANDIDATES
    }
    go = [a for a in CANDIDATES if arms_v[a]["gate_r1_pass"] and arms_v[a]["survives_r2"]]
    verdict = {
        "arms": arms_v,
        "arms_passing_both": go,
        "recommendation": "GO" if go else "NO-GO",
        "rule": (
            "GO for a follow-up src/ PR only for an arm that passes the Regime 1 adoption gate and "
            "survives Regime 2; otherwise NO-GO and nothing is wired. The Regime 1 gate requires, "
            "on n = 2,133: (i) the upper bound of the unadjusted 95% CI strictly below 0.0000, and "
            "(ii) the Holm-Bonferroni adjusted p-value strictly below 0.05 across the three "
            "pre-registered arms. Regime 2 survival uses the same two conditions on the "
            "within-regime (R2 arm minus R2 control) delta."
        ),
        "gate_conditions": {
            "n": EXPECTED_N,
            "unadjusted_95ci_upper_bound_strictly_below": 0.0,
            "holm_bonferroni_alpha": ALPHA,
            "n_arms": len(CANDIDATES),
            "regime_2_survival": "same conditions on the within-regime R2 delta",
        },
    }

    if sha256_file(CACHE) != cache_before:
        raise SystemExit("baseline_components.parquet changed during the experiment")
    cache_ll = float(
        np.mean(B._ll(cache_frame["model_only_prob"].to_numpy(float), B.outcomes(cache_frame)))
    )
    e2_ll = json.loads((ROOT / "reports" / "e2_margin_model_summary.json").read_text())[
        "win_overall"
    ]["current_production"]["log_loss"]
    train = {}
    for s in range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        if s < C.WARMUP_SEASON:
            continue
        train[str(s)] = {
            "replacement_prior": prep["priors"][s],
            "lgbm_training_seasons": f"{C.FIRST_SEASON} to {s - 1}, plus weeks before the evaluated week of {s}",
            "stack_pool_seasons": (
                f"{C.WARMUP_SEASON} to {s - 1}, plus weeks before the evaluated week of {s}"
                if s > C.WARMUP_SEASON
                else "weeks before the evaluated week of 2016 (pool needs 150 games)"
            ),
        }
    res = {
        "provenance": prov,
        "design": {
            "arms": {a: {**ARMS[a], "label": ARM_LABELS[a]} for a in ARMS},
            "regimes": {
                "R1": "kickoff starter (home_qb_id / away_qb_id): oracle-starter upper bound",
                "R2": (
                    "pure prior-game carry-forward baseline with zero evaluated-game starter "
                    "lookahead: home_qb_id and away_qb_id of the evaluated game are never read, "
                    "not even as a candidate. If the team already has a completed game in season S "
                    "in a strictly earlier week, Regime 2 uses that previous game's kickoff starter. "
                    "If the team has no prior completed game in S (Week 1, or a later first game "
                    "after a week-1 bye), it uses the team's primary starter from season S-1 "
                    "(most starts, ties to the most recent), or unknown/None if that is unavailable. "
                    "If the most recent completed game in S has no identifiable starter, Regime 2 "
                    "assigns None rather than reusing an older starter from earlier in S or S-1. "
                    "Depth charts were not used: nflverse 2018 to 2024 weekly charts carry no "
                    "timestamp and the 2025 file has timestamps but no week, so no uniform "
                    "pre-Tuesday timestamp exists."
                ),
            },
            "replacement_pool": (
                "starter-games of seasons < S (2016 onward; 2015 is state burn-in) whose starter "
                f"had fewer than {LOW_SAMPLE_EFF_DROPBACKS:.0f} pre-game effective dropbacks or "
                "was not the team's previous starter; mean EPA per dropback weighted by dropbacks"
            ),
            "continuity_features": CONTINUITY_COLS,
            "feature_params": FeatureParams().__dict__,
            "lightgbm_params": gbm.PARAMS,
            "stack": "fit_stack over elo, kf, lgbm (MODEL_COMPONENTS); Ensemble never instantiated",
            "kalman": "stored per-season hyper-parameters (models/kf_params.json), shared by every arm",
            "gate": (
                "paired log loss, arm minus control, same vintage, 2-week block bootstrap, 10,000 "
                "reps, seed 20260. Adoption (Regime 1) and Regime 2 survival both require "
                "(i) unadjusted 95% CI upper bound strictly below 0.0000 on n = 2,133 and "
                "(ii) Holm-Bonferroni adjusted p < 0.05 across the three pre-registered arms. "
                "Bonferroni 98.33% intervals are reported but are not the decision criterion."
            ),
        },
        "training_seasons": train,
        "parity": {
            "n": len(ref),
            "v0_r1_log_loss": float(ll["R1"]["V0"].mean()),
            "qb_columns_bit_exact": True,
            "change_flag_matches_audit_label": match,
            "cache_only_log_loss": cache_ll,
            "e2_current_production_log_loss": e2_ll,
            "v0_equals_e2_current_production": bool(float(ll["R1"]["V0"].mean()) == e2_ll),
            "r2_team_sides_changed": changed_sides,
            "r2_team_sides_total": total_sides,
            "missing_kick": missing_kick,
        },
        "leakage_checks": {
            "layer": layer_check,
            "end_to_end": e2e,
            "r2_no_lookahead_layer": r2_layer_check,
            "r2_no_lookahead_predictions": r2_pred_check,
            "r2_null_prior_kick": r2_null_kick_check,
        },
        "gate": gate,
        "slices": slices,
        "seasons": seasons,
        "verdict": verdict,
        "command": "python scripts/audit_p3_1_qb_valuation.py",
    }
    res = clean(res)
    if args.no_write:
        print(json.dumps({"gate": res["gate"], "verdict": res["verdict"]}, indent=1))
        return
    JSON_OUT.write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
    text = MD_OUT.read_text()
    for name, fn in (
        ("verdict", render_verdict),
        ("provenance", render_provenance),
        ("training", render_training),
        ("gate", render_gate),
        ("diagnostics", render_slices),
        ("parity", render_parity),
    ):
        text = replace_block(text, name, fn(res))
    MD_OUT.write_text(text)
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
