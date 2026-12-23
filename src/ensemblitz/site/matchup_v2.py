"""Matchup Card v2: display-only lagged PBP rates for ``game.html``.

Five CC BY 4.0 families from the Matchup Card v2 audit: sack and QB-hit rate,
explosive-play rate, third-down conversion, red-zone TD efficiency, and pace.
Definitions match ``scripts/diag_matchup_signals_audit.py``. Rates use only
completed regular-season weeks strictly before the game week. The site reads a
committed count table and formats the expanding rates; it never downloads PBP.

True pressure, man/zone, coverage shell, and blitz stay out (CC BY-SA).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from ensemblitz import config as C

COUNTS_PATH = Path(__file__).parent / "matchup_v2_counts.json"
RATE_KEYS = ("sack", "qb_hit", "explosive", "third", "rz_td")
PACE_KEYS = ("pace", "neutral_pace")
COUNT_FIELDS = (
    "n_dropbacks",
    "n_sacks",
    "n_qb_hits",
    "n_scrim",
    "n_explosive",
    "n_third",
    "n_third_conv",
    "n_rz_trips",
    "n_rz_td",
    "n_plays",
    "n_neutral",
)
RATE_SPEC = {
    "sack": ("n_sacks", "n_dropbacks"),
    "qb_hit": ("n_qb_hits", "n_dropbacks"),
    "explosive": ("n_explosive", "n_scrim"),
    "third": ("n_third_conv", "n_third"),
    "rz_td": ("n_rz_td", "n_rz_trips"),
    "pace": ("n_plays", "n_games"),
    "neutral_pace": ("n_neutral", "n_games"),
}


def _fix_team(code: object) -> str | None:
    if code is None:
        return None
    text = str(code)
    if not text or text == "nan":
        return None
    return C.TEAM_FIX.get(text, text)


def _rate(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return num / den


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_counts(doc: object) -> dict | None:
    """Validate committed count-table metadata and row integrity, or return ``None``."""
    if not isinstance(doc, dict):
        return None
    season = doc.get("season")
    weeks = doc.get("weeks")
    max_week = doc.get("max_week_included")
    n_team_games = doc.get("n_team_games")
    team_games = doc.get("team_games")
    if not _is_int(season) or not _is_int(max_week) or not _is_int(n_team_games):
        return None
    if not isinstance(weeks, list) or not weeks or not all(_is_int(w) and w >= 1 for w in weeks):
        return None
    if weeks != list(range(1, max(weeks) + 1)):
        return None
    if max_week != max(weeks):
        return None
    if not isinstance(team_games, list) or n_team_games != len(team_games):
        return None
    seen_keys: set[tuple[int, int, str]] = set()
    observed_weeks: set[int] = set()
    for row in team_games:
        if not isinstance(row, dict):
            return None
        r_season = row.get("season")
        r_week = row.get("week")
        r_team = row.get("team")
        r_opp = row.get("opp")
        if not _is_int(r_season) or not _is_int(r_week):
            return None
        if r_season != season or r_week < 1 or r_week > max_week:
            return None
        if not isinstance(r_team, str) or not r_team or not isinstance(r_opp, str) or not r_opp:
            return None
        key = (r_season, r_week, r_team)
        if key in seen_keys:
            return None
        seen_keys.add(key)
        observed_weeks.add(r_week)
    if observed_weeks != set(weeks):
        return None
    return doc


def load_counts(path: Path | None = None) -> dict | None:
    """Committed team-game counts, or ``None`` when absent, unreadable, or invalid."""
    target = path or COUNTS_PATH
    if not target.is_file():
        return None
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return validate_counts(doc)


def counts_from_pbp(pbp) -> list[dict]:
    """One count row per team-game. Same masks and thresholds as the audit script."""
    import pandas as pd

    p = pbp.copy()
    p["posteam"] = p["posteam"].map(_fix_team)
    p["defteam"] = p["defteam"].map(_fix_team)
    p = p[p["posteam"].notna() & p["defteam"].notna()].copy()
    if "season_type" in p.columns:
        p = p[p["season_type"].fillna("REG").astype(str).str.upper().isin(("REG", "REGULAR"))]
    kneel = p["qb_kneel"].fillna(0).astype(int) == 1
    spike = p["qb_spike"].fillna(0).astype(int) == 1
    special = p["special"].fillna(0).astype(int) == 1
    play = (p["pass"].fillna(0).astype(int) == 1) | (p["rush"].fillna(0).astype(int) == 1)
    scrim = play & ~kneel & ~spike & ~special
    drop = (p["qb_dropback"].fillna(0).astype(int) == 1) & p["posteam"].notna()
    yards = pd.to_numeric(p["yards_gained"], errors="coerce")
    is_pass = p["pass"].fillna(0).astype(int) == 1
    is_rush = p["rush"].fillna(0).astype(int) == 1
    third = scrim & (pd.to_numeric(p["down"], errors="coerce") == 3)
    converted = p["third_down_converted"].fillna(0).astype(int) == 1
    failed = p["third_down_failed"].fillna(0).astype(int) == 1
    wp = pd.to_numeric(p["wp"], errors="coerce")
    qtr = pd.to_numeric(p["qtr"], errors="coerce")
    p["is_scrim"] = scrim.astype(int)
    p["is_drop"] = drop.astype(int)
    p["is_sack"] = ((p["sack"].fillna(0).astype(int) == 1) & drop).astype(int)
    p["is_qb_hit"] = ((p["qb_hit"].fillna(0).astype(int) == 1) & drop).astype(int)
    p["is_explosive"] = (scrim & ((is_pass & (yards >= 20)) | (is_rush & (yards >= 10)))).astype(
        int
    )
    p["is_third"] = (third & (converted | failed)).astype(int)
    p["is_third_conv"] = (third & converted).astype(int)
    p["is_neutral"] = (scrim & (qtr <= 3) & wp.between(0.20, 0.80)).astype(int)
    keys = ["game_id", "season", "week", "posteam", "defteam"]
    tg = p.groupby(keys, as_index=False).agg(
        n_scrim=("is_scrim", "sum"),
        n_dropbacks=("is_drop", "sum"),
        n_sacks=("is_sack", "sum"),
        n_qb_hits=("is_qb_hit", "sum"),
        n_explosive=("is_explosive", "sum"),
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
    rows = []
    for rec in tg.itertuples(index=False):
        rows.append(
            {
                "game_id": str(rec.game_id),
                "season": int(rec.season),
                "week": int(rec.week),
                "team": str(rec.posteam),
                "opp": str(rec.defteam),
                **{k: int(getattr(rec, k)) for k in COUNT_FIELDS},
            }
        )
    rows.sort(key=lambda r: (r["season"], r["week"], r["game_id"], r["team"]))
    return rows


def _empty_bucket() -> dict[str, float]:
    return {k: 0.0 for k in (*COUNT_FIELDS, "n_games")}


def _add(dst: dict[str, float], row: dict) -> None:
    dst["n_games"] += 1
    for key in COUNT_FIELDS:
        dst[key] += float(row.get(key) or 0)


def lagged_team_rates(team_games: list[dict], season: int, week: int) -> dict[str, dict]:
    """Expanding offense and defense rates from weeks strictly before ``week``."""
    off: dict[str, dict[str, float]] = defaultdict(_empty_bucket)
    dfn: dict[str, dict[str, float]] = defaultdict(_empty_bucket)
    for row in team_games:
        if int(row.get("season", -1)) != season or int(row.get("week", 0)) >= week:
            continue
        team, opp = row.get("team"), row.get("opp")
        if not team or not opp:
            continue
        _add(off[str(team)], row)
        _add(dfn[str(opp)], row)
    out = {}
    for team in set(off) | set(dfn):
        o, d = off[team], dfn[team]
        out[team] = {
            "n_games": int(o["n_games"]),
            "off": {k: _rate(o[num], o[den]) for k, (num, den) in RATE_SPEC.items()},
            "def": {k: _rate(d[num], d[den]) for k, (num, den) in RATE_SPEC.items()},
        }
    return out


def league_rates(team_games: list[dict], season: int, week: int) -> tuple[dict, int]:
    """Pooled league rates (sum of numerators over sum of denominators), weeks before ``week``."""
    bucket = _empty_bucket()
    for row in team_games:
        if int(row.get("season", -1)) != season or int(row.get("week", 0)) >= week:
            continue
        _add(bucket, row)
    rates = {k: _rate(bucket[num], bucket[den]) for k, (num, den) in RATE_SPEC.items()}
    return rates, int(bucket["n_games"])


def _row(key: str, off: float | None, dfn: float | None) -> dict:
    return {"key": key, "off": off, "def": dfn, "kind": "pace" if key in PACE_KEYS else "rate"}


def build_card_v2(
    home: str,
    away: str,
    season: int,
    week: int,
    counts: dict | None,
) -> dict:
    """Language-independent Matchup Card v2. ``available`` is false when context is missing."""
    target_through = week - 1 if week > 1 else None
    unavailable = {
        "available": False,
        "home": home,
        "away": away,
        "through_week": None,
        "target_through_week": target_through,
        "actual_through_week": None,
        "coverage_complete": False,
        "n_home": None,
        "n_away": None,
        "blocks": [],
        "pace": None,
        "league": None,
        "n_league_team_games": None,  # counts team-game rows pooled
    }
    valid = validate_counts(counts)
    if valid is None or valid["season"] != season or target_through is None:
        return unavailable
    team_games = valid["team_games"]
    prior_weeks = {
        row["week"]
        for row in team_games
        if row["season"] == season and 1 <= row["week"] <= target_through
    }
    actual_through = max(prior_weeks) if prior_weeks else None
    needed = set(range(1, target_through + 1))
    coverage_complete = (
        target_through <= valid["max_week_included"]
        and needed.issubset(set(valid["weeks"]))
        and needed == prior_weeks
    )
    if not coverage_complete:
        return {
            **unavailable,
            "actual_through_week": actual_through,
            "coverage_complete": False,
        }
    rates = lagged_team_rates(team_games, season, week)
    home_r, away_r = rates.get(home), rates.get(away)
    if not home_r or not away_r or home_r["n_games"] < 1 or away_r["n_games"] < 1:
        return {
            **unavailable,
            "actual_through_week": actual_through,
            "coverage_complete": True,
        }
    league, n_league = league_rates(team_games, season, week)
    blocks = []
    for off_side, def_side, off_team, def_team in (
        ("away", "home", away, home),
        ("home", "away", home, away),
    ):
        off_rates = rates[off_team]["off"]
        def_rates = rates[def_team]["def"]
        blocks.append(
            {
                "off_team": off_team,
                "def_team": def_team,
                "off_side": off_side,
                "def_side": def_side,
                "rows": [_row(k, off_rates[k], def_rates[k]) for k in RATE_KEYS],
            }
        )
    return {
        "available": True,
        "home": home,
        "away": away,
        "through_week": actual_through,
        "target_through_week": target_through,
        "actual_through_week": actual_through,
        "coverage_complete": True,
        "n_home": home_r["n_games"],
        "n_away": away_r["n_games"],
        "blocks": blocks,
        "league": league,
        "n_league_team_games": n_league,  # counts team-game rows pooled
        "pace": {
            "away": {
                "plays": away_r["off"]["pace"],
                "neutral": away_r["off"]["neutral_pace"],
                "n": away_r["n_games"],
            },
            "home": {
                "plays": home_r["off"]["pace"],
                "neutral": home_r["off"]["neutral_pace"],
                "n": home_r["n_games"],
            },
        },
    }
