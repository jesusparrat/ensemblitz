"""Matchup Card v1: pure assembly of the per-game comparison shown on ``game.html``.

Only values already serialized in the frozen snapshot (``explanation`` block) and the packaged
schedule are used, so the card needs no network and no recomputation. Shrinkage is the
pipeline's own: every serialized team EPA and QB rate is a ``DecayedMean`` that pulls toward the
league mean (0 by construction: the ratings are opponent-adjusted and success rate is centred)
with ``FeatureParams`` pseudo-counts. ``shrink`` states that formula; it is not applied a second
time to serialized values, which would shrink them twice.

Strict pre-game cutoff: the ``explanation`` block is only used when its ``season_week`` equals
the game's week, and sample sizes count scheduled games of weeks strictly before it.
"""

from __future__ import annotations

from ensemblitz.features.build import FeatureParams

_FP = FeatureParams()
LEAGUE_MEAN = 0.0
PRIOR_PASS_PLAYS = _FP.prior_pass
PRIOR_RUSH_PLAYS = _FP.prior_rush
PRIOR_SR_PLAYS = _FP.prior_sr
PRIOR_QB_DROPBACKS = _FP.qb_prior

# Full-width bar scale per metric: an edge at or above it fills the bar.
BAR_SCALE = {"pass": 0.10, "rush": 0.10, "sr": 0.05, "rating": 5.0, "qb": 0.20}
DECIMALS = {"pass": 3, "rush": 3, "sr": 3, "rating": 2, "qb": 3}


def shrink(raw: float, n: float, k: float, mean: float = LEAGUE_MEAN) -> float:
    """Empirical-Bayes estimate ``(n * raw + k * mean) / (n + k)``, rounded to 6 decimals."""
    if n < 0 or k < 0 or n + k == 0:
        raise ValueError("n and k must be non-negative and not both zero")
    return round((n * raw + k * mean) / (n + k), 6)


def games_before(schedule: list[dict], team: str, season: int, week: int) -> int | None:
    """Games of ``team`` already played in weeks strictly before ``week``.

    ``None`` when the packaged schedule is for another season.
    """
    if not schedule or season != 2026:
        return None
    return sum(
        1
        for g in schedule
        if g["week"] < week
        and team in (g["home"], g["away"])
        and g.get("home_score") is not None
        and g.get("away_score") is not None
    )


def _num(v: object) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return None if v != v else float(v)


def _edge(off: float | None, dfn: float | None, key: str) -> dict:
    """Sum of the printed offence value and the printed defence value (positive favours offence)."""
    if off is None or dfn is None:
        return {"edge": None, "to": None, "bar": 0}
    nd = DECIMALS[key]
    e = round(round(off, nd) + round(dfn, nd), nd)
    return {
        "edge": e,
        "to": "off" if e > 0 else ("def" if e < 0 else None),
        "bar": int(round(min(abs(e) / BAR_SCALE[key], 1.0) * 100)),
    }


def _block(expl: dict | None, off_side: str, def_side: str, n_off, n_def, teams: dict) -> dict:
    """Rows for ``off_side`` offence against ``def_side`` defence ('home' or 'away')."""
    by_id = {m["id"]: m for m in (expl or {}).get("matchups", [])}
    kal = (expl or {}).get("kalman") or {}
    rows = []
    for unit in ("pass", "rush"):
        m = by_id.get(f"{off_side}_{unit}")
        off, dfn = (_num(m["off_epa"]), _num(m["def_epa_allowed"])) if m else (None, None)
        rows.append(_row(unit, off, dfn, n_off, n_def))
    sr_side = ((expl or {}).get("success_rate") or {}).get(off_side) or {}
    off_sr, def_sr = _num(sr_side.get("off")), _num(sr_side.get("def"))
    rows.append(_row("sr", off_sr, def_sr, n_off, n_def))
    if off_side == "home":
        off, dfn = _num(kal.get("home_off")), _num(kal.get("away_def_allowed"))
    else:
        off, dfn = _num(kal.get("away_off")), _num(kal.get("home_def_allowed"))
    rows.append(_row("rating", off, dfn, n_off, n_def))
    return {"off_team": teams[off_side], "def_team": teams[def_side], "rows": rows}


def _row(key: str, off, dfn, n_off, n_def) -> dict:
    return {
        "key": key,
        "nd": DECIMALS[key],
        "off": off,
        "off_n": n_off if off is not None else None,
        "def": dfn,
        "def_n": n_def if dfn is not None else None,
        **_edge(off, dfn, key),
    }


def build_card(
    expl: dict | None, home: str, away: str, season: int, week: int, schedule: list[dict]
) -> dict:
    """Language independent Matchup Card v1 for one game; missing inputs become ``None``."""
    if isinstance(expl, dict) and expl.get("season_week") != week:
        expl = None
    teams = {"home": home, "away": away}
    n_home = games_before(schedule, home, season, week)
    n_away = games_before(schedule, away, season, week)
    n = {"home": n_home, "away": n_away}
    qb = (expl or {}).get("qb_matchup") or {}
    qb_vals = {s: _num(qb.get(f"{s}_epa_per_dropback")) for s in ("away", "home")}
    qb_n = {s: _num(qb.get(f"{s}_dropbacks")) for s in ("away", "home")}
    qb_edge = _edge(
        qb_vals["home"], -qb_vals["away"] if qb_vals["away"] is not None else None, "qb"
    )
    if qb_edge["to"] is not None:
        qb_edge["to"] = "home" if qb_edge["to"] == "off" else "away"
    return {
        "available": expl is not None,
        "away": away,
        "home": home,
        "blocks": [
            _block(expl, "away", "home", n["away"], n["home"], teams),
            _block(expl, "home", "away", n["home"], n["away"], teams),
        ],
        "qb": {
            "away": qb_vals["away"],
            "away_n": None if qb_vals["away"] is None else qb_n["away"],
            "home": qb_vals["home"],
            "home_n": None if qb_vals["home"] is None else qb_n["home"],
            "nd": DECIMALS["qb"],
            **qb_edge,
        },
        "k": {
            "pass": PRIOR_PASS_PLAYS,
            "rush": PRIOR_RUSH_PLAYS,
            "sr": PRIOR_SR_PLAYS,
            "qb": PRIOR_QB_DROPBACKS,
        },
    }
