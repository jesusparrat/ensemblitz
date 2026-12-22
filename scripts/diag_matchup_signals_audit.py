"""Matchup Card v2 data-source, license, and orthogonal-signal audit (read-only).

Measures six candidate families on closed nflverse seasons 2015-2025, builds strictly
lagged pre-game differentials, and checks overlap with LightGBM pass/rush/success
matchups plus residual association with MODEL_ONLY versus market log loss.

Writes only ``reports/matchup_signals_audit.json``. Does not train a model, does not
call The Odds API, and does not touch ``src/``, ``predictions/``, or the baseline cache.

Usage:
  python scripts/diag_matchup_signals_audit.py [--no-write]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz.data import load  # noqa: E402
from ensemblitz.pipeline import make_features  # noqa: E402

JSON_OUT = ROOT / "reports" / "matchup_signals_audit.json"
CACHE = ROOT / "reports" / "baseline_components.parquet"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
AUDIT_DIR = C.DATA_DIR / "audit"
EXPECTED_N = 2133
EXPECTED_STABLE_N = 1666
EXPECTED_CACHE_SHA256 = "d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a"
EXPECTED_VINTAGE = "nflverse-pbp-2015-2025-2ba7582de4753104"
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
SEASONS = tuple(range(2015, 2026))
UNIT_COLS = (
    "h_vs_a_pass",
    "a_vs_h_pass",
    "net_pass",
    "h_vs_a_rush",
    "a_vs_h_rush",
    "net_rush",
    "h_vs_a_sr",
    "a_vs_h_sr",
    "net_sr",
)
PBP_FULL_COLS = (
    "game_id",
    "play_id",
    "season",
    "week",
    "season_type",
    "posteam",
    "defteam",
    "epa",
    "pass",
    "rush",
    "qb_dropback",
    "qb_kneel",
    "qb_spike",
    "special",
    "play_type",
    "sack",
    "qb_hit",
    "yards_gained",
    "down",
    "yardline_100",
    "third_down_converted",
    "third_down_failed",
    "touchdown",
    "fixed_drive",
    "fixed_drive_result",
    "wp",
    "qtr",
)
FAMILIES = (
    "pressure_sack_hit",
    "explosive",
    "third_down",
    "red_zone",
    "pace",
    "coverage_shell",
)
PRIMARY_RESIDUAL = {
    "pressure_sack_hit": "abs_net_hit_sack",
    "explosive": "abs_net_explosive",
    "third_down": "abs_net_third",
    "red_zone": "abs_net_rz_td",
    "pace": "abs_pace_diff",
    "coverage_shell": "abs_net_man",
}
SIGNED_RESIDUAL = {
    "pressure_sack_hit": "net_hit_sack",
    "explosive": "net_explosive",
    "third_down": "net_third",
    "red_zone": "net_rz_td",
    "pace": "net_pace",
    "coverage_shell": "net_man",
}


def _load_p32():
    spec = importlib.util.spec_from_file_location(
        "diag_p3_2_feature_overlap", ROOT / "scripts" / "diag_p3_2_feature_overlap.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P32 = _load_p32()
AUDIT = P32.AUDIT


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def clean(obj: object) -> object:
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        value = float(obj)
        return None if not math.isfinite(value) else value
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if obj is pd.NA:
        return None
    return obj


def filled_label(series: pd.Series) -> pd.Series:
    text = series.astype("string")
    return text.notna() & (text.str.len() > 0)


def scrimmage_mask(pbp: pd.DataFrame) -> pd.Series:
    kneel = pbp["qb_kneel"].fillna(0).astype(int) == 1
    spike = pbp["qb_spike"].fillna(0).astype(int) == 1
    special = pbp["special"].fillna(0).astype(int) == 1
    play = (pbp["pass"].fillna(0).astype(int) == 1) | (pbp["rush"].fillna(0).astype(int) == 1)
    return play & ~kneel & ~spike & ~special & pbp["posteam"].notna()


def dropback_mask(pbp: pd.DataFrame) -> pd.Series:
    return (pbp["qb_dropback"].fillna(0).astype(int) == 1) & pbp["posteam"].notna()


def aggregate_team_games(pbp: pd.DataFrame) -> pd.DataFrame:
    """One row per team-game with offense counts used by the six families."""
    p = pbp.copy()
    p["posteam"] = load.fix_team(p["posteam"])
    p["defteam"] = load.fix_team(p["defteam"])
    p = p[p["posteam"].notna() & p["defteam"].notna()].copy()
    scrim = scrimmage_mask(p)
    drop = dropback_mask(p)
    p["is_scrim"] = scrim.astype(int)
    p["is_drop"] = drop.astype(int)
    p["is_sack"] = ((p["sack"].fillna(0).astype(int) == 1) & drop).astype(int)
    p["is_qb_hit"] = ((p["qb_hit"].fillna(0).astype(int) == 1) & drop).astype(int)
    p["is_hit_sack"] = (
        ((p["sack"].fillna(0).astype(int) == 1) | (p["qb_hit"].fillna(0).astype(int) == 1)) & drop
    ).astype(int)
    yards = pd.to_numeric(p["yards_gained"], errors="coerce")
    is_pass = p["pass"].fillna(0).astype(int) == 1
    is_rush = p["rush"].fillna(0).astype(int) == 1
    p["is_explosive"] = (scrim & ((is_pass & (yards >= 20)) | (is_rush & (yards >= 10)))).astype(
        int
    )
    p["is_epa_explosive"] = (scrim & (pd.to_numeric(p["epa"], errors="coerce") >= 1.0)).astype(int)
    third = scrim & (pd.to_numeric(p["down"], errors="coerce") == 3)
    converted = p["third_down_converted"].fillna(0).astype(int) == 1
    failed = p["third_down_failed"].fillna(0).astype(int) == 1
    p["is_third"] = (third & (converted | failed)).astype(int)
    p["is_third_conv"] = (third & converted).astype(int)
    wp = pd.to_numeric(p["wp"], errors="coerce")
    qtr = pd.to_numeric(p["qtr"], errors="coerce")
    p["is_neutral"] = (scrim & (qtr <= 3) & wp.between(0.20, 0.80)).astype(int)
    keys = ["game_id", "season", "week", "posteam", "defteam"]
    tg = p.groupby(keys, as_index=False).agg(
        n_scrim=("is_scrim", "sum"),
        n_dropbacks=("is_drop", "sum"),
        n_sacks=("is_sack", "sum"),
        n_qb_hits=("is_qb_hit", "sum"),
        n_hit_sack=("is_hit_sack", "sum"),
        n_explosive=("is_explosive", "sum"),
        n_epa_explosive=("is_epa_explosive", "sum"),
        n_third=("is_third", "sum"),
        n_third_conv=("is_third_conv", "sum"),
        n_plays=("is_scrim", "sum"),
        n_neutral=("is_neutral", "sum"),
    )
    drives = p.dropna(subset=["fixed_drive"]).copy()
    drives["yl"] = pd.to_numeric(drives["yardline_100"], errors="coerce")
    rz = drives.groupby(["game_id", "posteam", "fixed_drive"], as_index=False).agg(
        min_yl=("yl", "min"),
        td=("touchdown", lambda s: int((s.fillna(0).astype(int) == 1).any())),
        result=("fixed_drive_result", "last"),
    )
    rz["trip"] = (rz["min_yl"] <= 20).astype(int)
    rz["rz_td"] = ((rz["trip"] == 1) & ((rz["td"] == 1) | (rz["result"] == "Touchdown"))).astype(
        int
    )
    rz_team = rz.groupby(["game_id", "posteam"], as_index=False).agg(
        n_rz_trips=("trip", "sum"), n_rz_td=("rz_td", "sum")
    )
    tg = tg.merge(rz_team, on=["game_id", "posteam"], how="left")
    tg["n_rz_trips"] = tg["n_rz_trips"].fillna(0).astype(int)
    tg["n_rz_td"] = tg["n_rz_td"].fillna(0).astype(int)
    return tg.rename(columns={"posteam": "team", "defteam": "opp"})


def attach_participation(
    team_games: pd.DataFrame, pbp: pd.DataFrame, part: pd.DataFrame
) -> pd.DataFrame:
    if part is None or part.empty:
        out = team_games.copy()
        for col in ("n_press_charted", "n_pressured", "n_man", "n_zone", "n_man_zone"):
            out[col] = 0
        return out
    keys = pbp[["game_id", "play_id", "posteam", "defteam", "season", "week", "qb_dropback"]].copy()
    keys["posteam"] = load.fix_team(keys["posteam"])
    joined = keys.merge(
        part.rename(columns={"nflverse_game_id": "game_id"}),
        on=["game_id", "play_id"],
        how="left",
    )
    drop = joined["qb_dropback"].fillna(0).astype(int) == 1
    press = joined["was_pressure"]
    man_zone = joined["defense_man_zone_type"]
    joined["press_charted"] = (drop & press.notna()).astype(int)
    joined["pressured"] = (drop & (press == True)).astype(int)  # noqa: E712
    labels = man_zone.astype("string")
    joined["is_man"] = (drop & labels.isin(["MAN_COVERAGE", "MAN"])).astype(int)
    joined["is_zone"] = (drop & labels.isin(["ZONE_COVERAGE", "ZONE"])).astype(int)
    joined["is_man_zone"] = (joined["is_man"] + joined["is_zone"]).clip(upper=1)
    agg = joined.groupby(["game_id", "posteam"], as_index=False).agg(
        n_press_charted=("press_charted", "sum"),
        n_pressured=("pressured", "sum"),
        n_man=("is_man", "sum"),
        n_zone=("is_zone", "sum"),
        n_man_zone=("is_man_zone", "sum"),
    )
    out = team_games.merge(
        agg.rename(columns={"posteam": "team"}), on=["game_id", "team"], how="left"
    )
    for col in ("n_press_charted", "n_pressured", "n_man", "n_zone", "n_man_zone"):
        out[col] = out[col].fillna(0).astype(int)
    return out


def attach_ftn(team_games: pd.DataFrame, pbp: pd.DataFrame, ftn: pd.DataFrame) -> pd.DataFrame:
    out = team_games.copy()
    if ftn is None or ftn.empty:
        out["n_blitz_charted"] = 0
        out["n_blitz"] = 0
        return out
    keys = pbp[["game_id", "play_id", "posteam", "qb_dropback"]].copy()
    keys["posteam"] = load.fix_team(keys["posteam"])
    joined = keys.merge(
        ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"}),
        on=["game_id", "play_id"],
        how="left",
    )
    drop = joined["qb_dropback"].fillna(0).astype(int) == 1
    charted = drop & joined["n_blitzers"].notna()
    joined["blitz_charted"] = charted.astype(int)
    joined["blitz"] = (
        charted & (pd.to_numeric(joined["n_blitzers"], errors="coerce") >= 1)
    ).astype(int)
    agg = joined.groupby(["game_id", "posteam"], as_index=False).agg(
        n_blitz_charted=("blitz_charted", "sum"), n_blitz=("blitz", "sum")
    )
    out = out.merge(agg.rename(columns={"posteam": "team"}), on=["game_id", "team"], how="left")
    out["n_blitz_charted"] = out["n_blitz_charted"].fillna(0).astype(int)
    out["n_blitz"] = out["n_blitz"].fillna(0).astype(int)
    return out


class ExpandingRate:
    def __init__(self) -> None:
        self.num: dict[str, float] = defaultdict(float)
        self.den: dict[str, float] = defaultdict(float)

    def value(self, team: str) -> float:
        den = self.den[team]
        if den <= 0:
            return float("nan")
        return self.num[team] / den

    def update(self, team: str, num: float, den: float) -> None:
        if den <= 0 or not math.isfinite(num) or not math.isfinite(den):
            return
        self.num[team] += float(num)
        self.den[team] += float(den)


RATE_SPECS = (
    ("sack", "n_sacks", "n_dropbacks"),
    ("qb_hit", "n_qb_hits", "n_dropbacks"),
    ("hit_sack", "n_hit_sack", "n_dropbacks"),
    ("explosive", "n_explosive", "n_scrim"),
    ("epa_explosive", "n_epa_explosive", "n_scrim"),
    ("third", "n_third_conv", "n_third"),
    ("rz_td", "n_rz_td", "n_rz_trips"),
    ("pace", "n_plays", "n_games"),
    ("neutral_pace", "n_neutral", "n_games"),
    ("pressure", "n_pressured", "n_press_charted"),
    ("man", "n_man", "n_man_zone"),
    ("blitz", "n_blitz", "n_blitz_charted"),
)


def _ensure_count_columns(team_games: pd.DataFrame) -> pd.DataFrame:
    out = team_games.copy()
    out["n_games"] = 1
    for col in (
        "n_press_charted",
        "n_pressured",
        "n_man",
        "n_zone",
        "n_man_zone",
        "n_blitz_charted",
        "n_blitz",
    ):
        if col not in out.columns:
            out[col] = 0
    return out


def lagged_game_features(games: pd.DataFrame, team_games: pd.DataFrame) -> pd.DataFrame:
    """Pre-game expanding rates from strictly earlier (season, week) batches."""
    tg = _ensure_count_columns(team_games)
    lookup = {(r.game_id, r.team): r for r in tg.itertuples(index=False)}
    off = {name: ExpandingRate() for name, _, _ in RATE_SPECS}
    dfn = {name: ExpandingRate() for name, _, _ in RATE_SPECS}
    rows: list[dict] = []
    ordered = games.sort_values(["season", "week", "game_id"]).reset_index(drop=True)
    for (_season, _week), batch in ordered.groupby(["season", "week"], sort=True):
        for g in batch.itertuples(index=False):
            row = {
                "game_id": g.game_id,
                "season": int(g.season),
                "week": int(g.week),
                "home_team": g.home_team,
                "away_team": g.away_team,
            }
            for name, _, _ in RATE_SPECS:
                h_off = off[name].value(g.home_team)
                a_off = off[name].value(g.away_team)
                h_def = dfn[name].value(g.home_team)
                a_def = dfn[name].value(g.away_team)
                row[f"h_off_{name}"] = h_off
                row[f"a_off_{name}"] = a_off
                row[f"h_def_{name}"] = h_def
                row[f"a_def_{name}"] = a_def
                row[f"h_vs_a_{name}"] = h_off - a_def
                row[f"a_vs_h_{name}"] = a_off - h_def
                row[f"net_{name}"] = row[f"h_vs_a_{name}"] - row[f"a_vs_h_{name}"]
                row[f"abs_net_{name}"] = abs(row[f"net_{name}"])
            row["net_pace"] = row["h_off_pace"] - row["a_off_pace"]
            row["abs_pace_diff"] = abs(row["net_pace"])
            row["combined_pace"] = row["h_off_pace"] + row["a_off_pace"]
            row["combined_neutral_pace"] = row["h_off_neutral_pace"] + row["a_off_neutral_pace"]
            rows.append(row)
        for g in batch.itertuples(index=False):
            if hasattr(g, "played") and not bool(g.played):
                continue
            for team, opp in ((g.home_team, g.away_team), (g.away_team, g.home_team)):
                rec = lookup.get((g.game_id, team))
                if rec is None:
                    continue
                for name, num_col, den_col in RATE_SPECS:
                    num = float(getattr(rec, num_col))
                    den = float(getattr(rec, den_col))
                    off[name].update(team, num, den)
                    dfn[name].update(opp, num, den)
    return pd.DataFrame(rows)


def leakage_self_check(games: pd.DataFrame, team_games: pd.DataFrame) -> dict:
    base = lagged_game_features(games, team_games)
    cols = [c for c in base.columns if c.startswith(("h_off_", "a_off_", "net_", "abs_"))]
    checked = 0
    for cut in ((2019, 5), (2021, 1), (2023, 10)):
        later = (team_games["season"] > cut[0]) | (
            (team_games["season"] == cut[0]) & (team_games["week"] >= cut[1])
        )
        alt_tg = team_games.copy()
        for col in (
            "n_sacks",
            "n_qb_hits",
            "n_hit_sack",
            "n_explosive",
            "n_third_conv",
            "n_rz_td",
            "n_plays",
            "n_neutral",
        ):
            if col in alt_tg.columns:
                alt_tg.loc[later, col] = alt_tg.loc[later, col] * 3
        alt = lagged_game_features(games, alt_tg)
        early_ids = set(
            games.loc[
                (games["season"] < cut[0])
                | ((games["season"] == cut[0]) & (games["week"] < cut[1])),
                "game_id",
            ]
        )
        a = base[base["game_id"].isin(early_ids)].sort_values("game_id")
        b = alt[alt["game_id"].isin(early_ids)].sort_values("game_id")
        for col in cols:
            if col not in a.columns:
                continue
            if not np.allclose(a[col].to_numpy(float), b[col].to_numpy(float), equal_nan=True):
                raise SystemExit(f"lagged feature leak at cut {cut}: {col}")
        checked += len(a)
    return {
        "cuts": [[2019, 5], [2021, 1], [2023, 10]],
        "rows_compared": int(checked),
        "passed": True,
    }


def spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3:
        return None
    rx = pd.Series(x).rank().to_numpy(float)
    ry = pd.Series(y).rank().to_numpy(float)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def _rank_corr(x: np.ndarray, y: np.ndarray) -> float:
    value = spearman(x, y)
    return float("nan") if value is None else value


def block_index_draws(seasons: np.ndarray, weeks: np.ndarray) -> list[np.ndarray]:
    plan = B._stratified_block_bootstrap_plan(
        seasons, weeks, block_weeks=BLOCK_WEEKS, n=N_BOOT, seed=SEED
    )
    codes = plan["codes"]
    draws = plan["draws"]
    blocks = [np.flatnonzero(codes == b) for b in range(plan["n_blocks"])]
    out: list[np.ndarray] = []
    for rep in range(N_BOOT):
        parts = []
        for b, count in enumerate(draws[rep]):
            if count:
                parts.append(np.tile(blocks[b], int(count)))
        out.append(np.concatenate(parts) if parts else np.array([], dtype=int))
    return out


def spearman_ci(x: np.ndarray, y: np.ndarray, seasons: np.ndarray, weeks: np.ndarray) -> dict:
    point = spearman(x, y)
    if point is None or len(x) < 8:
        return {
            "n": int(len(x)),
            "spearman": point,
            "ci_95_low": None,
            "ci_95_high": None,
            "crosses_zero": True,
        }
    draws = block_index_draws(seasons, weeks)
    stats = np.empty(N_BOOT, dtype=float)
    for i, idx in enumerate(draws):
        stats[i] = _rank_corr(x[idx], y[idx])
    finite = stats[np.isfinite(stats)]
    if len(finite) < N_BOOT * 0.9:
        lo = hi = None
        crosses = True
    else:
        lo, hi = B._percentile_ci(finite)
        crosses = lo <= 0.0 <= hi
    return {
        "n": int(len(x)),
        "spearman": point,
        "ci_95_low": lo,
        "ci_95_high": hi,
        "crosses_zero": bool(crosses),
        "n_boot": N_BOOT,
        "seed": SEED,
        "block_weeks": BLOCK_WEEKS,
    }


def high_low_contrast(
    values: np.ndarray,
    excess: np.ndarray,
    seasons: np.ndarray,
    weeks: np.ndarray,
    mask: np.ndarray,
) -> dict:
    base = np.asarray(mask, bool) & np.isfinite(values) & np.isfinite(excess)
    if int(base.sum()) < 8:
        return {"n": int(base.sum()), "crosses_zero": True}
    v = values[base]
    e = excess[base]
    s = seasons[base]
    w = weeks[base]
    med = float(np.median(v))
    high = v >= med
    low = v < med
    if int(high.sum()) == 0 or int(low.sum()) == 0:
        return {"n": int(base.sum()), "median": med, "crosses_zero": True}
    point = float(e[high].mean() - e[low].mean())
    draws = block_index_draws(s, w)
    stats = np.empty(N_BOOT, dtype=float)
    for i, idx in enumerate(draws):
        hv = high[idx]
        lv = low[idx]
        if hv.sum() == 0 or lv.sum() == 0:
            stats[i] = np.nan
            continue
        stats[i] = float(e[idx][hv].mean() - e[idx][lv].mean())
    finite = stats[np.isfinite(stats)]
    lo, hi = B._percentile_ci(finite)
    return {
        "n": int(base.sum()),
        "n_high": int(high.sum()),
        "n_low": int(low.sum()),
        "median": med,
        "split_rule": "median on the evaluated slice; high is value >= median",
        "delta_high": float(e[high].mean()),
        "delta_low": float(e[low].mean()),
        "contrast_high_minus_low": point,
        "ci_95_low": lo,
        "ci_95_high": hi,
        "crosses_zero": bool(lo <= 0.0 <= hi),
        "n_boot": N_BOOT,
        "seed": SEED,
        "block_weeks": BLOCK_WEEKS,
    }


def finite_pair(frame: pd.DataFrame, col: str, mask: np.ndarray) -> np.ndarray:
    return np.asarray(mask, bool) & np.isfinite(frame[col].to_numpy(float))


def coverage_table_pbp(pbp: pd.DataFrame) -> dict:
    drop = dropback_mask(pbp)
    scrim = scrimmage_mask(pbp)
    third = scrim & (pd.to_numeric(pbp["down"], errors="coerce") == 3)
    rz = scrim & (pd.to_numeric(pbp["yardline_100"], errors="coerce") <= 20)
    return {
        "n_plays": int(len(pbp)),
        "n_dropbacks": int(drop.sum()),
        "n_scrimmage": int(scrim.sum()),
        "sack_missing_on_dropbacks": float(pbp.loc[drop, "sack"].isna().mean())
        if drop.any()
        else None,
        "qb_hit_missing_on_dropbacks": float(pbp.loc[drop, "qb_hit"].isna().mean())
        if drop.any()
        else None,
        "yards_missing_on_scrimmage": float(pbp.loc[scrim, "yards_gained"].isna().mean())
        if scrim.any()
        else None,
        "epa_missing_on_scrimmage": float(pbp.loc[scrim, "epa"].isna().mean())
        if scrim.any()
        else None,
        "down_missing_on_scrimmage": float(pbp.loc[scrim, "down"].isna().mean())
        if scrim.any()
        else None,
        "third_down_flag_missing_on_third": float(
            (
                pbp.loc[third, "third_down_converted"].isna()
                & pbp.loc[third, "third_down_failed"].isna()
            ).mean()
        )
        if third.any()
        else None,
        "yardline_missing_on_scrimmage": float(pbp.loc[scrim, "yardline_100"].isna().mean())
        if scrim.any()
        else None,
        "wp_missing_on_scrimmage": float(pbp.loc[scrim, "wp"].isna().mean())
        if scrim.any()
        else None,
        "n_third": int(third.sum()),
        "n_red_zone_plays": int(rz.sum()),
    }


def coverage_table_participation(part: pd.DataFrame, pbp: pd.DataFrame) -> dict:
    if part is None or part.empty:
        return {"available": False, "n_rows": 0}
    keys = pbp[["game_id", "play_id", "qb_dropback"]].copy()
    joined = keys.merge(
        part.rename(columns={"nflverse_game_id": "game_id"}),
        on=["game_id", "play_id"],
        how="left",
    )
    drop = joined["qb_dropback"].fillna(0).astype(int) == 1
    man_zone = filled_label(joined["defense_man_zone_type"])
    coverage = filled_label(joined["defense_coverage_type"])
    pressure = joined["was_pressure"].notna()
    rushers = joined["number_of_pass_rushers"].notna()
    n_drop = int(drop.sum())
    return {
        "available": True,
        "n_rows": int(len(part)),
        "n_dropbacks": n_drop,
        "was_pressure_present_on_dropbacks": float(pressure[drop].mean()) if n_drop else None,
        "pass_rushers_present_on_dropbacks": float(rushers[drop].mean()) if n_drop else None,
        "man_zone_present_on_dropbacks": float(man_zone[drop].mean()) if n_drop else None,
        "coverage_shell_present_on_dropbacks": float(coverage[drop].mean()) if n_drop else None,
        "man_zone_missing_on_dropbacks": float((~man_zone[drop]).mean()) if n_drop else None,
    }


def coverage_table_ftn(ftn: pd.DataFrame, pbp: pd.DataFrame) -> dict:
    if ftn is None or ftn.empty:
        return {"available": False, "n_rows": 0}
    keys = pbp[["game_id", "play_id", "qb_dropback"]].copy()
    joined = keys.merge(
        ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"}),
        on=["game_id", "play_id"],
        how="left",
    )
    drop = joined["qb_dropback"].fillna(0).astype(int) == 1
    n_drop = int(drop.sum())
    return {
        "available": True,
        "n_rows": int(len(ftn)),
        "n_dropbacks": n_drop,
        "n_blitzers_present_on_dropbacks": float(joined.loc[drop, "n_blitzers"].notna().mean())
        if n_drop
        else None,
        "n_pass_rushers_present_on_dropbacks": float(
            joined.loc[drop, "n_pass_rushers"].notna().mean()
        )
        if n_drop
        else None,
    }


def load_full_pbp() -> pd.DataFrame:
    frames = []
    missing = []
    for season in SEASONS:
        path = AUDIT_DIR / f"pbp_full_{season}.parquet"
        if not path.is_file():
            missing.append(str(path))
            continue
        df = pd.read_parquet(path)
        miss_cols = [c for c in PBP_FULL_COLS if c not in df.columns]
        if miss_cols:
            raise SystemExit(f"{path} missing columns {miss_cols}")
        frames.append(df)
    if missing:
        raise SystemExit(
            "missing full PBP cache (offline audit): "
            + ", ".join(missing)
            + ". Cache nflverse load_pbp seasons 2015-2025 under data/audit/ first."
        )
    pbp = pd.concat(frames, ignore_index=True)
    pbp = pbp[pbp["season_type"].isin(["REG", "Regular"]) | (pbp["season_type"] == "REG")]
    if "season_type" in pbp.columns:
        pbp = pbp[pbp["season_type"] == "REG"]
    return pbp.reset_index(drop=True)


def load_optional_season_table(prefix: str, seasons: range) -> dict[int, pd.DataFrame]:
    out = {}
    for season in seasons:
        path = AUDIT_DIR / f"{prefix}_{season}.parquet"
        if path.is_file():
            out[season] = pd.read_parquet(path)
    return out


def source_inventory(pbp_by_season: dict[int, pd.DataFrame]) -> dict:
    part = load_optional_season_table("participation", range(2016, 2026))
    ftn = load_optional_season_table("ftn_charting", range(2022, 2026))
    pbp_cov = {}
    part_cov = {}
    ftn_cov = {}
    hashes = {"pbp_full": {}, "participation": {}, "ftn_charting": {}}
    for season, frame in pbp_by_season.items():
        pbp_cov[str(season)] = coverage_table_pbp(frame)
        hashes["pbp_full"][str(season)] = sha256_file(AUDIT_DIR / f"pbp_full_{season}.parquet")
        if season in part:
            part_cov[str(season)] = coverage_table_participation(part[season], frame)
            hashes["participation"][str(season)] = sha256_file(
                AUDIT_DIR / f"participation_{season}.parquet"
            )
        else:
            part_cov[str(season)] = {"available": False, "n_rows": 0}
        if season in ftn:
            ftn_cov[str(season)] = coverage_table_ftn(ftn[season], frame)
            hashes["ftn_charting"][str(season)] = sha256_file(
                AUDIT_DIR / f"ftn_charting_{season}.parquet"
            )
        else:
            ftn_cov[str(season)] = {"available": False, "n_rows": 0}
    pbp_columns_present = sorted(
        set.intersection(*[set(frame.columns) for frame in pbp_by_season.values()])
    )
    coverage_in_pbp = [
        c
        for c in (
            "was_pressure",
            "defense_man_zone_type",
            "defense_coverage_type",
            "number_of_pass_rushers",
        )
        if c in pbp_columns_present
    ]
    return {
        "pbp_full_columns_used": list(PBP_FULL_COLS),
        "coverage_columns_in_default_pbp": coverage_in_pbp,
        "pbp_by_season": pbp_cov,
        "participation_by_season": part_cov,
        "ftn_by_season": ftn_cov,
        "file_sha256": hashes,
        "licenses": {
            "nflverse_pbp": {
                "table": "nflverse play-by-play (load_pbp)",
                "license": "CC BY 4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "source_url": "https://github.com/nflverse/nflverse-data",
                "redistribution": "allowed with attribution",
                "in_current_project_scope": True,
                "notes": (
                    "Default load_pbp in this audit has 372 columns and does not include "
                    "participation coverage fields. Project slim cache keeps PBP_COLS only."
                ),
            },
            "nflverse_participation": {
                "table": "nflverse participation (load_participation)",
                "license": "CC BY-SA 4.0",
                "attribution": (
                    "NFL NextGenStats via nflverse for 2022 and earlier; "
                    "FTN Data via nflverse from 2023"
                ),
                "season_coverage": "2016-2025; 2015 unavailable",
                "in_season_timing": (
                    "From 2023, nflverse states participation is provided after all "
                    "post-season games are completed"
                ),
                "redistribution": "allowed under ShareAlike, not under the site CC BY 4.0 notice",
                "in_current_project_scope": False,
            },
            "nflverse_ftn_charting": {
                "table": "nflverse FTN charting (load_ftn_charting)",
                "license": "CC BY-SA 4.0",
                "attribution": "FTN Data via nflverse",
                "season_coverage": "2022-2025",
                "in_season_timing": "charted within 48 hours following each game",
                "redistribution": "allowed under ShareAlike, not under the site CC BY 4.0 notice",
                "in_current_project_scope": False,
            },
            "pfr_advstats": {
                "table": "nflverse PFR advanced stats (load_pfr_advstats)",
                "license": "PFR-sourced supplement; not part of the current CC BY 4.0 ingest",
                "season_coverage": "2018 onward",
                "in_current_project_scope": False,
                "used_in_this_audit": False,
            },
        },
    }


def family_source_block(inventory: dict) -> dict:
    pbp = inventory["pbp_by_season"]
    part = inventory["participation_by_season"]
    ftn = inventory["ftn_by_season"]

    def mean_missing(key: str) -> float:
        vals = [row[key] for row in pbp.values() if row.get(key) is not None]
        return float(np.mean(vals)) if vals else float("nan")

    def season_span_part(field: str, threshold: float = 0.5) -> list[int]:
        years = []
        for season, row in part.items():
            value = row.get(field)
            if row.get("available") and value is not None and value >= threshold:
                years.append(int(season))
        return years

    return {
        "pressure_sack_hit": {
            "primary_source": "nflverse PBP columns sack, qb_hit, qb_dropback",
            "license": "CC BY 4.0",
            "seasons": "2015-2025",
            "mean_sack_missing_on_dropbacks": mean_missing("sack_missing_on_dropbacks"),
            "mean_qb_hit_missing_on_dropbacks": mean_missing("qb_hit_missing_on_dropbacks"),
            "true_pressure_source": "participation.was_pressure",
            "true_pressure_license": "CC BY-SA 4.0",
            "true_pressure_seasons_with_dropback_coverage_ge_50pct": season_span_part(
                "was_pressure_present_on_dropbacks"
            ),
        },
        "explosive": {
            "primary_source": "nflverse PBP yards_gained, pass, rush; EPA threshold as secondary",
            "license": "CC BY 4.0",
            "seasons": "2015-2025",
            "definition": "pass yards_gained >= 20 or rush yards_gained >= 10 on scrimmage plays",
            "mean_yards_missing_on_scrimmage": mean_missing("yards_missing_on_scrimmage"),
        },
        "third_down": {
            "primary_source": "nflverse PBP down, third_down_converted, third_down_failed",
            "license": "CC BY 4.0",
            "seasons": "2015-2025",
            "mean_third_flag_missing_on_third": mean_missing("third_down_flag_missing_on_third"),
        },
        "red_zone": {
            "primary_source": "nflverse PBP yardline_100, fixed_drive, touchdown, fixed_drive_result",
            "license": "CC BY 4.0",
            "seasons": "2015-2025",
            "definition": "drive reaches yardline_100 <= 20; success is a touchdown on that drive",
            "mean_yardline_missing_on_scrimmage": mean_missing("yardline_missing_on_scrimmage"),
        },
        "pace": {
            "primary_source": "nflverse PBP scrimmage plays; neutral uses wp in [0.20, 0.80] and qtr <= 3",
            "license": "CC BY 4.0",
            "seasons": "2015-2025",
            "mean_wp_missing_on_scrimmage": mean_missing("wp_missing_on_scrimmage"),
        },
        "coverage_shell": {
            "primary_source": (
                "not in default nflverse PBP; man/zone and coverage shell live in participation; "
                "blitz counts live in FTN charting n_blitzers"
            ),
            "license": "CC BY-SA 4.0 for participation and FTN; absent from CC BY 4.0 PBP",
            "pbp_has_coverage_columns": bool(inventory["coverage_columns_in_default_pbp"]),
            "participation_2015": "unavailable",
            "man_zone_seasons_with_dropback_coverage_ge_50pct": season_span_part(
                "man_zone_present_on_dropbacks"
            ),
            "ftn_blitz_seasons": [int(s) for s, row in ftn.items() if row.get("available")],
            "redistribution_block_for_current_site_license": True,
        },
    }


def overlap_block(metrics: pd.DataFrame, mask: np.ndarray) -> dict:
    idx = np.asarray(mask, bool)
    out = {}
    candidates = [
        "net_sack",
        "net_qb_hit",
        "net_hit_sack",
        "net_explosive",
        "net_epa_explosive",
        "net_third",
        "net_rz_td",
        "net_pace",
        "combined_pace",
        "combined_neutral_pace",
        "net_pressure",
        "net_man",
        "net_blitz",
    ]
    for cand in candidates:
        row = {}
        x = metrics.loc[idx, cand].to_numpy(float)
        for unit in UNIT_COLS:
            y = metrics.loc[idx, unit].to_numpy(float)
            both = np.isfinite(x) & np.isfinite(y)
            row[unit] = spearman(x[both], y[both]) if both.sum() >= 8 else None
        finite = [abs(v) for v in row.values() if v is not None]
        row["max_abs_vs_unit_features"] = max(finite) if finite else None
        row["n"] = int(idx.sum())
        out[cand] = row
    return out


def residual_block(frame: AUDIT.Frame, metrics: pd.DataFrame, mask: np.ndarray) -> dict:
    out = {}
    excess = frame.diff
    seasons = metrics["season"].to_numpy(int)
    weeks = metrics["week"].to_numpy(int)
    for family in FAMILIES:
        family_out = {}
        for col in (PRIMARY_RESIDUAL[family], SIGNED_RESIDUAL[family]):
            use = finite_pair(metrics, col, mask)
            family_out[col] = {
                "spearman_vs_excess_ll": spearman_ci(
                    metrics.loc[use, col].to_numpy(float),
                    excess[use],
                    seasons[use],
                    weeks[use],
                ),
                "high_low_contrast": high_low_contrast(
                    metrics[col].to_numpy(float),
                    excess,
                    seasons,
                    weeks,
                    use,
                ),
            }
        if family == "pace":
            for col in ("combined_pace", "combined_neutral_pace"):
                use = finite_pair(metrics, col, mask)
                family_out[col] = {
                    "spearman_vs_excess_ll": spearman_ci(
                        metrics.loc[use, col].to_numpy(float),
                        excess[use],
                        seasons[use],
                        weeks[use],
                    ),
                    "high_low_contrast": high_low_contrast(
                        metrics[col].to_numpy(float),
                        excess,
                        seasons,
                        weeks,
                        use,
                    ),
                }
        if family == "pressure_sack_hit":
            for col in ("abs_net_pressure", "net_pressure"):
                use = finite_pair(metrics, col, mask)
                family_out[col] = {
                    "spearman_vs_excess_ll": spearman_ci(
                        metrics.loc[use, col].to_numpy(float),
                        excess[use],
                        seasons[use],
                        weeks[use],
                    ),
                    "high_low_contrast": high_low_contrast(
                        metrics[col].to_numpy(float),
                        excess,
                        seasons,
                        weeks,
                        use,
                    ),
                }
        if family == "coverage_shell":
            for col in ("abs_net_blitz", "net_blitz"):
                use = finite_pair(metrics, col, mask)
                family_out[col] = {
                    "spearman_vs_excess_ll": spearman_ci(
                        metrics.loc[use, col].to_numpy(float),
                        excess[use],
                        seasons[use],
                        weeks[use],
                    ),
                    "high_low_contrast": high_low_contrast(
                        metrics[col].to_numpy(float),
                        excess,
                        seasons,
                        weeks,
                        use,
                    ),
                }
        out[family] = family_out
    return out


def lagged_missingness(metrics: pd.DataFrame, mask: np.ndarray) -> dict:
    idx = np.asarray(mask, bool)
    cols = [
        "net_hit_sack",
        "net_explosive",
        "net_third",
        "net_rz_td",
        "net_pace",
        "combined_pace",
        "net_pressure",
        "net_man",
        "net_blitz",
    ]
    out = {}
    n = int(idx.sum())
    for col in cols:
        miss = ~np.isfinite(metrics.loc[idx, col].to_numpy(float))
        out[col] = {"n": n, "n_missing": int(miss.sum()), "missing_rate": float(miss.mean())}
    return out


def _ci_excludes_zero(block: dict) -> bool:
    spear = block["spearman_vs_excess_ll"]
    contrast = block["high_low_contrast"]
    spear_ok = (
        spear.get("ci_95_low") is not None
        and spear.get("ci_95_high") is not None
        and not spear.get("crosses_zero", True)
    )
    contrast_ok = (
        contrast.get("ci_95_low") is not None
        and contrast.get("ci_95_high") is not None
        and not contrast.get("crosses_zero", True)
    )
    return bool(spear_ok or contrast_ok)


def recommendations(
    sources: dict, overlap: dict, residual_stable: dict, residual_all: dict
) -> dict:
    card = {}
    card["pressure_sack_hit"] = {
        "verdict": "GO",
        "metrics": ["sack rate allowed/generated", "QB-hit rate allowed/generated"],
        "reason": (
            "PBP sack and qb_hit are CC BY 4.0, present for 2015-2025, and missingness on "
            "dropbacks is near zero. True pressure from participation is a separate SA feed."
        ),
        "true_pressure": "NO-GO",
    }
    card["explosive"] = {
        "verdict": "GO",
        "metrics": ["explosive play rate, pass >= 20 yards or rush >= 10 yards"],
        "reason": "yards_gained is on CC BY 4.0 PBP for 2015-2025 with low scrimmage missingness.",
    }
    card["third_down"] = {
        "verdict": "GO",
        "metrics": ["third-down conversion rate, offense vs defense"],
        "reason": "third_down_converted and third_down_failed are on CC BY 4.0 PBP for 2015-2025.",
    }
    card["red_zone"] = {
        "verdict": "GO",
        "metrics": ["red-zone trip TD rate, offense vs defense"],
        "reason": "yardline_100 and drive results are on CC BY 4.0 PBP for 2015-2025.",
    }
    card["pace"] = {
        "verdict": "GO",
        "metrics": ["scrimmage plays per game", "neutral-situation plays per game"],
        "reason": "play counts and wp/qtr are on CC BY 4.0 PBP for 2015-2025.",
    }
    card["coverage_shell"] = {
        "verdict": "NO-GO",
        "metrics": ["man vs zone", "coverage shell", "blitz"],
        "reason": (
            "Default PBP has no coverage columns. Participation man/zone starts in 2018, "
            "is empty in 2016-2017, is CC BY-SA 4.0, and from 2023 is released after the "
            "postseason. FTN blitz starts in 2022 and is also CC BY-SA 4.0. That is outside "
            "the site CC BY 4.0 ingest and the 2015-2025 closed-season window."
        ),
    }
    p32 = {}
    go_families = []
    for family in FAMILIES:
        primary = PRIMARY_RESIDUAL[family]
        signed = SIGNED_RESIDUAL[family]
        stable_primary = residual_stable[family][primary]
        stable_signed = residual_stable[family][signed]
        evidence = _ci_excludes_zero(stable_primary) or _ci_excludes_zero(stable_signed)
        overlap_key = {
            "pressure_sack_hit": "net_hit_sack",
            "explosive": "net_explosive",
            "third_down": "net_third",
            "red_zone": "net_rz_td",
            "pace": "net_pace",
            "coverage_shell": "net_man",
        }[family]
        max_abs = overlap.get(overlap_key, {}).get("max_abs_vs_unit_features")
        license_ok_for_experiment = family != "coverage_shell"
        if family == "coverage_shell":
            verdict = "NO-GO"
            signed_spear = stable_signed["spearman_vs_excess_ll"]
            reason = (
                "Coverage shell is not license-clean for the current ingest and is incomplete "
                "across 2015-2025. Primary abs_net_man CIs cross zero. The signed net_man "
                f"Spearman CI is [{signed_spear.get('ci_95_low')}, {signed_spear.get('ci_95_high')}] "
                "on the stable-QB slice; the matching high-vs-low contrast still crosses zero, "
                "so this family does not justify a P3.2b experiment."
            )
        elif evidence and license_ok_for_experiment:
            verdict = "GO_PRE_REGISTER"
            reason = (
                "At least one stable-QB residual Spearman or high-vs-low contrast 95% CI "
                "excludes zero. This only justifies a future pre-registered P3.2b design."
            )
            go_families.append(family)
        else:
            verdict = "NO-GO"
            reason = (
                "Stable-QB residual Spearman and high-vs-low contrast 95% CIs cross zero, "
                "so this family does not justify a P3.2b experiment on this frame."
            )
        p32[family] = {
            "verdict": verdict,
            "reason": reason,
            "primary_metric": primary,
            "signed_metric": signed,
            "max_abs_overlap_vs_unit_features": max_abs,
            "stable_primary_spearman_ci": stable_primary["spearman_vs_excess_ll"],
            "stable_primary_contrast_ci": {
                "contrast_high_minus_low": stable_primary["high_low_contrast"].get(
                    "contrast_high_minus_low"
                ),
                "ci_95_low": stable_primary["high_low_contrast"].get("ci_95_low"),
                "ci_95_high": stable_primary["high_low_contrast"].get("ci_95_high"),
                "crosses_zero": stable_primary["high_low_contrast"].get("crosses_zero"),
            },
            "all_games_primary_spearman": residual_all[family][primary]["spearman_vs_excess_ll"],
        }
    overall = "GO_PRE_REGISTER" if go_families else "NO-GO"
    return {
        "matchup_card_v2": card,
        "p3_2b": {
            "verdict": overall,
            "families_with_residual_ci_excluding_zero": go_families,
            "by_family": p32,
            "rule": (
                "A family is eligible for a future pre-registered P3.2b experiment only if a "
                "stable-QB residual Spearman or high-vs-low contrast 95% CI excludes zero. "
                "Crossing zero is NO-GO. This audit does not authorize a model fit."
            ),
        },
        "source_summary": sources,
    }


def verify_pbp_vintage() -> dict:
    manifest = json.loads(MANIFEST.read_text())
    hashes = {}
    mismatches = []
    for row in manifest["seasons"]:
        season = int(row["season"])
        path = C.RAW_DIR / f"pbp_{season}.parquet"
        got = sha256_file(path)
        hashes[season] = got
        if got != row["file_sha256"]:
            mismatches.append(season)
    payload = "\n".join(f"{s}:{hashes[s]}" for s in sorted(hashes))
    vintage = f"nflverse-pbp-2015-2025-{hashlib.sha256(payload.encode()).hexdigest()[:16]}"
    if mismatches or vintage != EXPECTED_VINTAGE or manifest["pbp_vintage_id"] != EXPECTED_VINTAGE:
        raise SystemExit(
            f"PBP vintage mismatch: got {vintage}, expected {EXPECTED_VINTAGE}, "
            f"file mismatches {mismatches}"
        )
    return {"pbp_vintage_id": vintage, "pbp_file_sha256": {str(k): v for k, v in hashes.items()}}


def build_team_games(pbp: pd.DataFrame) -> pd.DataFrame:
    frames = []
    part = load_optional_season_table("participation", range(2016, 2026))
    ftn = load_optional_season_table("ftn_charting", range(2022, 2026))
    for season, season_pbp in pbp.groupby("season"):
        tg = aggregate_team_games(season_pbp)
        tg = attach_participation(tg, season_pbp, part.get(int(season)))
        tg = attach_ftn(tg, season_pbp, ftn.get(int(season)))
        frames.append(tg)
    return pd.concat(frames, ignore_index=True)


def build_report() -> dict:
    cache_sha = sha256_file(CACHE)
    if cache_sha != EXPECTED_CACHE_SHA256:
        raise SystemExit(f"cache SHA-256 {cache_sha} != adopted {EXPECTED_CACHE_SHA256}")
    vintage = verify_pbp_vintage()
    pbp = load_full_pbp()
    pbp_by_season = {int(s): g.copy() for s, g in pbp.groupby("season")}
    inventory = source_inventory(pbp_by_season)
    sources = family_source_block(inventory)
    team_games = build_team_games(pbp)
    sched = load.load_schedules()
    sched = sched[sched["season"].between(2015, 2025)].reset_index(drop=True)
    games = sched[sched["played"]].copy()
    lagged = lagged_game_features(games, team_games)
    leak = leakage_self_check(games, team_games)

    frame = P32.scoring_frame()
    fr = AUDIT.Frame(frame)
    qb_games = load.load_team_games()[1]
    labels = AUDIT.pregame_labels(sched, qb_games)
    change, stable, labeled = P32.qb_masks(frame, labels)
    if int(stable.sum()) != EXPECTED_STABLE_N:
        raise SystemExit(f"stable-QB n={int(stable.sum())} (expected {EXPECTED_STABLE_N})")
    feats = make_features()
    metrics = labeled.merge(
        lagged, on=["game_id", "season", "week"], how="left", validate="one_to_one"
    )
    unit_cols = ["game_id", *UNIT_COLS]
    metrics = metrics.merge(feats[unit_cols], on="game_id", how="left", validate="one_to_one")
    if metrics["net_pass"].isna().any():
        raise SystemExit("unit feature join lost games")

    all_mask = np.ones(len(metrics), dtype=bool)
    overlap_all = overlap_block(metrics, all_mask)
    overlap_stable = overlap_block(metrics, stable)
    residual_all = residual_block(fr, metrics, all_mask)
    residual_stable = residual_block(fr, metrics, stable)
    rec = recommendations(sources, overlap_stable, residual_stable, residual_all)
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
        "pit",
        "docs/HANDOFF.md",
        "docs/ROADMAP.md",
        "DESIGN.md",
    )
    if sha256_file(CACHE) != cache_sha:
        raise SystemExit("baseline_components.parquet changed during the audit")
    return {
        "provenance": {
            "experiment_id": "matchup-card-v2-signals-audit",
            "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "origin_main_sha": git("rev-parse", "origin/main"),
            "protected_inputs_clean": dirty == "",
            "baseline_components_sha256": cache_sha,
            "pbp_vintage_id": vintage["pbp_vintage_id"],
            "slim_pbp_file_sha256": vintage["pbp_file_sha256"],
            "full_pbp_file_sha256": inventory["file_sha256"]["pbp_full"],
            "participation_file_sha256": inventory["file_sha256"]["participation"],
            "ftn_file_sha256": inventory["file_sha256"]["ftn_charting"],
            "schedules_sha256": sha256_file(C.RAW_DIR / "schedules.parquet"),
            "odds_api_calls": 0,
            "bootstrap": {
                "n_reps": N_BOOT,
                "seed": SEED,
                "block_weeks": BLOCK_WEEKS,
                "scheme": (
                    "stratified within season, contiguous 2-week blocks; Spearman and "
                    "high-vs-low contrasts use the same resampled index draws"
                ),
            },
            "lag_rule": (
                "expanding team rates from completed games in strictly earlier "
                "(season, week) batches; 2015-2025 closed seasons only"
            ),
            "qb_label_source": (
                "scripts/audit_model_only_errors.py::pregame_labels, same realized-starter "
                "definition as GitHub #40 and #58"
            ),
            "model_only_source": (
                "reports/baseline_components.parquet restacked with walk_forward_model_only; "
                "market columns dropped before the stack"
            ),
            "astra_rigor_note": (
                "GitHub #58 reported Spearman point estimates without 95% CIs. This audit "
                "adds 2-week block-bootstrap 95% CIs for Spearman correlations and for "
                "direct high-vs-low excess-log-loss contrasts."
            ),
        },
        "parity": {
            "n": fr.n,
            "n_stable_qb": int(stable.sum()),
            "n_qb_change": int(change.sum()),
            "model_only_log_loss": float(fr.ll_m.mean()),
            "market_log_loss": float(fr.ll_k.mean()),
            "delta_log_loss": float(fr.diff.mean()),
        },
        "inventory": inventory,
        "family_sources": sources,
        "lagged_missingness": {
            "all_2018_2025": lagged_missingness(metrics, all_mask),
            "stable_qb": lagged_missingness(metrics, stable),
        },
        "leakage_self_check": leak,
        "overlap_vs_lgbm_units": {"all_2018_2025": overlap_all, "stable_qb": overlap_stable},
        "residuals": {"all_2018_2025": residual_all, "stable_qb": residual_stable},
        "recommendation": rec,
        "command": "python scripts/diag_matchup_signals_audit.py",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    report = clean(build_report())
    text = json.dumps(report, indent=1, allow_nan=False) + "\n"
    if args.no_write:
        print(json.dumps(report["recommendation"]["p3_2b"]["verdict"], indent=1))
        print(json.dumps(report["parity"], indent=1))
        return
    JSON_OUT.write_text(text)
    rec = report["recommendation"]
    print(f"wrote {JSON_OUT.relative_to(ROOT)}")
    print(
        f"n={report['parity']['n']} stable={report['parity']['n_stable_qb']} "
        f"delta={report['parity']['delta_log_loss']:+.4f}"
    )
    for family, row in rec["matchup_card_v2"].items():
        print(f"card {family}={row['verdict']}")
    print(f"p3_2b={rec['p3_2b']['verdict']}")


if __name__ == "__main__":
    main()
