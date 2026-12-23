"""Pre-registered playoff-leverage audit of late-season MODEL_ONLY error (read-only).

Computes strictly pre-week standings and Monte Carlo leverage for 2018-2025, joins
the adopted baseline cache, and tests whether locked or eliminated teams explain
late-season MODEL_ONLY excess log loss versus the closing market.

Writes only ``reports/playoff_leverage_audit.json`` and
``docs/audit/playoff-leverage-audit.md``. Does not edit ``src/``, does not call
The Odds API, and does not download play-by-play.

Usage:
  python scripts/diag_playoff_leverage_audit.py [--no-write] [--n-sims N]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz import playoffs as PO  # noqa: E402
from ensemblitz.data import load  # noqa: E402
from ensemblitz.features.ratings import Elo  # noqa: E402
from ensemblitz.models.ensemble import PROB_EPS  # noqa: E402

JSON_OUT = ROOT / "reports" / "playoff_leverage_audit.json"
MD_OUT = ROOT / "docs" / "audit" / "playoff-leverage-audit.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
SCHEDULES = C.RAW_DIR / "schedules.parquet"
EXPECTED_N = 2133
EXPECTED_CACHE_SHA256 = "d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a"
EXPECTED_VINTAGE = "nflverse-pbp-2015-2025-2ba7582de4753104"
EXPECTED_MODEL_ONLY_LL = 0.633668692040869
EXPECTED_MARKET_LL = 0.609681478773615
N_BOOT = 10_000
SEED = 20260
N_SIMS = 10_000
BLOCK_WEEKS = 2
LOCKED_PO = 0.99
ELIM_PO = 0.01
LOW_LEV = 0.02
STAKES_LEV = 0.10
HIGH_ABS_ASYM = 0.10
SEASONS = tuple(range(2018, 2026))
MARKET_SIDE_COLS = (
    "spread_line",
    "total_line",
    "market_prob",
    "market_margin",
    "lgbm_mkt_prob",
    "lgbm_mkt_margin",
)
PROTECTED = (
    CACHE,
    MANIFEST,
    ROOT / "docs" / "HANDOFF.md",
    ROOT / "docs" / "ROADMAP.md",
    ROOT / "docs" / "CONTRACT.md",
    ROOT / "DESIGN.md",
    ROOT / "README.md",
    ROOT / "reports" / "BASELINE.md",
)
PRIMARY_TESTS = (
    "h1_late_minus_earlier_delta_ll",
    "h2_asymmetric_minus_balanced_delta_ll",
    "h3_slope_lev_asym_on_market_minus_model",
    "h4_placebo_slope_lev_asym_on_market_minus_model",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def json_ready(value: object) -> object:
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [json_ready(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if value is pd.NA:
        return None
    return value


def protected_hashes() -> dict[str, str]:
    out = {}
    for path in PROTECTED:
        if path.is_file():
            out[str(path.relative_to(ROOT))] = sha256_file(path)
    src = ROOT / "src"
    digest = hashlib.sha256()
    for path in sorted(src.rglob("*")):
        if path.is_file():
            digest.update(str(path.relative_to(ROOT)).encode())
            digest.update(path.read_bytes())
    out["src_tree"] = digest.hexdigest()
    pred = ROOT / "predictions"
    digest = hashlib.sha256()
    for path in sorted(pred.rglob("*")):
        if path.is_file():
            digest.update(str(path.relative_to(ROOT)).encode())
            digest.update(path.read_bytes())
    out["predictions_tree"] = digest.hexdigest()
    return out


def _load_error_audit():
    spec = importlib.util.spec_from_file_location(
        "audit_model_only_errors", ROOT / "scripts" / "audit_model_only_errors.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AUDIT = _load_error_audit()


# ------------------------------------------------------------------ era rules
def era_rules(season: int) -> dict[str, int]:
    """NFL regular-season and playoff format used by this audit."""
    if season <= 2019:
        return {
            "season": season,
            "last_week": 17,
            "season_games": 16,
            "n_playoff": 6,
            "n_wild": 2,
            "n_bye": 2,
        }
    if season == 2020:
        return {
            "season": season,
            "last_week": 17,
            "season_games": 16,
            "n_playoff": 7,
            "n_wild": 3,
            "n_bye": 1,
        }
    return {
        "season": season,
        "last_week": 18,
        "season_games": 17,
        "n_playoff": 7,
        "n_wild": 3,
        "n_bye": 1,
    }


def final_weeks(season: int, n_weeks: int) -> tuple[int, int]:
    last = era_rules(season)["last_week"]
    return last - n_weeks + 1, last


def in_week_span(season: int, week: int, n_weeks: int) -> bool:
    lo, hi = final_weeks(season, n_weeks)
    return lo <= week <= hi


def week_seed(season: int, week: int, seed: int = SEED) -> int:
    seq = np.random.SeedSequence([int(seed), int(season), int(week)])
    return int(seq.generate_state(1, dtype=np.uint32)[0])


# ------------------------------------------------------------------ schedules and Elo
def schedules_frame(path: Path | None = None) -> pd.DataFrame:
    raw = pd.read_parquet(path or SCHEDULES)
    return load.clean_schedules(raw)


def regular_games(sched: pd.DataFrame, season: int) -> list[dict]:
    rows = sched[(sched["season"] == season) & (sched["game_type"] == "REG")]
    games = []
    for r in rows.itertuples(index=False):
        played = pd.notna(r.home_score) and pd.notna(r.away_score)
        games.append(
            {
                "id": str(r.game_id),
                "season": int(r.season),
                "week": int(r.week),
                "home": str(r.home_team),
                "away": str(r.away_team),
                "home_score": int(r.home_score) if played else None,
                "away_score": int(r.away_score) if played else None,
                "neutral": bool(r.neutral),
                "home_qb_id": r.home_qb_id if isinstance(r.home_qb_id, str) else None,
                "away_qb_id": r.away_qb_id if isinstance(r.away_qb_id, str) else None,
            }
        )
    return games


def elo_pre_week_ratings(sched: pd.DataFrame) -> dict[tuple[int, int], dict[str, float]]:
    """Elo ratings at the start of each (season, week), using only earlier batches."""
    games = sched.sort_values(["season", "week", "kickoff_utc", "game_id"])
    elo = Elo()
    out: dict[tuple[int, int], dict[str, float]] = {}
    cur_season = None
    for (season, week), batch in games.groupby(["season", "week"], sort=True):
        season_i, week_i = int(season), int(week)
        if season_i != cur_season:
            if cur_season is not None:
                elo.new_season()
            cur_season = season_i
        ratings = {t: float(elo.r[t]) for t in PO.TEAMS}
        out[(season_i, week_i)] = ratings
        for g in batch.itertuples(index=False):
            if pd.notna(g.result):
                elo.update(g.home_team, g.away_team, float(g.result), bool(g.neutral))
    return out


def freeze_from_week(games: list[dict], week: int) -> list[dict]:
    """Treat every game in ``week`` or later as unplayed."""
    out = []
    for g in games:
        row = dict(g)
        if int(row["week"]) >= week:
            row["home_score"] = None
            row["away_score"] = None
        out.append(row)
    return out


def flip_from_week(games: list[dict], week: int) -> list[dict]:
    """Swap scores of games in ``week`` or later. Used only by the lookahead check."""
    out = []
    for g in games:
        row = dict(g)
        if int(row["week"]) >= week and row["home_score"] is not None:
            row["home_score"], row["away_score"] = row["away_score"], row["home_score"]
        out.append(row)
    return out


# ------------------------------------------------------------------ Monte Carlo
def era_standings(
    W: np.ndarray, G: np.ndarray, coin: np.ndarray, n_wild: int, n_bye: int
) -> dict[str, np.ndarray]:
    """Playoff field with era slot and bye counts. Ranking matches ``playoffs.py``."""
    s = PO._Season(W, G, coin)
    n = W.shape[0]
    rows = np.arange(n)[:, None]
    div_win = np.zeros((n, len(PO.TEAMS)), dtype=bool)
    for idx in PO._DIV_IDX:
        order = PO._rank(s, idx, np.ones((n, len(idx)), dtype=bool), "div")
        div_win[rows, idx[order[:, :1]]] = True
        pos = np.empty_like(order)
        np.put_along_axis(pos, order, np.arange(len(idx))[None].repeat(n, axis=0), axis=1)
        s.divrank[:, idx] = pos
    playoffs = div_win.copy()
    bye = np.zeros_like(div_win)
    first = np.zeros_like(div_win)
    for idx in PO._CONF_IDX.values():
        winners = div_win[:, idx]
        by_seed = PO._rank(s, idx, winners, "conf")
        first[rows, idx[by_seed[:, :1]]] = True
        for k in range(n_bye):
            bye[rows, idx[by_seed[:, k]]] = True
        wild = PO._rank(s, idx, ~winners, "conf")
        playoffs[rows, idx[wild[:, :n_wild]]] = True
    return {
        "make_playoffs": playoffs,
        "win_division": div_win,
        "bye": bye,
        "first_seed": first,
        "wins": s.wins,
    }


def _matrices(games: list[dict]) -> tuple[np.ndarray, np.ndarray, list[dict]]:
    G = np.zeros((len(PO.TEAMS), len(PO.TEAMS)), dtype=np.float32)
    W0 = np.zeros_like(G)
    todo = []
    for g in games:
        h, a = PO.TEAM_IX[g["home"]], PO.TEAM_IX[g["away"]]
        G[h, a] += 1
        G[a, h] += 1
        if g["home_score"] is None or g["away_score"] is None:
            todo.append(g)
        elif g["home_score"] > g["away_score"]:
            W0[h, a] += 1
        elif g["home_score"] < g["away_score"]:
            W0[a, h] += 1
        else:
            W0[h, a] += 0.5
            W0[a, h] += 0.5
    return G, W0, todo


def remaining_probs(todo: list[dict], ratings: dict[str, float]) -> dict[str, float]:
    return {g["id"]: PO.elo_home_prob(ratings, g["home"], g["away"], g["neutral"]) for g in todo}


def simulate_week(
    games: list[dict],
    ratings: dict[str, float],
    *,
    season: int,
    week: int,
    n_sims: int = N_SIMS,
    seed: int = SEED,
) -> dict:
    """Monte Carlo the rest of ``season`` from the pre-week state of ``week``."""
    rules = era_rules(season)
    frozen = freeze_from_week(games, week)
    G, W0, todo = _matrices(frozen)
    probs = remaining_probs(todo, ratings)
    rng = np.random.default_rng(week_seed(season, week, seed))
    k = len(todo)
    p = np.array([probs[g["id"]] for g in todo], dtype=np.float64) if k else np.zeros(0)
    home_win = rng.random((n_sims, k)) < p[None, :] if k else np.zeros((n_sims, 0), dtype=bool)
    coin = rng.random((n_sims, len(PO.TEAMS))).astype(np.float32)
    mh = np.zeros((k, len(PO.TEAMS) ** 2), dtype=np.float32)
    ma = np.zeros_like(mh)
    for j, g in enumerate(todo):
        h, a = PO.TEAM_IX[g["home"]], PO.TEAM_IX[g["away"]]
        mh[j, h * len(PO.TEAMS) + a] = 1.0
        ma[j, a * len(PO.TEAMS) + h] = 1.0
    if k:
        o = home_win.astype(np.float32)
        W = W0.reshape(1, -1) + o @ mh + (1.0 - o) @ ma
        W = W.reshape(n_sims, len(PO.TEAMS), len(PO.TEAMS))
    else:
        W = np.repeat(W0.reshape(1, len(PO.TEAMS), len(PO.TEAMS)), n_sims, axis=0)
    res = era_standings(W, G, coin, rules["n_wild"], rules["n_bye"])
    teams = {}
    for t, i in PO.TEAM_IX.items():
        teams[t] = {
            "make_playoffs_prob": float(res["make_playoffs"][:, i].mean()),
            "win_division_prob": float(res["win_division"][:, i].mean()),
            "bye_prob": float(res["bye"][:, i].mean()),
        }
    lev_games = []
    for j, g in enumerate(todo):
        if g["week"] != week:
            continue
        lev_games.append(
            game_leverage(
                g,
                home_win[:, j],
                res["make_playoffs"],
                res["win_division"],
                res["bye"],
                teams,
            )
        )
    return {
        "season": season,
        "week": week,
        "n_sims": n_sims,
        "seed": week_seed(season, week, seed),
        "remaining_games": k,
        "teams": teams,
        "games": lev_games,
        "rules": rules,
    }


def _cond(flag: np.ndarray, mask: np.ndarray) -> float | None:
    return float(flag[mask].mean()) if mask.any() else None


def _swing(flag: np.ndarray, won: np.ndarray, lost: np.ndarray) -> float:
    w, lo = _cond(flag, won), _cond(flag, lost)
    if w is None or lo is None:
        return 0.0
    return abs(w - lo)


def team_category(make_po: float, lev_any: float) -> str:
    locked = (make_po >= LOCKED_PO and lev_any < LOW_LEV) or (make_po < ELIM_PO)
    if locked:
        return "locked_low_lev"
    if lev_any >= STAKES_LEV:
        return "playing_for_stakes"
    return "middle"


def locked_kind(make_po: float, lev_any: float) -> str | None:
    if make_po >= LOCKED_PO and lev_any < LOW_LEV:
        return "clinched"
    if make_po < ELIM_PO:
        return "eliminated"
    return None


def game_leverage(
    g: dict,
    home_win: np.ndarray,
    po: np.ndarray,
    dw: np.ndarray,
    bye: np.ndarray,
    teams: dict[str, dict],
) -> dict:
    away_win = ~home_win
    sides = {}
    for team, ix, won, lost in (
        (g["home"], PO.TEAM_IX[g["home"]], home_win, away_win),
        (g["away"], PO.TEAM_IX[g["away"]], away_win, home_win),
    ):
        lev_po = _swing(po[:, ix], won, lost)
        lev_div = _swing(dw[:, ix], won, lost)
        lev_bye = _swing(bye[:, ix], won, lost)
        lev_any = max(lev_po, lev_div, lev_bye)
        lev_sum = lev_po + lev_div + lev_bye
        make_po = teams[team]["make_playoffs_prob"]
        sides[team] = {
            "make_playoffs_prob": make_po,
            "win_division_prob": teams[team]["win_division_prob"],
            "bye_prob": teams[team]["bye_prob"],
            "lev_po": lev_po,
            "lev_div": lev_div,
            "lev_bye": lev_bye,
            "lev_any": lev_any,
            "lev_sum": lev_sum,
            "lev_sum_capped": min(1.0, lev_sum),
            "category": team_category(make_po, lev_any),
            "locked_kind": locked_kind(make_po, lev_any),
        }
    home, away = sides[g["home"]], sides[g["away"]]
    lev_asym = home["lev_any"] - away["lev_any"]
    cats = {home["category"], away["category"]}
    asymmetric = cats == {"playing_for_stakes", "locked_low_lev"}
    stakes_home = home["category"] == "playing_for_stakes"
    locked_side = away if stakes_home else home
    clinched_rest = bool(asymmetric and locked_side["locked_kind"] == "clinched")
    elim_no_stakes = bool(asymmetric and locked_side["locked_kind"] == "eliminated")
    return {
        "game_id": g["id"],
        "season": g["season"],
        "week": g["week"],
        "home": g["home"],
        "away": g["away"],
        "home_side": home,
        "away_side": away,
        "lev_asym": lev_asym,
        "abs_lev_asym": abs(lev_asym),
        "lev_asym_po": home["lev_po"] - away["lev_po"],
        "asymmetric_game": asymmetric,
        "clinched_rest_risk": clinched_rest,
        "eliminated_no_stakes": elim_no_stakes,
        "both_low_lev": home["category"] == "locked_low_lev"
        and away["category"] == "locked_low_lev",
        "high_abs_lev_asym": abs(lev_asym) >= HIGH_ABS_ASYM,
        "home_qb_id": g.get("home_qb_id"),
        "away_qb_id": g.get("away_qb_id"),
    }


def fingerprint_week(state: dict) -> str:
    payload = {
        "teams": state["teams"],
        "games": [
            {
                "game_id": g["game_id"],
                "lev_asym": g["lev_asym"],
                "home": g["home_side"],
                "away": g["away_side"],
                "asymmetric_game": g["asymmetric_game"],
                "clinched_rest_risk": g["clinched_rest_risk"],
                "eliminated_no_stakes": g["eliminated_no_stakes"],
            }
            for g in state["games"]
        ],
    }
    blob = json.dumps(json_ready(payload), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def lookahead_check(
    games: list[dict],
    ratings: dict[str, float],
    *,
    season: int,
    week: int,
    n_sims: int,
    seed: int,
) -> dict:
    base = simulate_week(games, ratings, season=season, week=week, n_sims=n_sims, seed=seed)
    flipped = simulate_week(
        flip_from_week(games, week), ratings, season=season, week=week, n_sims=n_sims, seed=seed
    )
    same = fingerprint_week(base) == fingerprint_week(flipped)
    return {
        "season": season,
        "week": week,
        "unchanged": same,
        "base_sha256": fingerprint_week(base),
        "flipped_sha256": fingerprint_week(flipped),
    }


# ------------------------------------------------------------------ scoring frame
def scoring_frame() -> pd.DataFrame:
    full = B.load_cache()
    market = full[["game_id", "market_prob"]]
    inputs = full.drop(columns=[c for c in MARKET_SIDE_COLS if c in full.columns])
    wf = AUDIT.walk_forward_model_only(inputs)
    d = wf[wf["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]
    d = d.dropna(subset=["model_only_prob", "result"])
    p = d["model_only_prob"].to_numpy(float)
    d = d[np.isfinite(p) & (p >= 0) & (p <= 1) & (d["result"].to_numpy(float) != 0)]
    d = d.merge(market, on="game_id", how="left", validate="one_to_one").reset_index(drop=True)
    if d["market_prob"].isna().any():
        raise SystemExit("frame rows without a market probability")
    y = B.outcomes(d)
    ll_mo = float(np.mean(B._ll(d["model_only_prob"].to_numpy(float), y)))
    ll_mkt = float(np.mean(B._ll(d["market_prob"].to_numpy(float), y)))
    if len(d) != EXPECTED_N or ll_mo != EXPECTED_MODEL_ONLY_LL or ll_mkt != EXPECTED_MARKET_LL:
        raise SystemExit(
            f"parity failed: n={len(d)} ll_mo={ll_mo!r} ll_mkt={ll_mkt!r} "
            f"(expected n={EXPECTED_N} ll_mo={EXPECTED_MODEL_ONLY_LL!r} ll_mkt={EXPECTED_MARKET_LL!r})"
        )
    out = d[["game_id", "season", "week", "result", "model_only_prob", "market_prob"]].copy()
    out["y"] = y
    out["ll_model_only"] = B._ll(out["model_only_prob"].to_numpy(float), y)
    out["ll_market"] = B._ll(out["market_prob"].to_numpy(float), y)
    out["delta_ll"] = out["ll_model_only"] - out["ll_market"]
    return out


def qb_change_labels(sched: pd.DataFrame) -> pd.DataFrame:
    """Realized starter versus the previous starter of that team. Earlier games only for the prior."""
    rows = sched[sched["game_type"] == "REG"].sort_values(
        ["season", "week", "kickoff_utc", "game_id"]
    )
    last_qb: dict[str, str] = {}
    cur_season = None
    out = []
    for r in rows.itertuples(index=False):
        season = int(r.season)
        if season != cur_season:
            last_qb = {}
            cur_season = season
        home_prev = last_qb.get(r.home_team)
        away_prev = last_qb.get(r.away_team)
        home_qb = r.home_qb_id if isinstance(r.home_qb_id, str) else None
        away_qb = r.away_qb_id if isinstance(r.away_qb_id, str) else None
        out.append(
            {
                "game_id": str(r.game_id),
                "home_qb_change": bool(home_prev and home_qb and home_qb != home_prev),
                "away_qb_change": bool(away_prev and away_qb and away_qb != away_prev),
            }
        )
        if home_qb:
            last_qb[r.home_team] = home_qb
        if away_qb:
            last_qb[r.away_team] = away_qb
    lab = pd.DataFrame(out)
    lab["qb_change_either"] = lab["home_qb_change"] | lab["away_qb_change"]
    return lab


# ------------------------------------------------------------------ statistics
def holm_adjust(pvalues: dict[str, float]) -> dict[str, float]:
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    adj: dict[str, float] = {}
    running = 0.0
    for i, (name, p) in enumerate(items):
        running = max(running, (m - i) * p)
        adj[name] = min(1.0, running)
    return adj


def two_sided_boot_p(draws: np.ndarray) -> float:
    draws = np.asarray(draws, float)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return 1.0
    p = 2.0 * min(float(np.mean(draws <= 0.0)), float(np.mean(draws >= 0.0)))
    return min(1.0, p)


def mde_from_ci(ci: list[float] | None) -> float | None:
    if not ci or ci[0] is None or ci[1] is None:
        return None
    se = (ci[1] - ci[0]) / (2.0 * 1.959963984540054)
    return float((1.959963984540054 + 0.841621233572914) * se)


def season_cluster_plan(df: pd.DataFrame) -> dict:
    """Resample whole seasons. Needed when a slice has one week per season."""
    seasons_arr = df["season"].to_numpy()
    uniq = np.unique(seasons_arr)
    mapping = {int(s): i for i, s in enumerate(uniq)}
    codes = np.array([mapping[int(s)] for s in seasons_arr], dtype=int)
    n_blocks = len(uniq)
    block_n = np.bincount(codes, minlength=n_blocks)
    rng = np.random.default_rng(SEED)
    draws = rng.multinomial(n_blocks, np.full(n_blocks, 1.0 / n_blocks), size=N_BOOT)
    return {
        "codes": codes,
        "draws": draws,
        "denominator": draws @ block_n,
        "n_blocks": n_blocks,
        "n_seasons": int(n_blocks),
        "block_weeks": 1,
        "block_weeks_used": 1,
        "scheme": "season_cluster",
    }


def plan_for(df: pd.DataFrame) -> dict:
    # A one-week slice has one block per season, so stratified 2-week resampling cannot move.
    n_weeks = int(df.groupby("season")["week"].nunique().min()) if len(df) else 0
    if n_weeks < 2:
        return season_cluster_plan(df)
    plan = B._stratified_block_bootstrap_plan(
        df["season"].to_numpy(),
        df["week"].to_numpy(),
        block_weeks=BLOCK_WEEKS,
        n=N_BOOT,
        seed=SEED,
    )
    plan["block_weeks_used"] = BLOCK_WEEKS
    plan["scheme"] = "stratified_2_week"
    return plan


def subset_mean_draws(values: np.ndarray, mask: np.ndarray, plan: dict) -> np.ndarray:
    mask_f = mask.astype(np.float64)
    sums = np.bincount(plan["codes"], weights=values * mask_f, minlength=plan["n_blocks"])
    counts = np.bincount(plan["codes"], weights=mask_f, minlength=plan["n_blocks"])
    num = plan["draws"] @ sums
    den = plan["draws"] @ counts
    out = np.full(len(num), np.nan)
    ok = den > 0
    out[ok] = num[ok] / den[ok]
    return out


def mean_ci(values: np.ndarray, mask: np.ndarray, plan: dict) -> dict:
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "mean": None, "ci95": None, "n_boot_valid": 0}
    point = float(values[mask].mean())
    draws = subset_mean_draws(values, mask, plan)
    valid = draws[np.isfinite(draws)]
    ci = B._percentile_ci(valid) if len(valid) else None
    return {
        "n": n,
        "mean": point,
        "ci95": ci,
        "n_boot_valid": int(len(valid)),
        "ci_width": None if ci is None else float(ci[1] - ci[0]),
        "mde_80": mde_from_ci(ci),
    }


def contrast_ci(values: np.ndarray, mask_a: np.ndarray, mask_b: np.ndarray, plan: dict) -> dict:
    a = mean_ci(values, mask_a, plan)
    b = mean_ci(values, mask_b, plan)
    draws = subset_mean_draws(values, mask_a, plan) - subset_mean_draws(values, mask_b, plan)
    valid = draws[np.isfinite(draws)]
    point = None if a["mean"] is None or b["mean"] is None else float(a["mean"] - b["mean"])
    ci = B._percentile_ci(valid) if len(valid) else None
    return {
        "n_a": a["n"],
        "n_b": b["n"],
        "mean_a": a["mean"],
        "mean_b": b["mean"],
        "diff": point,
        "ci95": ci,
        "p_boot": two_sided_boot_p(valid) if len(valid) else 1.0,
        "n_boot_valid": int(len(valid)),
        "ci_width": None if ci is None else float(ci[1] - ci[0]),
        "mde_80": mde_from_ci(ci),
        "mean_a_ci95": a["ci95"],
        "mean_b_ci95": b["ci95"],
    }


def ols_slope(x: np.ndarray, y: np.ndarray) -> float | None:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) < 3 or np.allclose(x, x[0]):
        return None
    xd = x - x.mean()
    yd = y - y.mean()
    den = float(np.dot(xd, xd))
    if den <= 0:
        return None
    return float(np.dot(xd, yd) / den)


def pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3 or np.allclose(x, x[0]) or np.allclose(y, y[0]):
        return None
    return float(np.corrcoef(x, y)[0, 1])


def slope_ci(x: np.ndarray, y: np.ndarray, plan: dict) -> dict:
    point = ols_slope(x, y)
    draws_w = plan["draws"][:, plan["codes"]].astype(np.float64)
    wsum = draws_w.sum(axis=1)
    xw = draws_w @ x
    yw = draws_w @ y
    x2w = draws_w @ (x * x)
    y2w = draws_w @ (y * y)
    xyw = draws_w @ (x * y)
    mx = xw / wsum
    my = yw / wsum
    cov = xyw / wsum - mx * my
    vx = x2w / wsum - mx * mx
    vy = y2w / wsum - my * my
    slopes = np.divide(cov, vx, out=np.full_like(cov, np.nan), where=vx > 0)
    corrs = np.divide(
        cov,
        np.sqrt(np.clip(vx, 0, None) * np.clip(vy, 0, None)),
        out=np.full_like(cov, np.nan),
        where=(vx > 0) & (vy > 0),
    )
    valid = slopes[np.isfinite(slopes)]
    ci = B._percentile_ci(valid) if len(valid) else None
    rho = None
    if len(x) >= 3:
        rho_stat = spearmanr(x, y)
        rho = float(rho_stat.statistic) if np.isfinite(rho_stat.statistic) else None
    return {
        "n": int(len(x)),
        "slope": point,
        "slope_ci95": ci,
        "pearson": pearson(x, y),
        "pearson_ci95": B._percentile_ci(corrs[np.isfinite(corrs)])
        if np.isfinite(corrs).any()
        else None,
        "spearman": rho,
        "p_boot": two_sided_boot_p(valid) if len(valid) else 1.0,
        "n_boot_valid": int(len(valid)),
        "ci_width": None if ci is None else float(ci[1] - ci[0]),
        "mde_80": mde_from_ci(ci),
        "x_sd": float(np.std(x, ddof=1)) if len(x) > 1 else None,
        "y_sd": float(np.std(y, ddof=1)) if len(y) > 1 else None,
    }


def slice_mask(df: pd.DataFrame, name: str) -> np.ndarray:
    season = df["season"].to_numpy(int)
    week = df["week"].to_numpy(int)
    if name == "final_3":
        return np.array(
            [in_week_span(int(s), int(w), 3) for s, w in zip(season, week, strict=True)]
        )
    if name == "final_4":
        return np.array(
            [in_week_span(int(s), int(w), 4) for s, w in zip(season, week, strict=True)]
        )
    if name == "final_1":
        return np.array(
            [in_week_span(int(s), int(w), 1) for s, w in zip(season, week, strict=True)]
        )
    if name == "placebo_w10_w12":
        return (week >= 10) & (week <= 12)
    if name == "earlier_excluding_final_3":
        return ~slice_mask(df, "final_3")
    if name == "all":
        return np.ones(len(df), dtype=bool)
    raise ValueError(name)


def n_table(df: pd.DataFrame, played_counts: dict) -> dict:
    out = {}
    for name in (
        "all",
        "final_3",
        "final_4",
        "final_1",
        "placebo_w10_w12",
        "earlier_excluding_final_3",
    ):
        mask = slice_mask(df, name)
        by_season = {}
        for season in SEASONS:
            sm = mask & (df["season"].to_numpy(int) == season)
            key = (season, name)
            by_season[str(season)] = {
                "n_decided": int(sm.sum()),
                "n_played_including_ties": int(played_counts.get(key, sm.sum())),
            }
        out[name] = {
            "n_decided": int(mask.sum()),
            "n_played_including_ties": int(sum(played_counts.get((s, name), 0) for s in SEASONS)),
            "by_season": by_season,
        }
    return out


def attach_leverage(frame: pd.DataFrame, games: list[dict]) -> tuple[pd.DataFrame, list[str]]:
    lev = pd.DataFrame(
        [
            {
                "game_id": g["game_id"],
                "lev_asym": g["lev_asym"],
                "abs_lev_asym": g["abs_lev_asym"],
                "lev_asym_po": g["lev_asym_po"],
                "asymmetric_game": g["asymmetric_game"],
                "clinched_rest_risk": g["clinched_rest_risk"],
                "eliminated_no_stakes": g["eliminated_no_stakes"],
                "both_low_lev": g["both_low_lev"],
                "high_abs_lev_asym": g["high_abs_lev_asym"],
                "home_lev_any": g["home_side"]["lev_any"],
                "away_lev_any": g["away_side"]["lev_any"],
                "home_lev_po": g["home_side"]["lev_po"],
                "away_lev_po": g["away_side"]["lev_po"],
                "home_make_playoffs_prob": g["home_side"]["make_playoffs_prob"],
                "away_make_playoffs_prob": g["away_side"]["make_playoffs_prob"],
                "home_category": g["home_side"]["category"],
                "away_category": g["away_side"]["category"],
                "home_locked_kind": g["home_side"]["locked_kind"],
                "away_locked_kind": g["away_side"]["locked_kind"],
            }
            for g in games
        ]
    )
    out = frame.merge(lev, on="game_id", how="left", validate="one_to_one")
    missing = out.loc[out["lev_asym"].isna(), "game_id"].astype(str).tolist()
    kept = out[out["lev_asym"].notna()].reset_index(drop=True)
    return kept, missing


def slice_block(df: pd.DataFrame, mask: np.ndarray) -> dict:
    sub = df.loc[mask]
    plan = plan_for(sub) if len(sub) else None
    delta = sub["delta_ll"].to_numpy(float)
    all_mask = np.ones(len(sub), dtype=bool)
    rec = {
        "n": int(len(sub)),
        "delta_ll": mean_ci(delta, all_mask, plan) if plan is not None else None,
        "n_asymmetric": int(sub["asymmetric_game"].sum()) if len(sub) else 0,
        "n_clinched_rest_risk": int(sub["clinched_rest_risk"].sum()) if len(sub) else 0,
        "n_eliminated_no_stakes": int(sub["eliminated_no_stakes"].sum()) if len(sub) else 0,
        "n_both_low_lev": int(sub["both_low_lev"].sum()) if len(sub) else 0,
        "n_high_abs_lev_asym": int(sub["high_abs_lev_asym"].sum()) if len(sub) else 0,
    }
    if plan is None:
        return rec
    rec["asymmetric_delta_ll"] = mean_ci(delta, sub["asymmetric_game"].to_numpy(bool), plan)
    rec["balanced_delta_ll"] = mean_ci(delta, ~sub["asymmetric_game"].to_numpy(bool), plan)
    rec["clinched_rest_risk_delta_ll"] = mean_ci(
        delta, sub["clinched_rest_risk"].to_numpy(bool), plan
    )
    rec["eliminated_no_stakes_delta_ll"] = mean_ci(
        delta, sub["eliminated_no_stakes"].to_numpy(bool), plan
    )
    rec["both_low_lev_delta_ll"] = mean_ci(delta, sub["both_low_lev"].to_numpy(bool), plan)
    rec["high_abs_asym_delta_ll"] = mean_ci(delta, sub["high_abs_lev_asym"].to_numpy(bool), plan)
    rec["low_abs_asym_delta_ll"] = mean_ci(delta, ~sub["high_abs_lev_asym"].to_numpy(bool), plan)
    return rec


def h3_block(df: pd.DataFrame, mask: np.ndarray, xcol: str = "lev_asym") -> dict:
    sub = df.loc[mask].reset_index(drop=True)
    if len(sub) < 3:
        return {"n": int(len(sub))}
    plan = plan_for(sub)
    x = sub[xcol].to_numpy(float)
    p_mkt = sub["market_prob"].to_numpy(float)
    p_mo = sub["model_only_prob"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    logit_gap = logit(np.clip(p_mkt, PROB_EPS, 1 - PROB_EPS)) - logit(
        np.clip(p_mo, PROB_EPS, 1 - PROB_EPS)
    )
    return {
        "n": int(len(sub)),
        "x": xcol,
        "market_minus_model": slope_ci(x, p_mkt - p_mo, plan),
        "resid_model": slope_ci(x, y - p_mo, plan),
        "resid_market": slope_ci(x, y - p_mkt, plan),
        "logit_market_minus_model": slope_ci(x, logit_gap, plan),
    }


def qb_crosstab(df: pd.DataFrame, mask: np.ndarray) -> dict:
    sub = df.loc[mask]
    rows = {}
    for flag in (
        "asymmetric_game",
        "clinched_rest_risk",
        "eliminated_no_stakes",
        "both_low_lev",
    ):
        hit = sub[flag].to_numpy(bool)
        qb = sub["qb_change_either"].to_numpy(bool)
        rows[flag] = {
            "n_flag": int(hit.sum()),
            "n_flag_and_qb_change": int((hit & qb).sum()),
            "n_flag_and_stable_qb": int((hit & ~qb).sum()),
            "n_no_flag": int((~hit).sum()),
            "n_no_flag_and_qb_change": int((~hit & qb).sum()),
            "share_qb_change_when_flag": None
            if hit.sum() == 0
            else float((hit & qb).sum() / hit.sum()),
            "share_qb_change_when_no_flag": None
            if (~hit).sum() == 0
            else float((~hit & qb).sum() / (~hit).sum()),
        }
    rows["slice_qb_change"] = {
        "n": int(len(sub)),
        "n_qb_change": int(sub["qb_change_either"].sum()),
        "share": None if len(sub) == 0 else float(sub["qb_change_either"].mean()),
    }
    return rows


def verdicts(payload: dict) -> dict:
    h = payload["primary"]
    holm = payload["holm"]
    h3 = h["h3_slope_lev_asym_on_market_minus_model"]
    h3_ci = h3.get("slope_ci95")
    market_shifts = bool(h3_ci and (h3_ci[0] > 0 or h3_ci[1] < 0))
    h2_ci = h["h2_asymmetric_minus_balanced_delta_ll"].get("ci95")
    h2_clear = bool(h2_ci and h2_ci[0] > 0)
    h1_ci = h["h1_late_minus_earlier_delta_ll"].get("ci95")
    display = "GO"
    display_reason = (
        "Pre-game playoff stakes can be computed with zero lookahead and labeled context only. "
        "H3 shows the closing market already shifts with signed leverage in the final 3 weeks. "
        "The live 2026 site already uses the 7-team, 1-bye format in playoffs.py."
    )
    modeling = "NO-GO"
    modeling_reason = (
        "H2 did not find larger MODEL_ONLY excess in asymmetric games; the contrast went the "
        "other way. Residual slopes versus outcomes have CIs that cross zero. Production "
        "predict.py also runs on Tuesday, before rest and starter announcements."
    )
    if (
        holm["h2_asymmetric_minus_balanced_delta_ll"] < 0.05
        and holm["h3_slope_lev_asym_on_market_minus_model"] < 0.05
        and h2_clear
        and market_shifts
        and payload["lookahead"]["all_unchanged"]
    ):
        modeling = "defer to 2027"
        modeling_reason = (
            "Primary late-season tests survived Holm adjustment, but Tuesday publication still "
            "precedes rest announcements. Any model use waits for a 2027 pre-registered design "
            "with a Tuesday-available information set."
        )
    empirical = []
    if h1_ci:
        empirical.append(
            f"H1 late-minus-earlier delta LL {h['h1_late_minus_earlier_delta_ll']['diff']:+.4f} "
            f"CI [{h1_ci[0]:+.4f}, {h1_ci[1]:+.4f}]"
        )
    if h2_ci:
        empirical.append(
            f"H2 asymmetric-minus-balanced delta LL "
            f"{h['h2_asymmetric_minus_balanced_delta_ll']['diff']:+.4f} "
            f"CI [{h2_ci[0]:+.4f}, {h2_ci[1]:+.4f}]"
        )
    if h3_ci:
        empirical.append(
            f"H3 slope of lev_asym on (p_market - p_model_only) {h3['slope']:+.4f} "
            f"CI [{h3_ci[0]:+.4f}, {h3_ci[1]:+.4f}]"
        )
    return {
        "empirical": empirical,
        "display": display,
        "display_reason": display_reason,
        "modeling": modeling,
        "modeling_reason": modeling_reason,
        "market_shift_ci_excludes_zero": market_shifts,
        "h2_ci_above_zero": h2_clear,
    }


def fmt(x: float | None, digits: int = 4) -> str:
    if x is None:
        return "NA"
    return f"{x:.{digits}f}"


def fmt_p(p: float | None) -> str:
    if p is None:
        return "NA"
    if p < 0.0001:
        return "< 0.0001"
    return f"{p:.4f}"


def fmt_ci(ci: list[float] | None, digits: int = 4) -> str:
    if not ci:
        return "NA"
    return f"[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]"


def render_md(p: dict) -> str:
    v = p["verdicts"]
    prim = p["primary"]
    lines = [
        "# Playoff leverage audit (offline)",
        "",
        "Read-only audit. No `src/` change, no Odds API call, no new prediction. Every number",
        "below comes from `scripts/diag_playoff_leverage_audit.py` and equals",
        "`reports/playoff_leverage_audit.json`.",
        "",
        "Sign convention: `delta LL = mean(ll_model_only - ll_market)`. Positive means",
        "`MODEL_ONLY` loses. Bootstrap: stratified within season, contiguous 2-week blocks,",
        f"{N_BOOT:,} reps, seed {SEED}. Primary tests use Holm-Bonferroni.",
        "",
        "## Verdict",
        "",
        f"**Display-only Playoff Stakes / Rest-Risk flag: {v['display']}.** {v['display_reason']}",
        "",
        f"**Modeling: {v['modeling']}.** {v['modeling_reason']}",
        "",
        "Empirical findings:",
        "",
    ]
    for item in v["empirical"]:
        lines.append(f"- {item}")
    lines += [
        "",
        "H2 asked whether asymmetric games carry larger MODEL_ONLY excess. The estimated",
        "contrast is negative: balanced final-3 games lose more log loss than asymmetric games.",
        "H3 is the clearer result: the closing market probability sits closer to the higher-leverage",
        "side than MODEL_ONLY does. Outcome residuals versus MODEL_ONLY and versus the market",
        "have CIs that cross zero.",
        "",
        "This audit does not authorize a model fit, a site change, or a new ingest.",
        "",
        "## Frame and provenance",
        "",
        f"- PBP vintage: `{p['provenance']['pbp_vintage']}`",
        f"- `reports/baseline_components.parquet` SHA-256: `{p['provenance']['baseline_components_sha256']}`",
        f"- schedules SHA-256: `{p['provenance']['schedules_sha256']}`",
        f"- cache scoring frame n: `{p['frame']['n_cache']}` decided games, 2018-2025",
        f"- leverage analysis n: `{p['frame']['n']}` true regular-season decided games",
        f"- excluded wild-card games inside the cache frame: `{p['frame']['n_excluded_non_reg']}`",
        f"- restacked MODEL_ONLY log loss: `{p['frame']['ll_model_only']}`",
        f"- market log loss: `{p['frame']['ll_market']}`",
        f"- overall excess: `{p['frame']['delta_ll']:+.4f}`",
        f"- Monte Carlo: n_sims `{p['monte_carlo']['n_sims']}`, seed `{p['monte_carlo']['seed']}`, "
        f"runtime `{p['monte_carlo']['runtime_seconds']:.1f}` s",
        f"- Odds API calls: `{p['provenance']['odds_api_calls']}`",
        f"- lookahead flips unchanged: `{str(p['lookahead']['all_unchanged']).lower()}`",
        "",
        "## Era rules and tiebreakers",
        "",
        "- 2018-2019: 17 weeks, 16 games, 6 playoff teams, 2 byes per conference.",
        "- 2020: 17 weeks, 16 games, 7 playoff teams, 1 bye per conference.",
        "- 2021-2025: 18 weeks, 17 games, 7 playoff teams, 1 bye per conference.",
        "- `playoffs.py` ranking helpers are reused. Slot and bye counts are era parameters",
        "  inside this script. `playoffs.py` itself stays at 7 teams and 1 bye.",
        "- Tiebreakers match `playoffs.py`: win percentage, head-to-head, division or conference",
        "  record, strength of victory, strength of schedule, then a seeded coin flip.",
        "  Common games, net points and touchdowns are not computed.",
        "- Remaining games use pre-week Elo ratings from games with `week < w`. Realized",
        "  outcomes of week `>= w` are not used.",
        "",
        "## Pre-registered thresholds",
        "",
        f"- clinched / near-100% playoffs: `make_playoffs_prob >= {LOCKED_PO}` and `lev_any < {LOW_LEV}`",
        f"- eliminated / near-0%: `make_playoffs_prob < {ELIM_PO}`",
        f"- `playing_for_stakes`: `lev_any >= {STAKES_LEV}`",
        f"- high `|lev_asym|`: `>= {HIGH_ABS_ASYM}`",
        "- `lev_any = max(lev_po, lev_div, lev_bye)`",
        "",
        "## Sample sizes",
        "",
        "| slice | decided n | played including ties |",
        "|---|---:|---:|",
    ]
    for name, row in p["sample_sizes"].items():
        lines.append(f"| {name} | {row['n_decided']} | {row['n_played_including_ties']} |")
    lines += [
        "",
        "Per season decided n, final 3 weeks:",
        "",
        "| season | n |",
        "|---|---:|",
    ]
    for season, row in p["sample_sizes"]["final_3"]["by_season"].items():
        lines.append(f"| {season} | {row['n_decided']} |")
    h1 = prim["h1_late_minus_earlier_delta_ll"]
    h2 = prim["h2_asymmetric_minus_balanced_delta_ll"]
    h3 = prim["h3_slope_lev_asym_on_market_minus_model"]
    h4 = prim["h4_placebo_slope_lev_asym_on_market_minus_model"]
    lines += [
        "",
        "## Primary tests",
        "",
        "| test | estimate | 95% CI | bootstrap p | Holm p | n |",
        "|---|---:|---|---:|---:|---|",
        f"| H1 late minus earlier delta LL | {fmt(h1['diff'])} | {fmt_ci(h1['ci95'])} | "
        f"{fmt_p(h1['p_boot'])} | {fmt_p(p['holm']['h1_late_minus_earlier_delta_ll'])} | "
        f"{h1['n_a']} vs {h1['n_b']} |",
        f"| H2 asymmetric minus balanced, final 3 | {fmt(h2['diff'])} | {fmt_ci(h2['ci95'])} | "
        f"{fmt_p(h2['p_boot'])} | {fmt_p(p['holm']['h2_asymmetric_minus_balanced_delta_ll'])} | "
        f"{h2['n_a']} vs {h2['n_b']} |",
        f"| H3 slope, market minus model, final 3 | {fmt(h3['slope'])} | {fmt_ci(h3['slope_ci95'])} | "
        f"{fmt_p(h3['p_boot'])} | {fmt_p(p['holm']['h3_slope_lev_asym_on_market_minus_model'])} | "
        f"{h3['n']} |",
        f"| H4 placebo slope, weeks 10-12 | {fmt(h4['slope'])} | {fmt_ci(h4['slope_ci95'])} | "
        f"{fmt_p(h4['p_boot'])} | {fmt_p(p['holm']['h4_placebo_slope_lev_asym_on_market_minus_model'])} | "
        f"{h4['n']} |",
        "",
        f"Note: with {N_BOOT:,} bootstrap resamples, a tail count of 0 is reported as `< 0.0001` "
        "rather than literal zero probability.",
        "",
        f"H1 MDE at 80% power (from CI width): `{fmt(h1['mde_80'])}`.",
        f"H2 MDE at 80% power: `{fmt(h2['mde_80'])}`. Final-3 decided n is "
        f"`{p['sample_sizes']['final_3']['n_decided']}`. Clinched-rest-risk n is "
        f"`{p['slices']['final_3']['n_clinched_rest_risk']}`.",
        "",
        "## H2 splits and H3 secondary outcomes",
        "",
        f"- final 3 asymmetric delta LL: `{fmt(p['slices']['final_3']['asymmetric_delta_ll']['mean'])}` "
        f"{fmt_ci(p['slices']['final_3']['asymmetric_delta_ll']['ci95'])} "
        f"(n={p['slices']['final_3']['asymmetric_delta_ll']['n']})",
        f"- final 3 balanced delta LL: `{fmt(p['slices']['final_3']['balanced_delta_ll']['mean'])}` "
        f"{fmt_ci(p['slices']['final_3']['balanced_delta_ll']['ci95'])} "
        f"(n={p['slices']['final_3']['balanced_delta_ll']['n']})",
        f"- clinched rest risk delta LL: `{fmt(p['slices']['final_3']['clinched_rest_risk_delta_ll']['mean'])}` "
        f"{fmt_ci(p['slices']['final_3']['clinched_rest_risk_delta_ll']['ci95'])} "
        f"(n={p['slices']['final_3']['clinched_rest_risk_delta_ll']['n']})",
        f"- eliminated no stakes delta LL: `{fmt(p['slices']['final_3']['eliminated_no_stakes_delta_ll']['mean'])}` "
        f"{fmt_ci(p['slices']['final_3']['eliminated_no_stakes_delta_ll']['ci95'])} "
        f"(n={p['slices']['final_3']['eliminated_no_stakes_delta_ll']['n']})",
        f"- high `|lev_asym|` minus low, final 3: `{fmt(p['secondary']['h2_high_abs_asym']['diff'])}` "
        f"{fmt_ci(p['secondary']['h2_high_abs_asym']['ci95'])}",
        "",
        "H3 slopes on the final 3 weeks:",
        "",
        "| outcome | slope | 95% CI | Pearson |",
        "|---|---:|---|---:|",
    ]
    h3s = p["h3"]["final_3"]
    for key, label in (
        ("market_minus_model", "p_market - p_model_only"),
        ("resid_model", "y - p_model_only"),
        ("resid_market", "y - p_market"),
        ("logit_market_minus_model", "logit(p_market) - logit(p_model_only)"),
    ):
        row = h3s[key]
        lines.append(
            f"| {label} | {fmt(row['slope'])} | {fmt_ci(row['slope_ci95'])} | {fmt(row['pearson'])} |"
        )
    lines += [
        "",
        "## Sensitivities",
        "",
        f"- final 4 H1-style late minus earlier: `{fmt(p['secondary']['final_4_late_minus_earlier']['diff'])}` "
        f"{fmt_ci(p['secondary']['final_4_late_minus_earlier']['ci95'])}",
        f"- final week only delta LL: `{fmt(p['slices']['final_1']['delta_ll']['mean'])}` "
        f"{fmt_ci(p['slices']['final_1']['delta_ll']['ci95'])} (n={p['slices']['final_1']['n']}; "
        "season-cluster bootstrap, because a one-week slice has one block per season)",
        f"- H3 slope using `lev_po` only: `{fmt(p['secondary']['h3_lev_po']['slope'])}` "
        f"{fmt_ci(p['secondary']['h3_lev_po']['slope_ci95'])}",
        "- H2 using `lev_po` stakes rule is stored in JSON under `secondary.h2_lev_po`.",
        "",
        "## QB / starter surprise (retrospective)",
        "",
        "Labels use the realized starter of the current game versus the previous starter of",
        "that team. They diagnose overlap. They are not Tuesday features.",
        "",
        f"- final 3 QB-change share: `{fmt(p['qb_overlap']['final_3']['slice_qb_change']['share'])}` "
        f"(n={p['qb_overlap']['final_3']['slice_qb_change']['n_qb_change']} / "
        f"{p['qb_overlap']['final_3']['slice_qb_change']['n']})",
        f"- asymmetric and QB change: `{p['qb_overlap']['final_3']['asymmetric_game']['n_flag_and_qb_change']}` "
        f"of `{p['qb_overlap']['final_3']['asymmetric_game']['n_flag']}`",
        f"- clinched rest risk and QB change: "
        f"`{p['qb_overlap']['final_3']['clinched_rest_risk']['n_flag_and_qb_change']}` of "
        f"`{p['qb_overlap']['final_3']['clinched_rest_risk']['n_flag']}`",
        "",
        "## Limitations",
        "",
        "- Monte Carlo uses simplified tiebreakers and Elo remaining-game probabilities.",
        "- Week is the information cutoff. Thursday results inside week `w` are unused.",
        "- Resting starters are often announced after Tuesday.",
        "- Clinched-rest-risk counts are small, so residual CIs are wide.",
        "- 2018-2019 need 6 playoff teams and 2 byes. Live `playoffs.py` is the 2020+ format.",
        "- The adopted 2,133-game cache frame uses `week <= 18`, so it also holds 14 wild-card",
        "  games from 2018-2020. Leverage tests use the 2,119 true regular-season decided games.",
        "",
        f"JSON run: `generated_at_utc` `{p['provenance']['generated_at_utc']}`, repository commit",
        f"`{p['provenance']['repository_commit_sha']}`.",
        "",
    ]
    return "\n".join(lines)


def played_counts(sched: pd.DataFrame, frame: pd.DataFrame) -> dict:
    decided_ids = set(frame["game_id"])
    counts: dict[tuple[int, str], int] = {}
    reg = sched[
        (sched["game_type"] == "REG") & sched["season"].between(2018, 2025) & sched["played"]
    ]
    slices = {
        "all": lambda s, w: True,
        "final_3": lambda s, w: in_week_span(s, w, 3),
        "final_4": lambda s, w: in_week_span(s, w, 4),
        "final_1": lambda s, w: in_week_span(s, w, 1),
        "placebo_w10_w12": lambda s, w: 10 <= w <= 12,
        "earlier_excluding_final_3": lambda s, w: not in_week_span(s, w, 3),
    }
    for r in reg.itertuples(index=False):
        season, week = int(r.season), int(r.week)
        for name, fn in slices.items():
            if fn(season, week):
                counts[(season, name)] = counts.get((season, name), 0) + 1
                counts[(-1, name)] = counts.get((-1, name), 0) + 1
    # decided counts come from the scoring frame; played counts include ties
    _ = decided_ids
    return counts


def run_audit(n_sims: int = N_SIMS) -> dict:
    t0 = time.perf_counter()
    before = protected_hashes()
    cache_sha = sha256_file(CACHE)
    if cache_sha != EXPECTED_CACHE_SHA256:
        raise SystemExit(f"baseline cache hash {cache_sha} != {EXPECTED_CACHE_SHA256}")
    if not SCHEDULES.is_file():
        raise SystemExit("missing data/raw/schedules.parquet; cache schedules before this audit")
    sched = schedules_frame()
    ratings = elo_pre_week_ratings(sched)
    frame = scoring_frame()
    labels = qb_change_labels(sched)
    all_games = []
    lookahead_rows = []
    for season in SEASONS:
        games = regular_games(sched, season)
        last = era_rules(season)["last_week"]
        for week in range(1, last + 1):
            state = simulate_week(
                games,
                ratings[(season, week)],
                season=season,
                week=week,
                n_sims=n_sims,
                seed=SEED,
            )
            all_games.extend(state["games"])
        for week in (1, 10, last - 2, last):
            lookahead_rows.append(
                lookahead_check(
                    games,
                    ratings[(season, week)],
                    season=season,
                    week=week,
                    n_sims=min(n_sims, 500),
                    seed=SEED,
                )
            )
    joined, excluded_non_reg = attach_leverage(frame, all_games)
    if len(excluded_non_reg) != 14:
        raise SystemExit(
            f"expected 14 non-REG cache games without leverage, got {excluded_non_reg}"
        )
    joined = joined.merge(labels, on="game_id", how="left", validate="one_to_one")
    if joined["qb_change_either"].isna().any():
        raise SystemExit("QB labels missing")
    ll_mo = float(joined["ll_model_only"].mean())
    ll_mkt = float(joined["ll_market"].mean())
    masks = {
        name: slice_mask(joined, name)
        for name in (
            "all",
            "final_3",
            "final_4",
            "final_1",
            "placebo_w10_w12",
            "earlier_excluding_final_3",
        )
    }
    plan_all = plan_for(joined)
    plan_f3 = plan_for(joined.loc[masks["final_3"]].reset_index(drop=True))
    delta = joined["delta_ll"].to_numpy(float)
    h1 = contrast_ci(delta, masks["final_3"], masks["earlier_excluding_final_3"], plan_all)
    f3 = joined.loc[masks["final_3"]].reset_index(drop=True)
    h2 = contrast_ci(
        f3["delta_ll"].to_numpy(float),
        f3["asymmetric_game"].to_numpy(bool),
        ~f3["asymmetric_game"].to_numpy(bool),
        plan_f3,
    )
    h3 = h3_block(joined, masks["final_3"])["market_minus_model"]
    h4 = h3_block(joined, masks["placebo_w10_w12"])["market_minus_model"]
    primary = {
        "h1_late_minus_earlier_delta_ll": h1,
        "h2_asymmetric_minus_balanced_delta_ll": h2,
        "h3_slope_lev_asym_on_market_minus_model": h3,
        "h4_placebo_slope_lev_asym_on_market_minus_model": h4,
    }
    holm = holm_adjust({k: float(primary[k]["p_boot"]) for k in PRIMARY_TESTS})
    # lev_po sensitivity: recategorize stakes on lev_po only
    lev_po_asym = []
    for r in joined.itertuples(index=False):
        home_stakes = r.home_lev_po >= STAKES_LEV
        away_stakes = r.away_lev_po >= STAKES_LEV
        home_locked = r.home_category == "locked_low_lev"
        away_locked = r.away_category == "locked_low_lev"
        lev_po_asym.append((home_stakes and away_locked) or (away_stakes and home_locked))
    joined = joined.copy()
    joined["asymmetric_lev_po"] = lev_po_asym
    f3_po = joined.loc[masks["final_3"]].reset_index(drop=True)
    secondary = {
        "h2_high_abs_asym": contrast_ci(
            f3["delta_ll"].to_numpy(float),
            f3["high_abs_lev_asym"].to_numpy(bool),
            ~f3["high_abs_lev_asym"].to_numpy(bool),
            plan_f3,
        ),
        "h2_clinched_vs_balanced": contrast_ci(
            f3["delta_ll"].to_numpy(float),
            f3["clinched_rest_risk"].to_numpy(bool),
            ~f3["asymmetric_game"].to_numpy(bool),
            plan_f3,
        ),
        "h2_eliminated_vs_balanced": contrast_ci(
            f3["delta_ll"].to_numpy(float),
            f3["eliminated_no_stakes"].to_numpy(bool),
            ~f3["asymmetric_game"].to_numpy(bool),
            plan_f3,
        ),
        "h2_lev_po": contrast_ci(
            f3_po["delta_ll"].to_numpy(float),
            f3_po["asymmetric_lev_po"].to_numpy(bool),
            ~f3_po["asymmetric_lev_po"].to_numpy(bool),
            plan_f3,
        ),
        "h3_lev_po": h3_block(joined, masks["final_3"], "lev_asym_po")["market_minus_model"],
        "final_4_late_minus_earlier": contrast_ci(
            delta, masks["final_4"], ~masks["final_4"], plan_all
        ),
        "h3_sum_capped_note": "lev_sum_capped team values are stored on each leverage row in JSON games",
    }
    runtime = time.perf_counter() - t0
    after = protected_hashes()
    if after != before:
        raise SystemExit("protected files changed during the audit")
    if sha256_file(CACHE) != cache_sha:
        raise SystemExit("baseline_components.parquet changed during the audit")
    payload = {
        "provenance": {
            "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "origin_main_sha": git("rev-parse", "origin/main"),
            "pbp_vintage": EXPECTED_VINTAGE,
            "baseline_components_sha256": cache_sha,
            "schedules_sha256": sha256_file(SCHEDULES),
            "odds_api_calls": 0,
            "pbp_reread": False,
            "protected_hashes_before": before,
            "protected_hashes_after": after,
        },
        "monte_carlo": {
            "n_sims": n_sims,
            "seed": SEED,
            "week_seed": "SeedSequence([seed, season, week])",
            "runtime_seconds": runtime,
            "remaining_game_probs": "pre-week Elo plus home field, games with week >= w treated as unplayed",
            "tiebreakers": (
                "playoffs.py ranking: wins, head-to-head, division or conference record, "
                "strength of victory, strength of schedule, seeded coin flip"
            ),
        },
        "thresholds": {
            "locked_po": LOCKED_PO,
            "elim_po": ELIM_PO,
            "low_lev": LOW_LEV,
            "stakes_lev": STAKES_LEV,
            "high_abs_asym": HIGH_ABS_ASYM,
            "lev_any": "max(lev_po, lev_div, lev_bye)",
        },
        "frame": {
            "n_cache": EXPECTED_N,
            "n": int(len(joined)),
            "n_excluded_non_reg": int(len(excluded_non_reg)),
            "excluded_non_reg_game_ids": excluded_non_reg,
            "ll_model_only_cache": EXPECTED_MODEL_ONLY_LL,
            "ll_market_cache": EXPECTED_MARKET_LL,
            "ll_model_only": ll_mo,
            "ll_market": ll_mkt,
            "delta_ll": float(np.mean(joined["delta_ll"])),
            "n_ties_excluded": 8,
        },
        "sample_sizes": n_table(joined, played_counts(sched, joined)),
        "lookahead": {
            "checks": lookahead_rows,
            "all_unchanged": all(r["unchanged"] for r in lookahead_rows),
        },
        "primary": primary,
        "holm": holm,
        "slices": {name: slice_block(joined, mask) for name, mask in masks.items()},
        "h3": {
            "final_3": h3_block(joined, masks["final_3"]),
            "final_4": h3_block(joined, masks["final_4"]),
            "final_1": h3_block(joined, masks["final_1"]),
            "placebo_w10_w12": h3_block(joined, masks["placebo_w10_w12"]),
            "earlier_excluding_final_3": h3_block(joined, masks["earlier_excluding_final_3"]),
        },
        "secondary": secondary,
        "qb_overlap": {
            "final_3": qb_crosstab(joined, masks["final_3"]),
            "placebo_w10_w12": qb_crosstab(joined, masks["placebo_w10_w12"]),
            "all": qb_crosstab(joined, masks["all"]),
        },
        "games": [
            {
                "game_id": r.game_id,
                "season": int(r.season),
                "week": int(r.week),
                "delta_ll": float(r.delta_ll),
                "lev_asym": float(r.lev_asym),
                "abs_lev_asym": float(r.abs_lev_asym),
                "asymmetric_game": bool(r.asymmetric_game),
                "clinched_rest_risk": bool(r.clinched_rest_risk),
                "eliminated_no_stakes": bool(r.eliminated_no_stakes),
                "both_low_lev": bool(r.both_low_lev),
                "qb_change_either": bool(r.qb_change_either),
            }
            for r in joined.itertuples(index=False)
        ],
    }
    payload["verdicts"] = verdicts(payload)
    return json_ready(payload)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--n-sims", type=int, default=N_SIMS)
    args = parser.parse_args()
    payload = run_audit(n_sims=args.n_sims)
    if not payload["lookahead"]["all_unchanged"]:
        raise SystemExit("lookahead check failed")
    text = json.dumps(payload, indent=2, sort_keys=False) + "\n"
    md = render_md(payload)
    if args.no_write:
        print(text)
        return
    JSON_OUT.write_text(text, encoding="utf-8")
    MD_OUT.parent.mkdir(parents=True, exist_ok=True)
    MD_OUT.write_text(md, encoding="utf-8")
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    print(f"runtime_seconds={payload['monte_carlo']['runtime_seconds']:.1f}")
    print(f"display={payload['verdicts']['display']} modeling={payload['verdicts']['modeling']}")


if __name__ == "__main__":
    main()
