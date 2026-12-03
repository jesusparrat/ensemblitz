"""P3.0b offline audit: point margin predicted directly (E2), one coherent distribution.

``mu`` is ``model_only_margin`` from a market-free walk-forward computed in this script
(``fit_stack`` over ``MODEL_COMPONENTS`` only; the full ``ALL_COMPONENTS`` market stack is never
instantiated). Win probability, the eleven outcome bands and the merged legacy seven bands all
come from ONE discrete margin distribution per game (a Stern normal, plus an optional Skellam
comparison). Nothing from the market (closing spread, total line, market probability) is an input
to the margin model, and those columns are dropped before the stack is fit.

Single PBP vintage: the current production comparator (``model_only`` win probability) and the
candidate are computed in the SAME market-free walk-forward on features rebuilt from the local
nflverse files in ``data/raw``. ``reports/baseline_components.parquet`` is hashed before and after
the run and is never an input to the primary gate or any paired statistic. One clearly labelled,
non-gating diagnostic restacks ``model_only`` from that cache alone with
``walk_forward_model_only()`` (never ``B.gate_metrics`` or ``B.walk_forward``) to show the
upstream vintage effect. The script never writes under ``src/``, ``reports/baseline_*`` or
``predictions/``.

Usage (after ``ensemblitz update`` has filled ``data/``, no other network access):

  python scripts/audit_e2_margin_model.py [--expect-vintage ID] [--no-write]

Writes ``reports/e2_margin_model_summary.json`` and ``docs/audit/e2-margin-model.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm, skellam

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz import outcome_bands as OB  # noqa: E402
from ensemblitz.data import download  # noqa: E402
from ensemblitz.features.build import FeatureParams, feature_columns  # noqa: E402
from ensemblitz.models import gbm  # noqa: E402
from ensemblitz.models.ensemble import MIN_POOL, MODEL_COMPONENTS, PROB_EPS, fit_stack  # noqa: E402
from ensemblitz.models.market import margin_to_prob  # noqa: E402  # sigmoid only; not a market input

EXPERIMENT_ID = "P3.0b"
JSON_OUT = ROOT / "reports" / "e2_margin_model_summary.json"
MD_OUT = ROOT / "docs" / "audit" / "e2-margin-model.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
ORIGINAL_CACHE_SHA256 = "b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6"
TEAM_GAMES = C.PROC_DIR / "team_games.parquet"
QB_GAMES = C.PROC_DIR / "qb_games.parquet"
EXPECTED_WIN_GAME_IDS_SHA256 = "6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144"

PBP_SEASONS = list(range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1))
EVAL_SEASONS = list(range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1))
FIRST_MU_SEASON = C.FIRST_BACKTEST_SEASON - 1  # OOS ``model_only_margin`` starts one season early
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
BAND_SMOOTHING = 0.5
FORBIDDEN_INPUTS = ("market_margin", "spread_line", "market_prob", "total_line", "market_total")
MERGE_7_FROM_11 = {
    "away_15": ["away_22p", "away_15_21"],
    "away_8_14": ["away_8_14"],
    "away_1_7": ["away_4_7", "away_1_3"],
    "tie": ["tie"],
    "home_1_7": ["home_1_3", "home_4_7"],
    "home_8_14": ["home_8_14"],
    "home_15": ["home_15_21", "home_22p"],
}
IDS11 = list(OB.BAND_IDS)
IDS7 = list(OB.LEGACY_BAND_IDS)
M7 = np.array([[1.0 if b11 in MERGE_7_FROM_11[b7] else 0.0 for b11 in IDS11] for b7 in IDS7])
HOME11 = [i for i, b in enumerate(IDS11) if b.startswith("home_")]
KEY_MARGINS = (3, 7)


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


def parquet_schema_hash(path: Path) -> str:
    schema = pq.ParquetFile(path).schema_arrow
    text = "\n".join(f"{f.name}:{f.type}" for f in schema)
    return hashlib.sha256(text.encode()).hexdigest()


def pbp_manifest() -> list[dict]:
    rows = []
    for s in PBP_SEASONS:
        p = C.RAW_DIR / f"pbp_{s}.parquet"
        if not p.is_file():
            raise SystemExit(f"missing {p}: run ensemblitz update first (no network used here)")
        rows.append(
            {
                "season": s,
                "source": (
                    f"nflverse-data release 'pbp' (play_by_play_{s}) via nflreadpy, "
                    "slimmed to download.PBP_COLS"
                ),
                "schema_hash": parquet_schema_hash(p),
                "sha256": sha256_file(p),
                "retrieved_at_utc": datetime.fromtimestamp(p.stat().st_mtime, UTC).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "file_size": int(p.stat().st_size),
                "row_count": int(pq.ParquetFile(p).metadata.num_rows),
            }
        )
    return rows


def processed_manifest() -> dict:
    """Hash the processed parquets that ``components_from_pipeline`` would otherwise load silently."""
    out: dict[str, object] = {}
    for name, path in (("team_games", TEAM_GAMES), ("qb_games", QB_GAMES)):
        if not path.is_file():
            raise SystemExit(
                f"missing {path}: run load.build_processed() first so the audit can hash it"
            )
        out[f"{name}_sha256"] = sha256_file(path)
        out[f"{name}_file_size"] = int(path.stat().st_size)
        out[f"{name}_file_mtime_utc"] = datetime.fromtimestamp(path.stat().st_mtime, UTC).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        out[f"{name}_row_count"] = int(pq.ParquetFile(path).metadata.num_rows)
    return out


def vintage_id(manifest: list[dict]) -> str:
    payload = "\n".join(f"{m['season']}:{m['sha256']}" for m in manifest)
    return f"nflverse-pbp-{PBP_SEASONS[0]}-{PBP_SEASONS[-1]}-{hashlib.sha256(payload.encode()).hexdigest()[:16]}"


def provenance(manifest: list[dict], vid: str, processed: dict | None = None) -> dict:
    other = {
        "schedules": C.RAW_DIR / "schedules.parquet",
        "schedules_history": C.RAW_DIR / "schedules_history.parquet",
        "injuries": C.RAW_DIR / "injuries.parquet",
        "kf_params": ROOT / "models" / "kf_params.json",
    }
    import lightgbm
    import nflreadpy

    return {
        "experiment_id": EXPERIMENT_ID,
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "original_baseline_components_sha256": sha256_file(CACHE),
        "baseline_components_untouched": sha256_file(CACHE) == ORIGINAL_CACHE_SHA256,
        "selected_pbp_vintage": vid,
        "pbp_seasons": manifest,
        "processed_inputs": processed or {},
        "other_inputs_sha256": {k: sha256_file(p) for k, p in other.items()},
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "origin_main_sha": git("rev-parse", "origin/main"),
        "src_tree_sha": git("rev-parse", "HEAD:src"),
        "uv_lock_sha256": sha256_file(ROOT / "uv.lock"),
        "model_version": C.MODEL_VERSION,
        "library_versions": {"nflreadpy": nflreadpy.__version__, "lightgbm": lightgbm.__version__},
        "model_configuration": {
            "stack_components_model_only": ["elo", "kf", "lgbm"],
            "stack_pool_min_games": MIN_POOL,
            "stack_prob_eps": PROB_EPS,
            "walk_forward_function": "walk_forward_model_only",
            "walk_forward_first_season": FIRST_MU_SEASON,
            "walk_forward_warmup_season": C.WARMUP_SEASON,
            "market_stack_instantiated": False,
            "lightgbm_params": gbm.PARAMS,
            "kalman_hyperparameters": "stored per season in models/kf_params.json (hash above)",
        },
        "feature_generation_configuration": {
            "feature_params": FeatureParams().__dict__,
            "gbm_feature_columns_no_market": feature_columns(False),
            "pbp_columns": download.PBP_COLS,
            "pbp_schema_hash_pbp_cols": download.pbp_schema_hash(),
        },
        "reproducibility_vs_pit": (
            "Reproducible against the selected frozen retrospective vintage: the hashes above "
            "identify the exact bytes. This is NOT historical point-in-time fidelity. nflverse "
            "play-by-play, schedules and injury files are retrospective and may have been "
            "corrected after each game; no archived point-in-time capture exists for 2015-2025, "
            "so no PIT claim is made."
        ),
    }


# ------------------------------------------------------------------ distributions
def band_edges() -> list[tuple[str, float, float]]:
    out = []
    for bid, lo, hi in OB.BANDS:
        out.append((bid, -np.inf if lo is None else lo, np.inf if hi is None else hi))
    return out


def fine_probs(cdf, tie_mass: float) -> dict:
    """Eleven-band masses, tie fixed at ``tie_mass`` and the rest rescaled.

    ``cdf(x)`` is the raw discrete CDF P(M <= x) at integer x (vectorised over games).
    Non-tie bands get (1 - tie_mass) * raw / (1 - raw_tie). Home-win probabilities:
    unconditional P(M > 0) = (1 - tie_mass) * raw_home / (1 - raw_tie);
    conditional on no tie P(M > 0 | M != 0) = raw_home / (1 - raw_tie), independent of tie_mass.
    """
    raw = {}
    for bid, lo, hi in band_edges():
        upper = 1.0 if np.isposinf(hi) else cdf(hi)
        lower = 0.0 if np.isneginf(lo) else cdf(lo - 1)
        raw[bid] = np.asarray(upper - lower, float)
    raw_tie = raw["tie"]
    nonzero = 1.0 - raw_tie
    cols = []
    for bid in IDS11:
        cols.append(
            np.full_like(nonzero, tie_mass) if bid == "tie" else (1 - tie_mass) * raw[bid] / nonzero
        )
    p11 = np.column_stack(cols)
    return {
        "p11": p11,
        "p7": p11 @ M7.T,
        "p_home_unconditional": p11[:, HOME11].sum(axis=1),
        "p_home_conditional": sum(raw[IDS11[i]] for i in HOME11) / nonzero,
        "raw_tie": raw_tie,
        "cdf": cdf,
    }


def stern_cdf(mu: np.ndarray, sigma: float):
    return lambda x: norm.cdf((x + 0.5 - mu) / sigma)


def skellam_cdf(lam_h: np.ndarray, lam_a: np.ndarray):
    return lambda x: skellam.cdf(x, lam_h, lam_a)


def pmf_from_cdf(cdf, k: int) -> np.ndarray:
    return np.asarray(cdf(k) - cdf(k - 1), float)


# ------------------------------------------------------------------ walk-forward parameters
def regular_played(wf: pd.DataFrame) -> pd.DataFrame:
    d = wf[wf["played"] & wf["result"].notna() & (wf["week"] <= 18)]
    return d[d["game_id"].str.contains(B.REG_ID)]


def season_parameters(reg: pd.DataFrame, season: int) -> dict:
    """Parameters for evaluating ``season``: every fit uses seasons strictly below it."""
    fit_seasons = [s for s in range(FIRST_MU_SEASON, season) if s in set(reg["season"])]
    mu_pool = reg[reg["season"].isin(fit_seasons)].dropna(subset=["model_only_margin"])
    x = mu_pool["model_only_margin"].to_numpy(float)
    y = mu_pool["result"].to_numpy(float)
    slope, intercept = np.polyfit(x, y, 1)
    resid = y - (intercept + slope * x)
    sigma = float(np.sqrt(np.sum(resid**2) / (len(y) - 2)))
    ref_seasons = [s for s in range(FIRST_MU_SEASON, season) if s in set(reg["season"])]
    ref = reg[reg["season"].isin(ref_seasons)]
    margins = ref["result"].to_numpy(int)
    counts = np.array([np.sum([OB.band_for_margin(m) == b for m in margins]) for b in IDS11], float)
    counts7 = M7 @ counts
    return {
        "season": int(season),
        "mu_mapping_training_seasons": fit_seasons,
        "mu_mapping_n_games": int(len(y)),
        "mu_intercept": float(intercept),
        "mu_slope": float(slope),
        "sigma_training_seasons": fit_seasons,
        "sigma": sigma,
        "tie_mass_training_seasons": ref_seasons,
        "tie_mass_n_games": int(len(margins)),
        "tie_mass_n_ties": int(np.sum(margins == 0)),
        "tie_mass": float(np.mean(margins == 0)),
        "band_reference_training_seasons": ref_seasons,
        "band_reference_n_games": int(len(margins)),
        "band_reference_counts_11": {b: int(c) for b, c in zip(IDS11, counts, strict=True)},
        "band_reference_p11": ((counts + BAND_SMOOTHING) / (counts.sum() + BAND_SMOOTHING * 11)),
        "band_reference_p7": ((counts7 + BAND_SMOOTHING) / (counts7.sum() + BAND_SMOOTHING * 7)),
    }


def leakage_self_check(reg: pd.DataFrame, params: dict) -> None:
    """Parameters for S must not move when results and mu from season S onward are altered."""
    rng = np.random.default_rng(0)
    for s in EVAL_SEASONS:
        alt = reg.copy()
        later = (alt["season"] >= s).to_numpy()
        alt.loc[later, "result"] = rng.permutation(alt.loc[later, "result"].to_numpy()) + 17
        alt.loc[later, "model_only_margin"] = alt.loc[later, "model_only_margin"] * -3.0
        got = season_parameters(alt, s)
        for key in ("mu_intercept", "mu_slope", "sigma", "tie_mass"):
            assert got[key] == params[s][key], f"lookahead in {key} for season {s}"
        assert np.array_equal(got["band_reference_p11"], params[s]["band_reference_p11"])


# ------------------------------------------------------------------ metrics
def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    idx = np.minimum((p * bins).astype(int), bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.sum() / len(p) * abs(p[m].mean() - y[m].mean())
    return float(total)


def win_scores(p: np.ndarray, y: np.ndarray) -> dict:
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return {
        "n": int(len(y)),
        "log_loss": float(np.mean(B._ll(p, y))),
        "brier": float(np.mean((p - y) ** 2)),
        "ece_10_equal_width": ece(p, y),
        "accuracy": float(np.mean((p > 0.5) == (y == 1))),
    }


def band_nll(p: np.ndarray, realized: np.ndarray) -> np.ndarray:
    return -np.log(np.clip(p[np.arange(len(p)), realized], 1e-12, 1.0))


def band_rps(p: np.ndarray, realized: np.ndarray) -> np.ndarray:
    k = p.shape[1]
    obs = np.zeros_like(p)
    obs[np.arange(len(p)), realized] = 1.0
    diff = np.cumsum(p, axis=1)[:, :-1] - np.cumsum(obs, axis=1)[:, :-1]
    return np.sum(diff**2, axis=1) / (k - 1)


def paired_ci(diff: np.ndarray, plan: dict) -> dict:
    draws = B._block_bootstrap_mean(diff, plan)
    lo, hi = B._percentile_ci(draws)
    return {
        "mean_difference": float(diff.mean()),
        "ci95": [lo, hi],
        "share_of_reps_below_zero": float(np.mean(draws < 0)),
    }


def plan_for(d: pd.DataFrame) -> dict:
    return B._stratified_block_bootstrap_plan(
        d["season"].to_numpy(), d["week"].to_numpy(), block_weeks=BLOCK_WEEKS, n=N_BOOT, seed=SEED
    )


# ------------------------------------------------------------------ market-free model_only stack
MODEL_ONLY_COLS = [
    "game_id",
    "season",
    "week",
    "played",
    "result",
    "total",  # realized points; required by fit_stack, not a market input
    "kf_total",
    "elo_prob",
    "elo_margin",
    "kf_prob",
    "kf_margin",
    "lgbm_prob",
    "lgbm_margin",
]
MARKET_SIDE_COLS = list(FORBIDDEN_INPUTS) + ["lgbm_mkt_prob", "lgbm_mkt_margin"]


def drop_market_columns(df: pd.DataFrame) -> pd.DataFrame:
    drop = [c for c in MARKET_SIDE_COLS if c in df.columns]
    return df.drop(columns=drop) if drop else df


def assert_no_market_columns(df: pd.DataFrame, where: str) -> None:
    present = [c for c in MARKET_SIDE_COLS if c in df.columns]
    if present:
        raise SystemExit(f"market columns present in {where}: {present}")


def add_gbm_model_only(df: pd.DataFrame) -> pd.DataFrame:
    """Walk-forward LightGBM using only the market-free feature set; never fits ``lgbm_mkt``."""
    df = df.copy()
    base = feature_columns(False)
    df["lgbm_margin"] = np.nan
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.WARMUP_SEASON or not batch["played"].all():
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        train = df[earlier & df["played"] & df["result"].notna()]
        if len(train) < 200:
            continue
        df.loc[batch.index, "lgbm_margin"] = gbm.fit_predict(train, batch, base, market=False)
    df["lgbm_prob"] = margin_to_prob(df["lgbm_margin"])
    return df


def model_only_components() -> pd.DataFrame:
    """Rebuild Elo, Kalman and market-free LightGBM features without the market stack."""
    from ensemblitz import pipeline as P

    feats = P.make_features()
    feats, _ = P.add_kf(feats, int(feats["season"].max()), stored=P.load_kf_params())
    feats = add_gbm_model_only(feats)
    feats = drop_market_columns(feats)
    d = feats[feats["season"].between(C.WARMUP_SEASON, C.LAST_BACKTEST_SEASON)]
    missing = [c for c in MODEL_ONLY_COLS if c not in d.columns]
    if missing:
        raise SystemExit(f"model-only feature frame missing columns: {missing}")
    out = (
        d[d["played"]][MODEL_ONLY_COLS]
        .sort_values(["season", "week", "game_id"])
        .reset_index(drop=True)
    )
    assert_no_market_columns(out, "model_only_components")
    return out


def walk_forward_model_only(
    df: pd.DataFrame, first: int = FIRST_MU_SEASON
) -> tuple[pd.DataFrame, list]:
    """Refit the model-only stack before each (season, week). Never instantiates Ensemble."""
    assert_no_market_columns(df, "walk_forward_model_only input")
    df = df.copy().reset_index(drop=True)
    df["model_only_prob"] = np.nan
    df["model_only_margin"] = np.nan
    need = [f"{c}_prob" for c in MODEL_COMPONENTS]
    folds: list[dict] = []
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < first or week > 18:
            continue
        earlier = (df["season"] < season) | ((df["season"] == season) & (df["week"] < week))
        pool = df[earlier & df["played"] & df["result"].notna() & (df["season"] >= C.WARMUP_SEASON)]
        pool = pool.dropna(subset=need)
        if len(pool) < MIN_POOL:
            continue
        last_in_pool = pool[["season", "week"]].apply(tuple, axis=1).max()
        assert last_in_pool < (season, week), f"leakage in fold {season}/{week}"
        model = fit_stack(pool, list(MODEL_COMPONENTS))
        df.loc[batch.index, "model_only_prob"] = model.prob(batch)
        df.loc[batch.index, "model_only_margin"] = model.margin(batch)
        folds.append(
            {
                "season": int(season),
                "week": int(week),
                "n_pool": int(len(pool)),
                "components": list(MODEL_COMPONENTS),
            }
        )
    assert_no_market_columns(df, "walk_forward_model_only output")
    return df, folds


def scoring_frame_model_only(df: pd.DataFrame) -> pd.DataFrame:
    """Ties-excluded regular-season 2018-2025 games with a valid model_only probability."""
    d = df[df["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)].dropna(
        subset=["model_only_prob", "result"]
    )
    p = d["model_only_prob"].to_numpy(dtype=float)
    valid = np.isfinite(p) & (p >= 0.0) & (p <= 1.0)
    return d.loc[valid & (d["result"].to_numpy(float) != 0)].reset_index(drop=True)


def first_season_parity(components: pd.DataFrame, wf: pd.DataFrame) -> dict:
    """``first=2017`` must match ``first=2018`` on 2018-2025 model_only (no cross-fold leak)."""
    other, _ = walk_forward_model_only(components, first=C.FIRST_BACKTEST_SEASON)
    ev = wf["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)
    cols = ["game_id", "model_only_prob", "model_only_margin"]
    a = wf.loc[ev, cols].sort_values("game_id").reset_index(drop=True)
    b = (
        other.loc[
            other["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON),
            cols,
        ]
        .sort_values("game_id")
        .reset_index(drop=True)
    )
    if a["game_id"].tolist() != b["game_id"].tolist():
        raise SystemExit("first=2017 and first=2018 produced different 2018-2025 game ids")
    # Treat pairwise NaNs as equal (playoff / pre-pool rows are left as NaN).
    nan_p = a["model_only_prob"].isna().to_numpy()
    nan_m = a["model_only_margin"].isna().to_numpy()
    if (
        not (nan_p == b["model_only_prob"].isna().to_numpy()).all()
        or not (nan_m == b["model_only_margin"].isna().to_numpy()).all()
    ):
        raise SystemExit("first=2017 and first=2018 NaN patterns differ on 2018-2025")
    finite_p = ~nan_p
    finite_m = ~nan_m
    same_p = bool(
        np.array_equal(
            a.loc[finite_p, "model_only_prob"].to_numpy(),
            b.loc[finite_p, "model_only_prob"].to_numpy(),
        )
    )
    same_m = bool(
        np.array_equal(
            a.loc[finite_m, "model_only_margin"].to_numpy(),
            b.loc[finite_m, "model_only_margin"].to_numpy(),
        )
    )
    if not (same_p and same_m):
        raise SystemExit(
            "walk_forward_model_only(first=2017) and first=2018 differ on 2018-2025 model_only"
        )
    return {
        "compared_first_seasons": [FIRST_MU_SEASON, C.FIRST_BACKTEST_SEASON],
        "seasons_checked": list(EVAL_SEASONS),
        "model_only_prob_identical": True,
        "model_only_margin_identical": True,
        "n_rows_compared": int(len(a)),
        "note": (
            "zero cross-fold state leak: 2018-2025 current_production does not depend on whether "
            "2017 folds are scored"
        ),
    }


def cache_only_model_only_diagnostic(fresh_log_loss: float) -> dict:
    """Restack model_only from the original cache. Not used in the primary gate.

    Drops market columns, then calls ``walk_forward_model_only``. Never calls
    ``B.gate_metrics``, ``B.walk_forward``, or the market stack.
    """
    cached = drop_market_columns(B.load_cache())
    assert_no_market_columns(cached, "cache diagnostic input")
    wf, _ = walk_forward_model_only(cached, first=FIRST_MU_SEASON)
    frame = scoring_frame_model_only(wf)
    y = B.outcomes(frame)
    scores = win_scores(frame["model_only_prob"].to_numpy(float), y)
    return {
        "label": "informational only, not used in any paired statistic or gate",
        "note": (
            "production model_only restacked from the original cache alone via "
            "walk_forward_model_only (cache-only run, not used in the primary gate) versus the "
            "fresh single-vintage arm; shows the size of the upstream vintage effect"
        ),
        "cache_only_model_only_log_loss": scores["log_loss"],
        "cache_only_n_games": int(len(frame)),
        "fresh_vintage_model_only_log_loss": fresh_log_loss,
    }


# ------------------------------------------------------------------ audit
def band_summary(p11, p7, real11, real7, ref11, ref7, plan) -> dict:
    out = {}
    for label, p, r, ref in (("11_band", p11, real11, ref11), ("7_band", p7, real7, ref7)):
        nll, rps = band_nll(p, r), band_rps(p, r)
        nll_ref, rps_ref = band_nll(ref, r), band_rps(ref, r)
        out[label] = {
            "nll": float(nll.mean()),
            "rps": float(rps.mean()),
            "reference_nll": float(nll_ref.mean()),
            "reference_rps": float(rps_ref.mean()),
            "nll_minus_reference": paired_ci(nll - nll_ref, plan),
            "rps_minus_reference": paired_ci(rps - rps_ref, plan),
        }
    return out


def per_season_rows(d: pd.DataFrame, cols: dict[str, np.ndarray], y: np.ndarray) -> dict:
    out = {}
    for s in sorted(d["season"].unique()):
        m = (d["season"] == s).to_numpy()
        out[int(s)] = {k: win_scores(v[m], y[m]) for k, v in cols.items()}
    return out


def run(expect_vintage: str | None) -> dict:
    cache_before = sha256_file(CACHE)
    if cache_before != ORIGINAL_CACHE_SHA256:
        raise SystemExit("reports/baseline_components.parquet differs from the recorded original")
    manifest = pbp_manifest()
    vid = vintage_id(manifest)
    if expect_vintage and expect_vintage != vid:
        raise SystemExit(f"PBP vintage mismatch: expected {expect_vintage}, found {vid}")
    processed = processed_manifest()
    prov = provenance(manifest, vid, processed)

    components = model_only_components()
    wf, folds = walk_forward_model_only(components, first=FIRST_MU_SEASON)
    parity = first_season_parity(components, wf)
    d = scoring_frame_model_only(wf)
    y = B.outcomes(d)
    if (
        set(d["season"].astype(int)) != set(EVAL_SEASONS)
        or int((d["season"] == FIRST_MU_SEASON).sum()) != 0
    ):
        raise SystemExit("evaluation frame must be regular-season 2018-2025 only (2017 excluded)")
    win_ids_sha = hashlib.sha256("\n".join(sorted(d["game_id"].astype(str))).encode()).hexdigest()
    if win_ids_sha != EXPECTED_WIN_GAME_IDS_SHA256:
        raise SystemExit(
            f"win-population game-id hash {win_ids_sha} != recorded {EXPECTED_WIN_GAME_IDS_SHA256}"
        )
    reg = regular_played(wf)
    reg = reg[reg["season"].between(FIRST_MU_SEASON, C.LAST_BACKTEST_SEASON)]

    band_pop = reg[reg["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)].dropna(
        subset=["model_only_margin", "kf_total"]
    )
    ids_win = set(d["game_id"])
    assert ids_win <= set(band_pop["game_id"]), "win population must be inside band population"

    params = {s: season_parameters(reg, s) for s in EVAL_SEASONS}
    leakage_self_check(reg, params)

    def distributions(frame: pd.DataFrame) -> dict[str, dict]:
        res: dict[str, dict] = {
            k: {"p11": [], "p7": [], "pc": [], "pu": [], "idx": []} for k in ("stern", "skellam")
        }
        ref11 = np.zeros((len(frame), 11))
        ref7 = np.zeros((len(frame), 7))
        for s in EVAL_SEASONS:
            m = (frame["season"] == s).to_numpy()
            if not m.any():
                continue
            pr = params[s]
            mu_raw = frame.loc[m, "model_only_margin"].to_numpy(float)
            mu = pr["mu_intercept"] + pr["mu_slope"] * mu_raw
            tot = frame.loc[m, "kf_total"].to_numpy(float)
            lam_h = np.clip((tot + mu_raw) / 2, 0.5, None)
            lam_a = np.clip((tot - mu_raw) / 2, 0.5, None)
            for name, cdf in (
                ("stern", stern_cdf(mu, pr["sigma"])),
                ("skellam", skellam_cdf(lam_h, lam_a)),
            ):
                fp = fine_probs(cdf, pr["tie_mass"])
                res[name]["p11"].append(fp["p11"])
                res[name]["p7"].append(fp["p7"])
                res[name]["pc"].append(fp["p_home_conditional"])
                res[name]["pu"].append(fp["p_home_unconditional"])
                res[name]["idx"].append(np.flatnonzero(m))
                res[name].setdefault("raw_tie", []).append(fp["raw_tie"])
                res[name].setdefault("key", []).append(
                    {k: pmf_from_cdf(cdf, k) + pmf_from_cdf(cdf, -k) for k in KEY_MARGINS}
                )
                res[name].setdefault("sigma", []).append(np.full(m.sum(), pr["sigma"]))
            ref11[m] = pr["band_reference_p11"]
            ref7[m] = pr["band_reference_p7"]
        out = {}
        for name, r in res.items():
            order = np.concatenate(r["idx"])
            inv = np.argsort(order)
            key = {k: np.concatenate([x[k] for x in r["key"]])[inv] for k in KEY_MARGINS}
            out[name] = {
                "p11": np.vstack(r["p11"])[inv],
                "p7": np.vstack(r["p7"])[inv],
                "p_home_conditional": np.concatenate(r["pc"])[inv],
                "p_home_unconditional": np.concatenate(r["pu"])[inv],
                "raw_tie": np.concatenate(r["raw_tie"])[inv],
                "key": key,
            }
        out["reference"] = {"p11": ref11, "p7": ref7}
        return out

    win_dist = distributions(d)
    band_dist = distributions(band_pop)
    production = d["model_only_prob"].to_numpy(float)
    cand = win_dist["stern"]["p_home_conditional"]
    skel = win_dist["skellam"]["p_home_conditional"]

    plan = plan_for(d)
    ll_prod = B._ll(np.clip(production, 1e-4, 1 - 1e-4), y)
    ll_cand = B._ll(np.clip(cand, 1e-4, 1 - 1e-4), y)
    ll_skel = B._ll(np.clip(skel, 1e-4, 1 - 1e-4), y)
    br = lambda p: (np.clip(p, 1e-4, 1 - 1e-4) - y) ** 2  # noqa: E731
    gate_ci = paired_ci(ll_cand - ll_prod, plan)
    gate_pass = bool(gate_ci["ci95"][1] < 0.0)

    mask_19 = (d["season"] >= C.FIRST_BACKTEST_SEASON + 1).to_numpy()
    d19 = d[mask_19].reset_index(drop=True)
    sens19 = paired_ci((ll_cand - ll_prod)[mask_19], plan_for(d19))

    cols = {"current_production": production, "stern_normal": cand, "skellam": skel}
    overall = {k: win_scores(v, y) for k, v in cols.items()}
    unc = win_dist["stern"]["p_home_unconditional"]
    overall["stern_normal_unconditional_diagnostic"] = {
        "note": "P(home win) including tie mass on the home-win side only; not comparable to a ties-excluded binary score",
        "mean_p_home_unconditional": float(unc.mean()),
        "mean_p_home_conditional": float(cand.mean()),
    }

    realized = band_pop["result"].to_numpy(int)
    real11 = np.array([IDS11.index(OB.band_for_margin(m)) for m in realized])
    real7 = np.array([IDS7.index(OB.band_for_margin(m, IDS7)) for m in realized])
    assert np.array_equal(np.argmax(M7[:, real11], axis=0), real7), "7-from-11 merge mismatch"
    bplan = plan_for(band_pop)
    ref = band_dist["reference"]
    bands = {
        "population": {
            "n_games": int(len(band_pop)),
            "n_ties": int(np.sum(realized == 0)),
            "scope": "played regular-season games 2018-2025 with a mu; ties included",
        },
        "stern_normal": band_summary(
            band_dist["stern"]["p11"],
            band_dist["stern"]["p7"],
            real11,
            real7,
            ref["p11"],
            ref["p7"],
            bplan,
        ),
        "skellam": band_summary(
            band_dist["skellam"]["p11"],
            band_dist["skellam"]["p7"],
            real11,
            real7,
            ref["p11"],
            ref["p7"],
            bplan,
        ),
    }
    for label, p11, p7 in (
        ("stern_normal", band_dist["stern"]["p11"], band_dist["stern"]["p7"]),
        ("skellam", band_dist["skellam"]["p11"], band_dist["skellam"]["p7"]),
    ):
        for key, pa, pb, ra, rb in (
            ("11_band", p11, ref["p11"], real11, real11),
            ("7_band", p7, ref["p7"], real7, real7),
        ):
            bands[label][key]["per_season"] = {
                int(s): {
                    "nll": float(band_nll(pa[m], ra[m]).mean()),
                    "rps": float(band_rps(pa[m], ra[m]).mean()),
                    "reference_nll": float(band_nll(pb[m], rb[m]).mean()),
                    "reference_rps": float(band_rps(pb[m], rb[m]).mean()),
                }
                for s in EVAL_SEASONS
                for m in [(band_pop["season"] == s).to_numpy()]
            }

    def calib_rows(p11: np.ndarray, ref11: np.ndarray) -> list[dict]:
        return [
            {
                "band": b,
                "realized_freq": float(np.mean(real11 == i)),
                "predicted_mean": float(p11[:, i].mean()),
                "reference_mean": float(ref11[:, i].mean()),
                "predicted_over_realized": float(
                    p11[:, i].mean() / max(np.mean(real11 == i), 1e-12)
                ),
            }
            for i, b in enumerate(IDS11)
        ]

    abs_real = np.abs(realized)
    key_numbers = {}
    for name in ("stern", "skellam"):
        key_numbers[name] = {
            f"abs_margin_{k}": {
                "realized_freq": float(np.mean(abs_real == k)),
                "predicted_mean": float(band_dist[name]["key"][k].mean()),
            }
            for k in KEY_MARGINS
        }
        key_numbers[name]["abs_margin_3_or_7"] = {
            "realized_freq": float(np.mean(np.isin(abs_real, KEY_MARGINS))),
            "predicted_mean": float(sum(band_dist[name]["key"][k] for k in KEY_MARGINS).mean()),
        }
        key_numbers[name]["mean_raw_tie_mass_before_replacement"] = float(
            band_dist[name]["raw_tie"].mean()
        )
    key_numbers["dispersion"] = {
        "realized_margin_sd": float(realized.std(ddof=1)),
        "mean_kf_total": float(band_pop["kf_total"].mean()),
        "skellam_sd_mean": float(np.sqrt(band_pop["kf_total"].clip(lower=1.0)).mean()),
        "stern_sigma_mean": float(
            band_pop["season"].map({s: params[s]["sigma"] for s in EVAL_SEASONS}).mean()
        ),
    }
    key_numbers["reference"] = {
        f"abs_margin_{k}": {"note": "empirical reference has no per-integer resolution"}
        for k in KEY_MARGINS
    }

    coherence = {}
    for name in ("stern", "skellam"):
        for pop_name, dist in (
            ("win_population", win_dist[name]),
            ("band_population", band_dist[name]),
        ):
            p11, p7 = dist["p11"], dist["p7"]
            coherence[f"{name}_{pop_name}"] = {
                "n_games": int(len(p11)),
                "max_abs_sum11_minus_1": float(np.abs(p11.sum(axis=1) - 1).max()),
                "max_abs_sum7_minus_1": float(np.abs(p7.sum(axis=1) - 1).max()),
                "max_abs_home_bands_minus_p_home_unconditional": float(
                    np.abs(p11[:, HOME11].sum(axis=1) - dist["p_home_unconditional"]).max()
                ),
                "max_abs_conditional_minus_home_over_one_minus_tie": float(
                    np.abs(
                        dist["p_home_conditional"]
                        - dist["p_home_unconditional"]
                        / (1 - params_tie(d, params, pop_name, win_dist, band_pop))
                    ).max()
                ),
                "min_probability": float(min(p11.min(), p7.min())),
            }
    tol = 1e-12
    coherent = all(
        v["max_abs_sum11_minus_1"] < tol
        and v["max_abs_sum7_minus_1"] < tol
        and v["max_abs_home_bands_minus_p_home_unconditional"] < tol
        and v["max_abs_conditional_minus_home_over_one_minus_tie"] < tol
        for v in coherence.values()
    )

    cache_after = sha256_file(CACHE)
    assert cache_after == cache_before == ORIGINAL_CACHE_SHA256, "baseline cache was modified"
    diag_cached = cache_only_model_only_diagnostic(overall["current_production"]["log_loss"])
    assert sha256_file(CACHE) == ORIGINAL_CACHE_SHA256

    out = {
        "provenance": prov,
        "design": design_block(),
        "per_season_parameters": [
            {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in params[s].items()}
            for s in EVAL_SEASONS
        ],
        "population": {
            "win_games": int(len(d)),
            "win_game_ids_sha256": win_ids_sha,
            "matches_production_scoring_frame_sha256": EXPECTED_WIN_GAME_IDS_SHA256,
            "seasons": [int(d["season"].min()), int(d["season"].max())],
            "evaluated_seasons": list(EVAL_SEASONS),
            "n_games_from_2017_in_evaluation": 0,
            "forbidden_inputs_not_used": list(FORBIDDEN_INPUTS),
            "market_stack_instantiated": False,
            "walk_forward": "walk_forward_model_only (MODEL_COMPONENTS only, no Ensemble)",
        },
        "first_season_parity": parity,
        "primary_gate": {
            "metric": "paired win-probability log loss, candidate (stern_normal, conditional on no tie) minus current_production (model_only)",
            "bootstrap": {
                "n_boot": N_BOOT,
                "seed": SEED,
                "block_weeks": BLOCK_WEEKS,
                "stratified_by": "season",
                "interval": "percentile 95%",
            },
            "rule": "PASS only if the upper bound of the 95% CI is strictly < 0.0000",
            **gate_ci,
            "verdict": "PASS" if gate_pass else "FAIL",
            "exploratory_sensitivity_seasons_2019_2025": {
                "label": "exploratory, non-gating (seasons with at least two training seasons)",
                "n_games": int(mask_19.sum()),
                **sens19,
            },
            "skellam_minus_production_exploratory": paired_ci(ll_skel - ll_prod, plan),
            "stern_minus_skellam_exploratory": paired_ci(ll_cand - ll_skel, plan),
        },
        "win_overall": overall,
        "win_by_season": per_season_rows(d, cols, y),
        "win_brier_difference_vs_production": paired_ci(br(cand) - br(production), plan),
        "bands_secondary_non_gating": bands,
        "band_calibration_11": {
            "stern_normal": calib_rows(band_dist["stern"]["p11"], ref["p11"]),
            "skellam": calib_rows(band_dist["skellam"]["p11"], ref["p11"]),
        },
        "key_numbers": key_numbers,
        "coherence": {"tolerance": tol, "all_exact": coherent, "checks": coherence},
        "diagnostic_cached_vs_fresh": diag_cached,
        "walk_forward_folds_n": len(folds),
        "leakage_self_check": "passed: parameters for S unchanged when results and mu from S onward are altered",
    }
    return out


def params_tie(d, params, pop_name, win_dist, band_pop) -> np.ndarray:
    frame = d if pop_name == "win_population" else band_pop
    return frame["season"].map({s: params[s]["tie_mass"] for s in EVAL_SEASONS}).to_numpy(float)


def design_block() -> dict:
    return {
        "mu": (
            f"model_only_margin from walk_forward_model_only(first={FIRST_MU_SEASON}), "
            "fit_stack over MODEL_COMPONENTS only; the ALL_COMPONENTS market stack is never instantiated"
        ),
        "mu_mapping": "OLS result ~ a + b * mu on seasons < S (regular season, ties included)",
        "sigma": "residual sd (ddof 2) of that mapping on seasons < S; one value per evaluated season",
        "tie_mass": "share of regular-season ties (margin 0) in seasons 2017..S-1; unconditional P(margin = 0)",
        "stern_normal": "raw P(M<=x) = Phi((x + 0.5 - mu') / sigma) at integer x; margin 0 replaced by tie_mass and the other bands rescaled by (1 - tie_mass) / (1 - raw P(M=0))",
        "win_probability_unconditional": "P(M > 0) including tie mass in the denominator of 1",
        "win_probability_conditional": "P(M > 0 | M != 0) = P(M > 0) / (1 - tie_mass); the quantity scored against ties-excluded outcomes",
        "skellam": "home/away points lambda_h,a = (kf_total +/- model_only_margin) / 2 (Kalman total, market free), clipped at 0.5; same tie replacement as stern_normal; no fitted dispersion",
        "band_reference": f"empirical 11-band frequencies of regular-season margins in seasons 2017..S-1, additive smoothing {BAND_SMOOTHING}; legacy 7 bands by the same merge",
        "seven_from_eleven_merge": MERGE_7_FROM_11,
        "seven_from_eleven_source": "docs/CONTRACT.md lines 137-155",
        "band_metrics": "NLL = -ln p(realized band); RPS = sum over k<K of (F_pred,k - F_obs,k)^2 / (K - 1), bands ordered away_22p .. home_22p",
        "ece": "10 equal-width probability bins",
        "why_not_reuse_margin_py": (
            "src/ensemblitz/margin.py is not used: it estimates a key-number tilt w(|k|) on earlier "
            "games with the closing spread as the expected margin, which is a market-anchored route. "
            "E2 uses a market-free Stern normal (and an exploratory Skellam) with walk-forward sigma "
            "and tie_mass only."
        ),
        "evaluated_window": "The primary gate scores 2133 regular-season games from 2018-2025; 2017 is used only as the first training season for 2018 and is excluded from the scored population.",
    }


# ------------------------------------------------------------------ markdown
def f4(x: float) -> str:
    return f"{x:+.4f}" if x else "+0.0000"


def n4(x: float) -> str:
    return f"{x:.4f}"


def render_md(r: dict) -> str:
    p, g = r["provenance"], r["primary_gate"]
    L: list[str] = []
    a = L.append
    verdict = g["verdict"]
    a("# P3.0b: E2 margin-model audit (offline, walk-forward)\n")
    a("## 1. Executive verdict\n")
    ci = g["ci95"]
    a(
        f"**Primary gate (win-probability log loss): {verdict}.** Candidate `stern_normal` minus "
        f"`current_production` (`model_only`), same single PBP vintage, same {r['population']['win_games']} games: "
        f"{f4(g['mean_difference'])} (95% CI [{f4(ci[0])}, {f4(ci[1])}], 2-week block bootstrap, "
        f"{N_BOOT:,} reps, seed {SEED}). The gate passes only if the upper bound is strictly below 0.0000.\n"
    )
    b = r["bands_secondary_non_gating"]
    s11, s7 = b["stern_normal"]["11_band"], b["stern_normal"]["7_band"]
    a(
        "Secondary, non-gating (band probabilities cannot be paired against historical production):\n"
    )
    a(
        f"- 11 bands: NLL {n4(s11['nll'])} vs empirical reference {n4(s11['reference_nll'])} "
        f"(difference {f4(s11['nll_minus_reference']['mean_difference'])}, CI [{f4(s11['nll_minus_reference']['ci95'][0])}, {f4(s11['nll_minus_reference']['ci95'][1])}]); "
        f"RPS {n4(s11['rps'])} vs {n4(s11['reference_rps'])}."
    )
    a(
        f"- Legacy 7 bands: NLL {n4(s7['nll'])} vs {n4(s7['reference_nll'])} "
        f"(difference {f4(s7['nll_minus_reference']['mean_difference'])}, CI [{f4(s7['nll_minus_reference']['ci95'][0])}, {f4(s7['nll_minus_reference']['ci95'][1])}]); "
        f"RPS {n4(s7['rps'])} vs {n4(s7['reference_rps'])}."
    )
    a(
        f"- Coherence (sums and home-win identity within {r['coherence']['tolerance']:g}): {'exact' if r['coherence']['all_exact'] else 'FAILED'}.\n"
    )

    a("## 2. Walk-forward methodology, PBP vintage provenance and distribution specification\n")
    a("### 2.1 Provenance manifest\n")
    a(
        f"- Original `reports/baseline_components.parquet` SHA-256: `{p['original_baseline_components_sha256']}` (unchanged after the run: {p['baseline_components_untouched']})."
    )
    a(
        f"- Selected PBP vintage identifier: `{p['selected_pbp_vintage']}` (SHA-256 of the per-season hashes below; retrieval times are excluded from it)."
    )
    a(
        f"- Repository commit at run time: `{p['repository_commit_sha']}`; `origin/main`: `{p['origin_main_sha']}`; `src/` tree: `{p['src_tree_sha']}`."
    )
    a(f"- `uv.lock` SHA-256: `{p['uv_lock_sha256']}`.")
    a(f"- Model version `{p['model_version']}`; libraries {p['library_versions']}.")
    for k, v in p["other_inputs_sha256"].items():
        a(f"- Other input `{k}` SHA-256: `{v}`.")
    proc = p.get("processed_inputs") or {}
    if proc.get("team_games_sha256") and proc.get("qb_games_sha256"):
        a(
            f"- Processed `team_games.parquet` SHA-256: `{proc['team_games_sha256']}` "
            f"({proc.get('team_games_row_count', '?')} rows)."
        )
        a(
            f"- Processed `qb_games.parquet` SHA-256: `{proc['qb_games_sha256']}` "
            f"({proc.get('qb_games_row_count', '?')} rows)."
        )
    elif proc.get("note"):
        a(f"- Processed `team_games.parquet` / `qb_games.parquet`: {proc['note']}")
    a("\n| Season | Source | Schema hash | SHA-256 | Retrieved (UTC) | File size | Rows |")
    a("|---|---|---|---|---|---|---|")
    for m in p["pbp_seasons"]:
        a(
            f"| {m['season']} | nflverse `pbp` release via nflreadpy | `{m['schema_hash'][:16]}` | `{m['sha256']}` | {m['retrieved_at_utc']} | {m['file_size']:,} | {m['row_count']:,} |"
        )
    a(
        "\n`retrieved_at_utc` is the modification time of the local file written at download. Schema hashes are SHA-256 of the parquet column names and types. The full values are in `reports/e2_margin_model_summary.json`.\n"
    )
    mc, fc = p["model_configuration"], p["feature_generation_configuration"]
    a("Model configuration (full detail in the JSON):\n")
    a(
        f"- Production `model_only` stack over {mc['stack_components_model_only']}, minimum pool {mc['stack_pool_min_games']} games, probability clip {mc['stack_prob_eps']}, `walk_forward_model_only(first={mc['walk_forward_first_season']})` (no Ensemble, no ALL_COMPONENTS), warm-up season {mc['walk_forward_warmup_season']}."
    )
    a(
        f"- LightGBM parameters: `{mc['lightgbm_params']}`. Kalman hyper-parameters: stored per season in `models/kf_params.json`."
    )
    a(
        f"- Feature generation: `FeatureParams` {fc['feature_params']}; {len(fc['gbm_feature_columns_no_market'])} market-free GBM feature columns; PBP columns `download.PBP_COLS` (hash `{fc['pbp_schema_hash_pbp_cols']}`).\n"
    )
    a("### 2.2 Single vintage and its limits\n")
    a(
        "Both `current_production` and the candidate come from one `walk_forward_model_only()` call on features rebuilt from the vintage above (market-free LightGBM plus `fit_stack` over `MODEL_COMPONENTS` only; the full market stack is never instantiated). The cached `baseline_components.parquet` was produced earlier and its PBP vintage was not recorded; mixing its predictions with fresh EPA features would put an upstream data revision inside the paired difference. The cache is hashed before and after the run and is never an input to the primary gate or any paired statistic. One clearly labelled, non-gating diagnostic restacks `model_only` from the cache alone with `walk_forward_model_only()` (never `B.gate_metrics` or `B.walk_forward`) to show the size of the upstream vintage effect.\n"
    )
    a(f"**Reproducibility is not point-in-time fidelity.** {p['reproducibility_vs_pit']}\n")
    a("### 2.3 Distribution specification\n")
    for k in (
        "mu",
        "mu_mapping",
        "sigma",
        "tie_mass",
        "stern_normal",
        "win_probability_unconditional",
        "win_probability_conditional",
        "skellam",
        "band_reference",
        "band_metrics",
        "ece",
    ):
        a(f"- **{k}**: {r['design'][k]}.")
    a(
        "\nThe 7-from-11 merge follows `docs/CONTRACT.md:137-155`: `away_15` = `away_22p` + `away_15_21`; `away_1_7` = `away_4_7` + `away_1_3`; `home_1_7` = `home_1_3` + `home_4_7`; `home_15` = `home_15_21` + `home_22p`; `away_8_14`, `tie` and `home_8_14` are unchanged. The script asserts the merge against `outcome_bands.band_for_margin` with the stored seven-band ids for every realized margin.\n"
    )
    a(
        "Forbidden as `mu` or as any margin-model input: "
        + ", ".join(f"`{x}`" for x in FORBIDDEN_INPUTS)
        + ". Those columns, and `lgbm_mkt_*`, are dropped after feature generation and are never passed to the stack. The script reads only `model_only_margin`, `model_only_prob`, `kf_total` (Skellam only), `result` and identifiers.\n"
    )
    a(f"{r['design']['why_not_reuse_margin_py']}\n")
    a(f"{r['design']['evaluated_window']}\n")
    parity = r.get("first_season_parity") or {}
    if parity.get("model_only_prob_identical") and parity.get("model_only_margin_identical"):
        a(
            f"`walk_forward_model_only(first={FIRST_MU_SEASON})` and `first={C.FIRST_BACKTEST_SEASON}` were compared on 2018-2025: `model_only_prob` and `model_only_margin` are bit-identical ({parity.get('note', 'zero cross-fold state leak')}).\n"
        )
    else:
        a(
            "Out-of-sample mu exists from 2017 because `walk_forward_model_only(first=2017)` is used so season 2018 has a training season. Production values for 2018 and later do not depend on `first`.\n"
        )
    a("### 2.4 Training seasons for every evaluated season S\n")
    a(
        "| S | mu mapping and sigma seasons | tie mass and band reference seasons | a | b | sigma | tie mass (ties / games) |"
    )
    a("|---|---|---|---|---|---|---|")
    for q in r["per_season_parameters"]:
        ms = q["mu_mapping_training_seasons"]
        ts = q["tie_mass_training_seasons"]
        a(
            f"| {q['season']} | {ms[0]}-{ms[-1]} ({q['mu_mapping_n_games']} games) | {ts[0]}-{ts[-1]} ({q['tie_mass_n_games']} games) | {q['mu_intercept']:.3f} | {q['mu_slope']:.3f} | {q['sigma']:.3f} | {q['tie_mass']:.4f} ({q['tie_mass_n_ties']}/{q['tie_mass_n_games']}) |"
        )
    a(
        "\nEvery fit for season S uses seasons strictly below S; no global residual calibration is used.\n"
    )

    a("## 3. Primary gate results: win probability\n")
    a(
        f"Population: {r['population']['win_games']} regular-season games 2018-2025, ties excluded, 2017 strictly excluded (SHA-256 of game ids `{r['population']['win_game_ids_sha256']}`, equal to the production scoring frame: {r['population']['win_game_ids_sha256'] == r['population']['matches_production_scoring_frame_sha256']}).\n"
    )
    a("| Source | Log loss | Brier | ECE | Accuracy |")
    a("|---|---|---|---|---|")
    for k, label in (
        ("current_production", "current_production (model_only)"),
        ("stern_normal", "candidate stern_normal"),
        ("skellam", "skellam (exploratory)"),
    ):
        o = r["win_overall"][k]
        a(
            f"| {label} | {n4(o['log_loss'])} | {n4(o['brier'])} | {n4(o['ece_10_equal_width'])} | {o['accuracy']:.4f} |"
        )
    a(
        f"\nPaired log loss difference (candidate - current_production): **{f4(g['mean_difference'])}**, 95% CI [{f4(ci[0])}, {f4(ci[1])}]; share of replicates below zero {g['share_of_reps_below_zero']:.3f}. Verdict: **{verdict}**."
    )
    bd = r["win_brier_difference_vs_production"]
    a(
        f"Brier difference: {f4(bd['mean_difference'])}, 95% CI [{f4(bd['ci95'][0])}, {f4(bd['ci95'][1])}] (descriptive)."
    )
    e = g["exploratory_sensitivity_seasons_2019_2025"]
    a(
        f"Exploratory sensitivity, seasons 2019-2025 only ({e['n_games']} games, non-gating): {f4(e['mean_difference'])}, CI [{f4(e['ci95'][0])}, {f4(e['ci95'][1])}]."
    )
    for k, label in (
        ("skellam_minus_production_exploratory", "Skellam minus production"),
        ("stern_minus_skellam_exploratory", "Stern minus Skellam"),
    ):
        x = g[k]
        a(
            f"Exploratory, non-gating, {label}: {f4(x['mean_difference'])}, CI [{f4(x['ci95'][0])}, {f4(x['ci95'][1])}]."
        )
    a("\nBy season (log loss / Brier / ECE):\n")
    a("| Season | n | production | stern_normal | skellam |")
    a("|---|---|---|---|---|")
    for s, row in r["win_by_season"].items():
        cells = " | ".join(
            f"{n4(row[k]['log_loss'])} / {n4(row[k]['brier'])} / {n4(row[k]['ece_10_equal_width'])}"
            for k in ("current_production", "stern_normal", "skellam")
        )
        a(f"| {s} | {row['stern_normal']['n']} | {cells} |")

    a("\n## 4. Secondary non-gating results: 11-band and legacy 7-band NLL and RPS\n")
    a(
        f"Population: {b['population']['n_games']} played regular-season games 2018-2025 ({b['population']['n_ties']} ties included). Historical production stores no per-game band probabilities, so these are not paired against it. The reference is the walk-forward empirical band frequency fit on seasons < S. Difference = distribution minus reference (negative favours the distribution); CI from the same 2-week block bootstrap.\n"
    )
    a(
        "| Distribution | Bands | NLL | Reference NLL | NLL diff [95% CI] | RPS | Reference RPS | RPS diff [95% CI] |"
    )
    a("|---|---|---|---|---|---|---|---|")
    for name in ("stern_normal", "skellam"):
        for key, label in (("11_band", "11"), ("7_band", "7 legacy")):
            x = b[name][key]
            nd, rd = x["nll_minus_reference"], x["rps_minus_reference"]
            a(
                f"| {name} | {label} | {n4(x['nll'])} | {n4(x['reference_nll'])} | {f4(nd['mean_difference'])} [{f4(nd['ci95'][0])}, {f4(nd['ci95'][1])}] | {n4(x['rps'])} | {n4(x['reference_rps'])} | {f4(rd['mean_difference'])} [{f4(rd['ci95'][0])}, {f4(rd['ci95'][1])}] |"
            )
    a("\nStern normal, by season (11 bands NLL / RPS, reference in brackets):\n")
    a("| Season | 11-band NLL | 11-band RPS | 7-band NLL | 7-band RPS |")
    a("|---|---|---|---|---|")
    for s in EVAL_SEASONS:
        x11 = b["stern_normal"]["11_band"]["per_season"][str(s)]
        x7 = b["stern_normal"]["7_band"]["per_season"][str(s)]
        a(
            f"| {s} | {n4(x11['nll'])} ({n4(x11['reference_nll'])}) | {n4(x11['rps'])} ({n4(x11['reference_rps'])}) | {n4(x7['nll'])} ({n4(x7['reference_nll'])}) | {n4(x7['rps'])} ({n4(x7['reference_rps'])}) |"
        )

    a("\n## 5. Key-number and coherence diagnostics\n")
    a("### 5.1 Coherence\n")
    a("| Check | Max absolute error |")
    a("|---|---|")
    for name, c in r["coherence"]["checks"].items():
        a(f"| {name}: sum of 11 bands - 1 | {c['max_abs_sum11_minus_1']:.2e} |")
        a(f"| {name}: sum of 7 bands - 1 | {c['max_abs_sum7_minus_1']:.2e} |")
        a(
            f"| {name}: home-win bands - P(home win) | {c['max_abs_home_bands_minus_p_home_unconditional']:.2e} |"
        )
        a(
            f"| {name}: conditional - unconditional / (1 - tie mass) | {c['max_abs_conditional_minus_home_over_one_minus_tie']:.2e} |"
        )
    a("\n### 5.2 Eleven-band calibration (mean predicted vs realized frequency)\n")
    a(
        "| Band | Realized | Stern normal | Stern / realized | Skellam | Skellam / realized | Empirical reference |"
    )
    a("|---|---|---|---|---|---|---|")
    sk = {x["band"]: x for x in r["band_calibration_11"]["skellam"]}
    for x in r["band_calibration_11"]["stern_normal"]:
        z = sk[x["band"]]
        a(
            f"| `{x['band']}` | {x['realized_freq']:.4f} | {x['predicted_mean']:.4f} | {x['predicted_over_realized']:.2f} | {z['predicted_mean']:.4f} | {z['predicted_over_realized']:.2f} | {x['reference_mean']:.4f} |"
        )
    a("\n### 5.3 Key numbers 3 and 7 (|margin|)\n")
    a("| Quantity | Realized | Stern normal | Skellam |")
    a("|---|---|---|---|")
    kn = r["key_numbers"]
    for key in ("abs_margin_3", "abs_margin_7", "abs_margin_3_or_7"):
        a(
            f"| P({key.replace('abs_margin_', '|margin| = ').replace('_or_', ' or ')}) | {kn['stern'][key]['realized_freq']:.4f} | {kn['stern'][key]['predicted_mean']:.4f} | {kn['skellam'][key]['predicted_mean']:.4f} |"
        )
    a(
        f"\nSkellam raw P(margin = 0) before the tie replacement averages {kn['skellam']['mean_raw_tie_mass_before_replacement']:.4f}; the Stern continuity-corrected value averages {kn['stern']['mean_raw_tie_mass_before_replacement']:.4f}; the realized rate in the pooled seasons is below 0.01.\n"
    )
    a(interpretation(r))

    a("\n## 6. Reproducible command and recommendation\n")
    a(
        "Fill `data/` with nflverse files for 2015-2025 only (schedules, PBP, injuries, pre-2015 history; "
        "no Odds API), then run the audit. `ensemblitz update` would also fetch 2026 and change the schedules file, so use:\n\n"
        "```bash\n"
        "uv run --frozen python - <<'PY'\n"
        "from ensemblitz.data import download, load\n"
        "seasons = list(range(2015, 2026))\n"
        "download.update_schedules(seasons)\n"
        "download.update_pbp(seasons)\n"
        "download.update_injuries(seasons)\n"
        "download.update_history()\n"
        "load.build_processed()\n"
        "PY\n"
        "uv run --frozen python scripts/audit_e2_margin_model.py --expect-vintage "
        + p["selected_pbp_vintage"]
        + "\n```\n"
    )
    a(
        "`--expect-vintage` stops the run if the local PBP files differ from the selected vintage. nflverse revises files in place, so a fresh `update` may produce a different vintage; in that case the result is a different experiment.\n"
    )
    a(recommendation(r))
    return "\n".join(L) + "\n"


def interpretation(r: dict) -> str:
    kn = r["key_numbers"]
    cal = {x["band"]: x for x in r["band_calibration_11"]["stern_normal"]}
    cal_s = {x["band"]: x for x in r["band_calibration_11"]["skellam"]}
    s, k, dp = (
        kn["stern"]["abs_margin_3_or_7"],
        kn["skellam"]["abs_margin_3_or_7"],
        kn["dispersion"],
    )
    return (
        "Reading (descriptive, same games as section 4):\n\n"
        f"- Both distributions are smooth in the margin, so both under-predict the 3 and 7 spikes: for |margin| equal to 3 or 7 the Stern normal predicts {s['predicted_mean']:.4f} and the Skellam {k['predicted_mean']:.4f} against {s['realized_freq']:.4f} realized. "
        "The NFL 3 and 7 scoring structure therefore does distort both; it is the reason the 1-3 band is under-predicted "
        f"(Stern predicted / realized {cal['home_1_3']['predicted_over_realized']:.2f} home, {cal['away_1_3']['predicted_over_realized']:.2f} away) while 8-14 is over-predicted "
        f"({cal['home_8_14']['predicted_over_realized']:.2f} home, {cal['away_8_14']['predicted_over_realized']:.2f} away).\n"
        f"- The Skellam looks closer on the spikes only because it is under-dispersed: its mean standard deviation is {dp['skellam_sd_mean']:.2f} points (square root of an expected total near {dp['mean_kf_total']:.1f}) against a realized margin standard deviation of {dp['realized_margin_sd']:.2f}. "
        f"Its tails collapse (`away_22p` predicted / realized {cal_s['away_22p']['predicted_over_realized']:.2f}, `home_22p` {cal_s['home_22p']['predicted_over_realized']:.2f}), which is why its win-probability and band NLL are far worse. "
        f"The fitted Stern sigma averages {dp['stern_sigma_mean']:.2f}, which fixes the dispersion but not the key numbers.\n"
        "- A fitted dispersion for the Skellam, or an explicit key-number mixture, were not tried: both would be variants chosen after seeing these results and would be exploratory.\n"
    )


def recommendation(r: dict) -> str:
    g = r["primary_gate"]
    b = r["bands_secondary_non_gating"]["stern_normal"]
    if g["verdict"] == "PASS":
        head = "The primary gate passes. A separate `src/` PR is warranted to wire the margin distribution, including a model-version bump, a leakage test and regenerated baseline artefacts on one declared vintage."
    else:
        head = (
            "The primary gate fails: the upper bound of the 95% CI is not below zero, so E2 does not replace the current production win probability. "
            "No `src/` PR is warranted on win probability grounds."
        )
    d11 = b["11_band"]["nll_minus_reference"]
    tail = (
        f" The band results are secondary: versus the empirical reference the 11-band NLL difference is {f4(d11['mean_difference'])} (CI [{f4(d11['ci95'][0])}, {f4(d11['ci95'][1])}]). "
        "They can justify a separate, band-only discussion but cannot override the gate. Any future vintage change requires a new experiment identifier, a complete recomputation of both arms and a documented comparison; results must not be spliced across vintages.\n"
    )
    return head + tail


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--expect-vintage", default=None)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    res = run(args.expect_vintage)
    if args.no_write:
        print(json.dumps(B.finite(res["primary_gate"]), indent=1))
        return
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(
        json.dumps(B.finite(res), indent=1, ensure_ascii=False, allow_nan=False) + "\n"
    )
    MD_OUT.parent.mkdir(parents=True, exist_ok=True)
    MD_OUT.write_text(render_md(B.finite(res)))
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    print(
        "primary gate:",
        res["primary_gate"]["verdict"],
        res["primary_gate"]["mean_difference"],
        res["primary_gate"]["ci95"],
    )


if __name__ == "__main__":
    main()
