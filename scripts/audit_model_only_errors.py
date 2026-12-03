"""Offline error decomposition of MODEL_ONLY versus the closing market (2018-2025 scoring frame).

Read-only diagnostic. It answers where ``model_only`` loses log loss to the market and how much of
that excess concentrates in QB-change and low-sample-QB games, to prioritise the next ``src/``
experiment. It writes only ``reports/model_only_error_decomposition.json`` and the generated blocks
of ``docs/audit/model-only-error-decomposition.md``.

Single vintage and no contamination:

* ``model_only`` is restacked from the committed ``reports/baseline_components.parquet`` (market
  columns dropped before the stack is built) with the ``walk_forward_model_only`` pattern of
  PR #38. It never instantiates ``Ensemble`` and never receives ``spread_line`` or ``market_*``.
  Bit-exact parity with 0.6343967426111006 is asserted.
* ``market_prob`` is read from the same parquet by ``game_id`` and is only the benchmark column.
* Slice labels come from nflverse schedules (starting QB ids, rest, divisional flag) and from a QB
  dropback table aggregated from nflverse play-by-play. These are label metadata, joined strictly by
  ``game_id``; they never enter a model. Their hashes are recorded, and the cache-only parity number
  stays separate from them. Every label uses only games in strictly earlier (season, week) batches
  and a runtime self-check proves it.

No network access happens here (run ``ensemblitz update --last 2025`` once beforehand) and the Odds
API is never called.

Usage:
  python scripts/audit_model_only_errors.py [--no-write] [--allow-dirty]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz.data import load  # noqa: E402
from ensemblitz.explain import DISCREPANCY_10PP_HISTORY  # noqa: E402
from ensemblitz.features.build import FeatureParams  # noqa: E402
from ensemblitz.models.ensemble import MIN_POOL, MODEL_COMPONENTS, fit_stack  # noqa: E402

EXPERIMENT_ID = "P3.1-pre"
JSON_OUT = ROOT / "reports" / "model_only_error_decomposition.json"
MD_OUT = ROOT / "docs" / "audit" / "model-only-error-decomposition.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
ORIGINAL_CACHE_SHA256 = "b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6"
EXPECTED_MODEL_ONLY_LL = 0.6343967426111006
EXPECTED_N = 2133
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
LOW_SAMPLE_DROPBACKS = 100
SHORT_WEEK_DAYS = 5
FIRST_MU_SEASON = C.FIRST_BACKTEST_SEASON - 1
MARKET_COLS = ("spread_line", "total_line", "market_prob", "market_margin")
MARKET_SIDE_COLS = [*MARKET_COLS, "lgbm_mkt_prob", "lgbm_mkt_margin"]
TIMING = (("weeks_1_4", 1, 4), ("weeks_5_12", 5, 12), ("weeks_13_18", 13, 18))
FAV_BUCKETS = (
    ("coin_flip_50_60", 0.50, 0.60),
    ("moderate_60_75", 0.60, 0.75),
    ("heavy_75_plus", 0.75, 1.0001),
)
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
    """Uncommitted changes under the code and data this audit depends on."""
    paths = ["src", "scripts", "reports/baseline_components.parquet", "uv.lock", "models"]
    out = git("status", "--porcelain", "--", *paths)
    return [line for line in out.splitlines() if line.strip()]


def provenance(tables: dict[str, Path], allow_dirty: bool) -> dict:
    dirty = dirty_inputs()
    if dirty and not allow_dirty:
        raise SystemExit(
            f"uncommitted changes in inputs, commit first or use --allow-dirty: {dirty}"
        )
    import nflreadpy

    pbp = {}
    for s in range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        p = C.RAW_DIR / f"pbp_{s}.parquet"
        pbp[str(s)] = sha256_file(p)
    vintage = hashlib.sha256("\n".join(f"{k}:{v}" for k, v in pbp.items()).encode()).hexdigest()
    return {
        "experiment_id": EXPERIMENT_ID,
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "origin_main_sha": git("rev-parse", "origin/main"),
        "inputs_clean_at_run": not dirty,
        "src_tree_sha": git("rev-parse", "HEAD:src"),
        "model_only_vintage": {
            "source": "reports/baseline_components.parquet restacked with walk_forward_model_only",
            "baseline_components_sha256": sha256_file(CACHE),
            "baseline_components_untouched": sha256_file(CACHE) == ORIGINAL_CACHE_SHA256,
        },
        "label_metadata_vintage": {
            "role": "slice labels only (QB ids, rest, division flag, QB dropbacks); never a model input",
            "source": "nflverse schedules and play-by-play via nflreadpy, local cache under data/",
            "nflreadpy_version": nflreadpy.__version__,
            "tables_sha256": {k: sha256_file(p) for k, p in tables.items()},
            "pbp_season_sha256": pbp,
            "pbp_vintage_id": f"nflverse-pbp-{C.FIRST_SEASON}-{C.LAST_BACKTEST_SEASON}-{vintage[:16]}",
            "note": (
                "The nflverse PBP behind the committed parquet is unpinned (reports/"
                "pbp_closed_hashes.json). This PBP is a later retrospective download used only "
                "for dropback counts, so it is kept apart from the parquet parity number."
            ),
        },
        "uv_lock_sha256": sha256_file(ROOT / "uv.lock"),
        "model_version": C.MODEL_VERSION,
        "bootstrap": {
            "n_reps": N_BOOT,
            "seed": SEED,
            "block_weeks": BLOCK_WEEKS,
            "scheme": "stratified within season, contiguous 2-week blocks, paired differences",
        },
        "definitions": {
            "delta_log_loss": "mean(ll_model_only - ll_market); positive means MODEL_ONLY loses",
            "share_of_total_excess_ll": "sum_slice(ll_model - ll_market) / sum_frame(ll_model - ll_market)",
            "concentration_ratio": "share_of_total_excess_ll / share_of_games",
            "low_sample_dropbacks_lt": LOW_SAMPLE_DROPBACKS,
            "short_week_rest_days_lte": SHORT_WEEK_DAYS,
            "incoming_less_experienced": (
                "QB change where the new starter has fewer prior dropbacks (2015 onward, earlier "
                "games only) than the previous starter it replaces"
            ),
        },
    }


# ------------------------------------------------------------------ MODEL_ONLY (no market inputs)
def assert_no_market(df: pd.DataFrame, where: str) -> None:
    present = [c for c in MARKET_SIDE_COLS if c in df.columns]
    if present:
        raise SystemExit(f"market columns present in {where}: {present}")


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


def scoring_frame() -> pd.DataFrame:
    """The 2,133-game frame of the baseline: model_only restacked, market joined as benchmark."""
    full = B.load_cache()
    market = full[["game_id", "market_prob"]]
    inputs = full.drop(columns=[c for c in MARKET_SIDE_COLS if c in full.columns])
    wf = walk_forward_model_only(inputs)
    d = wf[wf["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]
    d = d.dropna(subset=["model_only_prob", "result"])
    p = d["model_only_prob"].to_numpy(float)
    d = d[np.isfinite(p) & (p >= 0) & (p <= 1) & (d["result"].to_numpy(float) != 0)]
    d = d.merge(market, on="game_id", how="left", validate="one_to_one").reset_index(drop=True)
    if d["market_prob"].isna().any():
        raise SystemExit("frame rows without a market probability")
    y = B.outcomes(d)
    ll = float(np.mean(B._ll(d["model_only_prob"].to_numpy(float), y)))
    if len(d) != EXPECTED_N or ll != EXPECTED_MODEL_ONLY_LL:
        raise SystemExit(
            f"parity failed: n={len(d)} ll={ll!r} (expected {EXPECTED_MODEL_ONLY_LL!r})"
        )
    return d[["game_id", "season", "week", "result", "model_only_prob", "market_prob"]]


# ------------------------------------------------------------------ pre-game labels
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


def pregame_labels(sched: pd.DataFrame, qbg: pd.DataFrame) -> pd.DataFrame:
    """Labels per game using only strictly earlier (season, week) batches.

    The current game's own starter is the QB named on the schedule (known before kickoff); every
    comparison point (previous starter, prior dropbacks, prior-season primary starter) comes from earlier games.
    """
    s = sched.sort_values(["season", "week", "kickoff_utc", "game_id"]).reset_index(drop=True)
    db_by_game = {k: g for k, g in qbg.groupby("game_id")}
    cum_db: dict[str, float] = {}
    team_games: dict[str, list[tuple[int, str]]] = {}  # team -> [(season, starter)] chronological
    last_qb_any: dict[str, str] = {}  # feature-builder convention (across seasons)
    rows: list[dict] = []
    for (season, _week), batch in s.groupby(["season", "week"], sort=True):
        for g in batch.itertuples(index=False):
            row: dict = {
                "game_id": g.game_id,
                "div_game": int(g.div_game) if pd.notna(g.div_game) else 0,
            }
            row["home_rest"] = float(g.home_rest) if pd.notna(g.home_rest) else np.nan
            row["away_rest"] = float(g.away_rest) if pd.notna(g.away_rest) else np.nan
            row["game_type"] = g.game_type
            for side, team, qb in (
                ("h", g.home_team, g.home_qb_id),
                ("a", g.away_team, g.away_qb_id),
            ):
                hist = team_games.get(team, [])
                qb = qb if isinstance(qb, str) else None
                this_season = [q for ss, q in hist if ss == season]
                if this_season:
                    prev = this_season[-1]
                else:
                    prior = [q for ss, q in hist if ss == season - 1]
                    prev = _primary(prior)
                row[f"{side}_qb"] = qb
                row[f"{side}_prev_qb"] = prev
                row[f"{side}_qb_change"] = None if qb is None or prev is None else int(qb != prev)
                row[f"{side}_prior_dropbacks"] = None if qb is None else float(cum_db.get(qb, 0.0))
                row[f"{side}_incoming_less_exp"] = (
                    None
                    if qb is None or prev is None or qb == prev
                    else int(cum_db.get(qb, 0.0) < cum_db.get(prev, 0.0))
                )
                row[f"{side}_feature_qb_change"] = (
                    None if qb is None or team not in last_qb_any else int(qb != last_qb_any[team])
                )
            rows.append(row)
        for g in batch.itertuples(index=False):
            for team, qb in ((g.home_team, g.home_qb_id), (g.away_team, g.away_qb_id)):
                if isinstance(qb, str):
                    team_games.setdefault(team, []).append((season, qb))
                    last_qb_any[team] = qb
            d = db_by_game.get(g.game_id)
            if d is not None:
                for r in d.itertuples(index=False):
                    cum_db[r.qb_id] = cum_db.get(r.qb_id, 0.0) + float(r.n_db)
    return pd.DataFrame(rows)


def label_self_check(sched: pd.DataFrame, qbg: pd.DataFrame, base: pd.DataFrame) -> dict:
    """Alter schedules and dropbacks from a cut (season, week) on: earlier labels must not move."""
    rng = np.random.default_rng(0)
    checked = 0
    for cut in ((2019, 5), (2021, 1), (2023, 10)):
        later = (sched["season"] > cut[0]) | (
            (sched["season"] == cut[0]) & (sched["week"] >= cut[1])
        )
        alt = sched.copy()
        for c in ("home_qb_id", "away_qb_id"):
            alt.loc[later, c] = rng.permutation(alt.loc[later, c].to_numpy())
        for c in ("home_rest", "away_rest", "div_game"):
            alt.loc[later, c] = 99
        qlater = (qbg["season"] > cut[0]) | ((qbg["season"] == cut[0]) & (qbg["week"] >= cut[1]))
        aq = qbg.copy()
        aq.loc[qlater, "n_db"] = aq.loc[qlater, "n_db"] * 7 + 1000
        got = pregame_labels(alt, aq)
        ids = sched.loc[~later, "game_id"]
        a = base[base["game_id"].isin(ids)].sort_values("game_id").reset_index(drop=True)
        b = got[got["game_id"].isin(ids)].sort_values("game_id").reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b, check_dtype=False)
        checked += len(a)
    return {
        "cuts": [[2019, 5], [2021, 1], [2023, 10]],
        "rows_compared": int(checked),
        "passed": True,
    }


# ------------------------------------------------------------------ statistics
def fav_side(p: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.maximum(p, 1 - p), np.where(p >= 0.5, y, 1 - y)


class Frame:
    def __init__(self, d: pd.DataFrame) -> None:
        self.d = d
        self.y = B.outcomes(d)
        self.pm = d["model_only_prob"].to_numpy(float)
        self.pk = d["market_prob"].to_numpy(float)
        self.ll_m = B._ll(self.pm, self.y)
        self.ll_k = B._ll(self.pk, self.y)
        self.diff = self.ll_m - self.ll_k
        self.total_excess = float(self.diff.sum())
        self.n = len(d)

    def stats(self, mask: np.ndarray) -> dict:
        mask = np.asarray(mask, bool)
        n = int(mask.sum())
        if n == 0:
            return {"n": 0}
        d = self.d[mask]
        plan = B._stratified_block_bootstrap_plan(
            d["season"].to_numpy(),
            d["week"].to_numpy(),
            block_weeks=BLOCK_WEEKS,
            n=N_BOOT,
            seed=SEED,
        )
        lo, hi = B._percentile_ci(B._block_bootstrap_mean(self.diff[mask], plan))
        degenerate = bool(lo == hi)
        y = self.y[mask]
        excess = float(self.diff[mask].sum())
        return {
            "n": n,
            "share_of_games": n / self.n,
            "model_only_log_loss": float(self.ll_m[mask].mean()),
            "market_log_loss": float(self.ll_k[mask].mean()),
            "delta_log_loss": float(self.diff[mask].mean()),
            "ci_95_low": None if degenerate else lo,
            "ci_95_high": None if degenerate else hi,
            "ci_note": (
                "undefined: the slice has one 2-week block per season, so the block bootstrap has no variance"
                if degenerate
                else None
            ),
            "model_only_acc": float(np.mean((self.pm[mask] > 0.5) == (y == 1))),
            "market_acc": float(np.mean((self.pk[mask] > 0.5) == (y == 1))),
            "excess_ll_sum": excess,
            "share_of_total_excess_ll": excess / self.total_excess,
            "concentration_ratio": (excess / self.total_excess) / (n / self.n),
        }

    def calibration(self, mask: np.ndarray, source: str) -> dict:
        """Favourite-side calibration of ``source`` inside the slice, plus the other source on that side."""
        mask = np.asarray(mask, bool)
        p = (self.pm if source == "model_only" else self.pk)[mask]
        o = (self.pk if source == "model_only" else self.pm)[mask]
        y = self.y[mask]
        pf, yf = fav_side(p, y)
        other = np.where(p >= 0.5, o, 1 - o)
        d = self.d[mask]
        gap = B._block_bootstrap_pair(
            pf, yf, d["season"].to_numpy(), d["week"].to_numpy(), BLOCK_WEEKS, N_BOOT, SEED
        )
        return {
            "bin_defined_by": source,
            "n": int(mask.sum()),
            "predicted_mean_fav_side": float(pf.mean()),
            "other_source_mean_same_side": float(other.mean()),
            "observed_fav_win_rate": float(yf.mean()),
            "overconfidence_pp": float((pf.mean() - yf.mean()) * 100),
            "overconfidence_pp_ci95": gap["overconfidence_pp_ci95"],
        }


def shown_pct(x: float) -> int:
    return int(f"{x * 100:.0f}")


def slice_family(fr: Frame, specs: dict[str, np.ndarray]) -> dict:
    return {name: fr.stats(m) for name, m in specs.items()}


def build_slices(fr: Frame, lab: pd.DataFrame) -> dict:
    d = fr.d.merge(lab, on="game_id", how="left", validate="one_to_one")
    if len(d) != fr.n or d["div_game"].isna().any():
        raise SystemExit("schedule join lost games")
    wk = d["week"].to_numpy()
    out: dict = {}

    all_mask = np.ones(fr.n, bool)
    overall = {"all_2018_2025": fr.stats(all_mask)}
    reg = (d["game_type"] == "REG").to_numpy()
    overall["regular_season_only"] = fr.stats(reg)
    overall["postseason_rows_in_frame"] = fr.stats(~reg)
    out["1_overall"] = {
        "overall": overall,
        "by_season": slice_family(
            fr,
            {
                str(s): (d["season"] == s).to_numpy()
                for s in range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1)
            },
        ),
    }

    out["2_season_timing"] = slice_family(fr, {k: (wk >= lo) & (wk <= hi) for k, lo, hi in TIMING})

    pm_fav, pk_fav = np.maximum(fr.pm, 1 - fr.pm), np.maximum(fr.pk, 1 - fr.pk)
    fav = {"by_model_only_probability": {}, "by_market_probability": {}}
    for family, source, pf in (
        ("by_model_only_probability", "model_only", pm_fav),
        ("by_market_probability", "market", pk_fav),
    ):
        for name, lo, hi in FAV_BUCKETS:
            m = (pf >= lo) & (pf < hi)
            fav[family][name] = {
                **fr.stats(m),
                "calibration": fr.calibration(m, source),
                "model_and_market_pick_different_team": int(
                    np.sum(m & ((fr.pm >= 0.5) != (fr.pk >= 0.5)))
                ),
            }
    out["3_favorite_magnitude"] = fav

    home_fav_m, home_fav_k = fr.pm >= 0.5, fr.pk >= 0.5
    hr, ar = d["home_rest"].to_numpy(float), d["away_rest"].to_numpy(float)
    rd = hr - ar
    short = np.minimum(hr, ar) <= SHORT_WEEK_DAYS
    out["4_game_context"] = slice_family(
        fr,
        {
            "divisional": (d["div_game"] == 1).to_numpy(),
            "non_divisional": (d["div_game"] == 0).to_numpy(),
            "home_favorite_by_model_only": home_fav_m,
            "road_favorite_by_model_only": ~home_fav_m,
            "home_favorite_by_market": home_fav_k,
            "road_favorite_by_market": ~home_fav_k,
            "short_week_either_team": short,
            "no_short_week": ~short,
            "home_rest_advantage_2d_plus": rd >= 2,
            "even_rest_within_1d": np.abs(rd) <= 1,
            "away_rest_advantage_2d_plus": rd <= -2,
        },
    )

    pick_home = fr.pm >= 0.5
    mo_side = np.where(pick_home, fr.pm, 1 - fr.pm)
    mk_side = np.where(pick_home, fr.pk, 1 - fr.pk)
    printed = np.array([shown_pct(a) - shown_pct(b) for a, b in zip(mo_side, mk_side, strict=True)])
    big = printed.__abs__() >= 10
    raw_big = np.abs(fr.pm - fr.pk) >= 0.10
    disagree = (fr.pm >= 0.5) != (fr.pk >= 0.5)
    hist = DISCREPANCY_10PP_HISTORY
    big_stats = fr.stats(big)
    out["5_discrepancy"] = {
        "gap_ge_10pp_printed_integers": big_stats,
        "gap_lt_10pp_printed_integers": fr.stats(~big),
        "gap_ge_10pp_unrounded_sensitivity": fr.stats(raw_big),
        "model_only_and_market_pick_different_team": fr.stats(disagree),
        "model_only_and_market_pick_same_team": fr.stats(~disagree),
        "cross_check_vs_DISCREPANCY_10PP_HISTORY": {
            "rule": "gap_pts convention of site/build.py: difference of the two printed integer percentages on the model_only pick side",
            "n_games": {
                "here": big_stats["n"],
                "history": hist["n_games"],
                "match": big_stats["n"] == hist["n_games"],
            },
            "share_pct": {
                "here": round(100 * big_stats["n"] / fr.n, 1),
                "history": hist["share_pct"],
            },
            "model_only_acc": {
                "here": round(big_stats["model_only_acc"], 3),
                "history": hist["model_only_acc"],
            },
            "market_acc": {
                "here": round(big_stats["market_acc"], 3),
                "history": hist["market_acc"],
            },
            "model_only_ll": {
                "here": round(big_stats["model_only_log_loss"], 4),
                "history": hist["model_only_ll"],
            },
            "market_ll": {
                "here": round(big_stats["market_log_loss"], 4),
                "history": hist["market_ll"],
            },
            "ll_diff_ci95_here": [
                round(big_stats["ci_95_low"], 4),
                round(big_stats["ci_95_high"], 4),
            ],
            "ll_diff_ci95_history": list(hist["ll_diff_ci95"]),
            "opposite_winner_n": {
                "here": int(disagree[big].sum()),
                "history": hist["opposite_winner_n"],
            },
            "note": "history CI comes from a different bootstrap seeding path, so only the point values are expected to match",
        },
    }

    hc, ac = d["h_qb_change"].to_numpy(float), d["a_qb_change"].to_numpy(float)
    known = ~(np.isnan(hc) | np.isnan(ac))
    chg = known & ((hc == 1) | (ac == 1))
    stable = known & (hc == 0) & (ac == 0)
    hdb, adb = d["h_prior_dropbacks"].to_numpy(float), d["a_prior_dropbacks"].to_numpy(float)
    known_db = ~(np.isnan(hdb) | np.isnan(adb))
    low = known_db & (np.minimum(hdb, adb) < LOW_SAMPLE_DROPBACKS)
    est = known_db & ~low
    mind = np.minimum(hdb, adb)
    hl, al = d["h_incoming_less_exp"].to_numpy(float), d["a_incoming_less_exp"].to_numpy(float)
    less_exp = chg & ((hl == 1) | (al == 1))
    more_exp = chg & ~less_exp
    wk1 = wk == 1
    fav_side_chg = np.where(pick_home, hc, ac)
    qb = {
        "label_coverage": {
            "starter_change_known": int(known.sum()),
            "dropbacks_known": int(known_db.sum()),
            "n": fr.n,
        },
        "qb_starter_change_either_team": fr.stats(chg),
        "qb_starter_change_home_only": fr.stats(known & (hc == 1) & (ac == 0)),
        "qb_starter_change_away_only": fr.stats(known & (hc == 0) & (ac == 1)),
        "qb_starter_change_both_teams": fr.stats(known & (hc == 1) & (ac == 1)),
        "qb_starter_change_on_model_only_favorite": fr.stats(known & (fav_side_chg == 1)),
        "stable_qb_matchup": fr.stats(stable),
        "qb_change_week_1_new_starter_vs_prior_season_primary": fr.stats(chg & wk1),
        "qb_change_weeks_2_plus": fr.stats(chg & ~wk1),
        "low_sample_qb_lt_100_prior_dropbacks": fr.stats(low),
        "established_qbs_both_ge_100_prior_dropbacks": fr.stats(est),
        "min_prior_dropbacks_100_to_499": fr.stats(known_db & (mind >= 100) & (mind < 500)),
        "min_prior_dropbacks_500_plus": fr.stats(known_db & (mind >= 500)),
        "qb_change_incoming_less_experienced": fr.stats(less_exp),
        "qb_change_incoming_not_less_experienced": fr.stats(more_exp),
        "qb_change_or_low_sample": fr.stats(chg | low),
        "qb_change_and_low_sample": fr.stats(chg & low),
        "neither_qb_change_nor_low_sample": fr.stats(known & known_db & ~chg & ~low),
        "overlap_with_gap_ge_10pp": {
            "gap_ge_10pp_and_qb_change": fr.stats(big & chg),
            "gap_ge_10pp_and_stable_qb": fr.stats(big & stable),
            "gap_lt_10pp_and_qb_change": fr.stats(~big & chg),
            "gap_lt_10pp_and_stable_qb": fr.stats(~big & stable),
            "gap_ge_10pp_and_low_sample": fr.stats(big & low),
            "gap_ge_10pp_games": int(big.sum()),
            "share_of_gap_ge_10pp_games_with_qb_change": float((big & chg).sum() / big.sum()),
            "share_of_qb_change_games_with_gap_ge_10pp": float((big & chg).sum() / chg.sum()),
            "share_of_all_games_with_gap_ge_10pp": float(big.mean()),
        },
        "excess_ll_concentration": {
            "total_excess_ll": fr.total_excess,
            "excess_in_qb_change": float(fr.diff[chg].sum()),
            "excess_in_low_sample": float(fr.diff[low].sum()),
            "excess_in_qb_change_or_low_sample": float(fr.diff[chg | low].sum()),
            "excess_in_gap_ge_10pp": float(fr.diff[big].sum()),
            "excess_in_gap_ge_10pp_and_qb_change": float(fr.diff[big & chg].sum()),
            "excess_in_stable_established_qb_games": float(fr.diff[stable & est].sum()),
            "frame_delta_ll_if_qb_change_excess_were_zero": float(
                (fr.total_excess - fr.diff[chg].sum()) / fr.n
            ),
        },
    }
    aff_h = (hl == 1) & ~(al == 1)
    aff_a = (al == 1) & ~(hl == 1)
    aff = aff_h | aff_a
    own = np.where(aff_h, fr.pm, 1 - fr.pm)[aff]
    mkt = np.where(aff_h, fr.pk, 1 - fr.pk)[aff]
    won = np.where(aff_h, fr.y, 1 - fr.y)[aff]
    qb["affected_team_when_only_one_incoming_qb_is_less_experienced"] = {
        "n": int(aff.sum()),
        "model_only_mean_win_prob_of_affected_team": float(own.mean()),
        "market_mean_win_prob_of_affected_team": float(mkt.mean()),
        "observed_win_rate_of_affected_team": float(won.mean()),
        "model_only_minus_observed_pp": float((own.mean() - won.mean()) * 100),
        "market_minus_observed_pp": float((mkt.mean() - won.mean()) * 100),
        "model_only_minus_market_pp": float((own.mean() - mkt.mean()) * 100),
    }
    qb["timing_by_qb_change"] = {
        f"{name}_{label}": fr.stats(((wk >= lo) & (wk <= hi)) & m)
        for name, lo, hi in TIMING
        for label, m in (("qb_change", chg), ("stable_qb", stable))
    }
    qb["road_favorite_by_model_only_by_qb_change"] = {
        "road_favorite_and_qb_change": fr.stats(~home_fav_m & chg),
        "road_favorite_and_stable_qb": fr.stats(~home_fav_m & stable),
        "home_favorite_and_qb_change": fr.stats(home_fav_m & chg),
        "home_favorite_and_stable_qb": fr.stats(home_fav_m & stable),
    }
    feat_agree = d[
        ["h_qb_change", "a_qb_change", "h_feature_qb_change", "a_feature_qb_change"]
    ].dropna()
    qb["feature_builder_flag_vs_this_audit_flag"] = {
        "note": "feature builder flags change versus the last starter of any earlier game, across seasons",
        "n_team_sides_compared": int(2 * len(feat_agree)),
        "agree": int(
            (feat_agree["h_qb_change"] == feat_agree["h_feature_qb_change"]).sum()
            + (feat_agree["a_qb_change"] == feat_agree["a_feature_qb_change"]).sum()
        ),
    }
    out["6_qb_p31_deep_dive"] = qb
    return out


LEAK_CANDIDATES = (
    "2_season_timing/weeks_1_4",
    "2_season_timing/weeks_5_12",
    "2_season_timing/weeks_13_18",
    "3_favorite_magnitude/by_model_only_probability/coin_flip_50_60",
    "3_favorite_magnitude/by_model_only_probability/moderate_60_75",
    "3_favorite_magnitude/by_model_only_probability/heavy_75_plus",
    "4_game_context/divisional",
    "4_game_context/road_favorite_by_model_only",
    "4_game_context/short_week_either_team",
    "5_discrepancy/gap_ge_10pp_printed_integers",
    "5_discrepancy/model_only_and_market_pick_different_team",
    "6_qb_p31_deep_dive/qb_starter_change_either_team",
    "6_qb_p31_deep_dive/qb_change_incoming_less_experienced",
    "6_qb_p31_deep_dive/low_sample_qb_lt_100_prior_dropbacks",
    "6_qb_p31_deep_dive/qb_change_and_low_sample",
    "6_qb_p31_deep_dive/overlap_with_gap_ge_10pp/gap_ge_10pp_and_qb_change",
)


def ranked_leaks(slices: dict) -> list[dict]:
    """Named regimes (complements and sensitivity variants excluded), by share of excess log loss.

    Regimes overlap, so shares do not add up; the report states the overlaps.
    """
    cands = []
    for path in LEAK_CANDIDATES:
        node = slices
        for part in path.split("/"):
            node = node[part]
        cands.append((path, node))
    keep = [(n, v) for n, v in cands if v["delta_log_loss"] > 0]
    keep.sort(key=lambda t: -t[1]["share_of_total_excess_ll"])
    return [
        {
            "slice": n,
            "n": v["n"],
            "delta_log_loss": v["delta_log_loss"],
            "ci_95": [v["ci_95_low"], v["ci_95_high"]],
            "ci_excludes_zero": v["ci_95_low"] is not None and v["ci_95_low"] > 0,
            "share_of_total_excess_ll": v["share_of_total_excess_ll"],
            "share_of_games": v["share_of_games"],
            "concentration_ratio": v["concentration_ratio"],
        }
        for n, v in keep
    ]


# ------------------------------------------------------------------ code audit constants
def code_audit() -> dict:
    fp = FeatureParams()
    return {
        "qb_rate_decay_per_update": fp.qb_decay,
        "qb_rate_prior_pseudo_dropbacks": fp.qb_prior,
        "qb_rate_prior_mean_epa_per_dropback": 0.0,
        "qb_season_keep": fp.qb_keep,
        "note": "values read from FeatureParams; see the report for file:line citations",
    }


# ------------------------------------------------------------------ rendering
def f4(x: float) -> str:
    return f"{x:.4f}"


def pct1(x: float) -> str:
    return f"{100 * x:.1f}%"


HEAD = (
    "| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | "
    "share of excess LL | share of games |\n|---|---:|---:|---:|---:|---|---:|---:|---:|---:|"
)


def row(name: str, s: dict) -> str:
    if s["n"] == 0:
        return f"| `{name}` | 0 | | | | | | | | |"
    ci = (
        "n/a (1 block per season)"
        if s["ci_95_low"] is None
        else f"[{s['ci_95_low']:+.4f}, {s['ci_95_high']:+.4f}]"
    )
    return (
        f"| `{name}` | {s['n']} | {f4(s['model_only_log_loss'])} | {f4(s['market_log_loss'])} | "
        f"{s['delta_log_loss']:+.4f} | {ci} | "
        f"{pct1(s['model_only_acc'])} | {pct1(s['market_acc'])} | "
        f"{pct1(s['share_of_total_excess_ll'])} | {pct1(s['share_of_games'])} |"
    )


def table(items: dict) -> str:
    return "\n".join([HEAD, *(row(k, v) for k, v in items.items())])


def render_tables(res: dict) -> str:
    s = res["slices"]
    parts = [
        f"Total excess log loss over the frame: {res['total_excess_ll']:.4f} (sum of per-game model_only minus market)."
    ]
    parts += [
        "",
        "### 1. Overall and by season",
        "",
        table(s["1_overall"]["overall"]),
        "",
        table(s["1_overall"]["by_season"]),
    ]
    parts += ["", "### 2. Season timing", "", table(s["2_season_timing"])]
    for fam, title in (
        ("by_model_only_probability", "model_only"),
        ("by_market_probability", "market"),
    ):
        grp = s["3_favorite_magnitude"][fam]
        parts += [
            "",
            f"### 3. Favorite magnitude, binned by {title} probability",
            "",
            table(grp),
            "",
        ]
        parts += [
            "| bucket | n | bin source | predicted fav-side mean | other source, same side | observed fav win rate | overconfidence (pp) | 95% CI (pp) | picks differ |",
            "|---|---:|---|---:|---:|---:|---:|---|---:|",
        ]
        for k, v in grp.items():
            c = v["calibration"]
            parts.append(
                f"| `{k}` | {c['n']} | {c['bin_defined_by']} | {pct1(c['predicted_mean_fav_side'])} | "
                f"{pct1(c['other_source_mean_same_side'])} | {pct1(c['observed_fav_win_rate'])} | "
                f"{c['overconfidence_pp']:+.1f} | [{c['overconfidence_pp_ci95'][0]:+.1f}, "
                f"{c['overconfidence_pp_ci95'][1]:+.1f}] | {v['model_and_market_pick_different_team']} |"
            )
    parts += ["", "### 4. Game context", "", table(s["4_game_context"])]
    d5 = s["5_discrepancy"]
    parts += [
        "",
        "### 5. Discrepancy regime",
        "",
        table(
            {
                k: v
                for k, v in d5.items()
                if "n" in v and k != "cross_check_vs_DISCREPANCY_10PP_HISTORY"
            }
        ),
    ]
    x = d5["cross_check_vs_DISCREPANCY_10PP_HISTORY"]
    parts += [
        "",
        "Cross-check against `DISCREPANCY_10PP_HISTORY` (`src/ensemblitz/explain.py`):",
        "",
        "| field | this audit | history |",
        "|---|---:|---:|",
    ]
    for k in (
        "n_games",
        "share_pct",
        "model_only_acc",
        "market_acc",
        "model_only_ll",
        "market_ll",
        "opposite_winner_n",
    ):
        parts.append(f"| {k} | {x[k]['here']} | {x[k]['history']} |")
    parts.append(f"| ll_diff_ci95 | {x['ll_diff_ci95_here']} | {x['ll_diff_ci95_history']} |")
    q = s["6_qb_p31_deep_dive"]
    qt = {k: v for k, v in q.items() if isinstance(v, dict) and "share_of_total_excess_ll" in v}
    parts += [
        "",
        "### 6. P3.1 deep dive: QB continuity, incoming-QB experience and QB sample size",
        "",
        table(qt),
    ]
    ov = q["overlap_with_gap_ge_10pp"]
    parts += [
        "",
        "Overlap of the >= 10 pp discrepancy bucket with QB changes:",
        "",
        table({k: v for k, v in ov.items() if isinstance(v, dict)}),
    ]
    parts += ["", "| overlap measure | value |", "|---|---:|"]
    for k in (
        "gap_ge_10pp_games",
        "share_of_gap_ge_10pp_games_with_qb_change",
        "share_of_qb_change_games_with_gap_ge_10pp",
        "share_of_all_games_with_gap_ge_10pp",
    ):
        v = ov[k]
        parts.append(f"| {k} | {v if isinstance(v, int) else pct1(v)} |")
    ec = q["excess_ll_concentration"]
    parts += ["", "| excess log loss (sum) | value | share of total |", "|---|---:|---:|"]
    for k, v in ec.items():
        if k.startswith("frame_delta"):
            parts.append(f"| {k} | {v:.4f} | |")
        else:
            parts.append(f"| {k} | {v:.4f} | {pct1(v / ec['total_excess_ll'])} |")
    ex = q["affected_team_when_only_one_incoming_qb_is_less_experienced"]
    parts += [
        "",
        "Affected team (exactly one team starts a less experienced incoming QB):",
        "",
        "| measure | value |",
        "|---|---:|",
    ]
    for k, v in ex.items():
        parts.append(
            f"| {k} | {v if isinstance(v, int) else f'{v:.4f}' if 'pp' not in k else f'{v:+.2f}'} |"
        )
    parts += [
        "",
        "QB change by timing and by favorite side:",
        "",
        table({**q["timing_by_qb_change"], **q["road_favorite_by_model_only_by_qb_change"]}),
    ]
    cov = q["label_coverage"]
    fb = q["feature_builder_flag_vs_this_audit_flag"]
    parts += [
        "",
        f"Label coverage: starter change known for {cov['starter_change_known']} of {cov['n']} games, dropbacks for {cov['dropbacks_known']}. "
        f"The feature builder's own `*_qb_change` flag agrees with this audit's flag on {fb['agree']} of {fb['n_team_sides_compared']} team-sides.",
    ]
    parts += [
        "",
        "### Ranked leaks (named regimes with positive delta, by share of total excess log loss; regimes overlap)",
        "",
        "| rank | slice | n | delta LL | 95% CI | share of excess | share of games | concentration |",
        "|---:|---|---:|---:|---|---:|---:|---:|",
    ]
    for i, r in enumerate(res["ranked_leaks"], 1):
        parts.append(
            f"| {i} | `{r['slice']}` | {r['n']} | {r['delta_log_loss']:+.4f} | {'n/a' if r['ci_95'][0] is None else f'[{r["ci_95"][0]:+.4f}, {r["ci_95"][1]:+.4f}]'} | "
            f"{pct1(r['share_of_total_excess_ll'])} | {pct1(r['share_of_games'])} | {r['concentration_ratio']:.2f} |"
        )
    return "\n".join(parts)


def render_provenance(res: dict) -> str:
    p = res["provenance"]
    lv = p["label_metadata_vintage"]
    mv = p["model_only_vintage"]
    lines = [
        "| item | value |",
        "|---|---|",
        f"| repository_commit_sha | `{p['repository_commit_sha']}` |",
        f"| inputs clean at run | {p['inputs_clean_at_run']} |",
        f"| generated_at_utc | {p['generated_at_utc']} |",
        f"| baseline_components.parquet SHA-256 | `{mv['baseline_components_sha256']}` |",
        f"| parquet untouched vs original | {mv['baseline_components_untouched']} |",
        f"| MODEL_ONLY log loss (parity) | `{res['parity']['model_only_log_loss']!r}` |",
        f"| label PBP vintage id | `{lv['pbp_vintage_id']}` |",
    ]
    for k, v in lv["tables_sha256"].items():
        lines.append(f"| {k} SHA-256 | `{v}` |")
    lines.append(f"| nflreadpy | {lv['nflreadpy_version']} |")
    lines += [
        "",
        "PBP season SHA-256 (label table input only):",
        "",
        "| season | SHA-256 |",
        "|---|---|",
    ]
    lines += [f"| {k} | `{v}` |" for k, v in lv["pbp_season_sha256"].items()]
    return "\n".join(lines)


def replace_block(text: str, name: str, body: str) -> str:
    block = f"<!-- BEGIN GENERATED:{name} -->\n{body}\n<!-- END GENERATED:{name} -->"
    new, n = re.subn(GEN_RE.format(name=name), lambda _: block, text, flags=re.S)
    if n != 1:
        raise SystemExit(f"markdown marker block {name!r} not found exactly once")
    return new


def clean(o: object) -> object:
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args()

    cache_hash_before = sha256_file(CACHE)
    tables = {
        "schedules": C.RAW_DIR / "schedules.parquet",
        "team_games": C.PROC_DIR / "team_games.parquet",
        "qb_games": C.PROC_DIR / "qb_games.parquet",
    }
    for p in tables.values():
        if not p.is_file():
            raise SystemExit(f"missing {p}: run `ensemblitz update --last 2025` first")
    prov = provenance(tables, args.allow_dirty)

    frame = scoring_frame()
    fr = Frame(frame)
    sched = load.load_schedules()
    sched = sched[sched["season"] >= C.FIRST_SEASON]
    qbg = pd.read_parquet(tables["qb_games"])
    labels = pregame_labels(sched, qbg)
    check = label_self_check(sched, qbg, labels)
    slices = build_slices(fr, labels)

    if sha256_file(CACHE) != cache_hash_before:
        raise SystemExit("baseline_components.parquet changed during the audit")
    res = {
        "provenance": prov,
        "parity": {
            "model_only_log_loss": float(fr.ll_m.mean()),
            "expected": EXPECTED_MODEL_ONLY_LL,
            "bit_exact": bool(float(fr.ll_m.mean()) == EXPECTED_MODEL_ONLY_LL),
            "market_log_loss": float(fr.ll_k.mean()),
            "n": fr.n,
            "walk_forward_function": "walk_forward_model_only (market columns dropped before the stack; no Ensemble)",
            "frame_note": (
                "the 2,133-game baseline frame keeps weeks <= 18 with a regular-season-style game id, "
                "so it contains the 2018-2020 wild-card games played in 'week 18'; "
                "see 1_overall.postseason_rows_in_frame"
            ),
        },
        "pregame_label_self_check": check,
        "total_excess_ll": fr.total_excess,
        "slices": slices,
        "ranked_leaks": ranked_leaks(slices),
        "qb_pipeline_constants": code_audit(),
        "command": "python scripts/audit_model_only_errors.py",
    }
    res = clean(res)
    if args.no_write:
        print(json.dumps(res["ranked_leaks"][:10], indent=1))
        return
    JSON_OUT.write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
    text = MD_OUT.read_text()
    text = replace_block(text, "provenance", render_provenance(res))
    text = replace_block(text, "tables", render_tables(res))
    MD_OUT.write_text(text)
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
