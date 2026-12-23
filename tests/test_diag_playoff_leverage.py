"""Offline tests for the playoff-leverage audit (synthetic schedules, no nflverse)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

from ensemblitz import playoffs as PO

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_playoff_leverage_audit", ROOT / "scripts/diag_playoff_leverage_audit.py"
)
DIAG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DIAG)


def _game(week: int, home: str, away: str, hs: int, aws: int, season: int = 2021) -> dict:
    return {
        "id": f"{season}_{week:02d}_{away}_{home}",
        "season": season,
        "week": week,
        "home": home,
        "away": away,
        "home_score": hs,
        "away_score": aws,
        "neutral": False,
        "home_qb_id": f"{home}-qb",
        "away_qb_id": f"{away}-qb",
    }


def _toy_season(season: int = 2021) -> list[dict]:
    """Two weeks of games so every club plays, plus a later week that must not leak."""
    teams = PO.TEAMS
    games = []
    for i in range(0, 32, 2):
        games.append(_game(1, teams[i], teams[i + 1], 24, 17, season))
        games.append(_game(2, teams[i + 1], teams[i], 20, 23, season))
        games.append(_game(3, teams[i], teams[(i + 2) % 32], 27, 10, season))
    return games


def test_era_rules_match_nfl_formats():
    r18 = DIAG.era_rules(2018)
    r19 = DIAG.era_rules(2019)
    r20 = DIAG.era_rules(2020)
    r21 = DIAG.era_rules(2021)
    r25 = DIAG.era_rules(2025)
    assert r18["n_playoff"] == 6 and r18["n_bye"] == 2 and r18["last_week"] == 17
    assert r19["n_wild"] == 2 and r19["season_games"] == 16
    assert r20["n_playoff"] == 7 and r20["n_bye"] == 1 and r20["season_games"] == 16
    assert r21["last_week"] == 18 and r21["n_wild"] == 3
    assert r25["n_bye"] == 1 and r25["season_games"] == 17
    assert DIAG.final_weeks(2019, 3) == (15, 17)
    assert DIAG.final_weeks(2024, 3) == (16, 18)
    assert DIAG.in_week_span(2018, 15, 3)
    assert not DIAG.in_week_span(2018, 14, 3)
    assert DIAG.in_week_span(2022, 18, 1)


def test_thresholds_are_pre_registered():
    assert DIAG.team_category(0.995, 0.01) == "locked_low_lev"
    assert DIAG.team_category(0.004, 0.50) == "locked_low_lev"
    assert DIAG.team_category(0.40, 0.10) == "playing_for_stakes"
    assert DIAG.team_category(0.40, 0.05) == "middle"
    assert DIAG.locked_kind(0.995, 0.01) == "clinched"
    assert DIAG.locked_kind(0.0, 0.0) == "eliminated"
    assert DIAG.locked_kind(0.40, 0.20) is None


def test_holm_adjust_is_monotone():
    adj = DIAG.holm_adjust({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.20})
    assert adj["a"] == 0.04
    assert adj["c"] == 0.09
    assert adj["b"] == 0.09
    assert adj["d"] == 0.20


def test_flip_from_week_does_not_touch_earlier_scores():
    games = _toy_season()
    flipped = DIAG.flip_from_week(games, 3)
    for before, after in zip(games, flipped, strict=True):
        if before["week"] < 3:
            assert before["home_score"] == after["home_score"]
            assert before["away_score"] == after["away_score"]
        else:
            assert before["home_score"] == after["away_score"]
            assert before["away_score"] == after["home_score"]


def test_zero_lookahead_week_metrics_ignore_later_scores():
    games = _toy_season(2021)
    ratings = {t: 1500.0 for t in PO.TEAMS}
    check = DIAG.lookahead_check(games, ratings, season=2021, week=2, n_sims=200, seed=DIAG.SEED)
    assert check["unchanged"] is True
    base = DIAG.simulate_week(games, ratings, season=2021, week=2, n_sims=200, seed=DIAG.SEED)
    frozen = DIAG.simulate_week(
        DIAG.freeze_from_week(games, 2),
        ratings,
        season=2021,
        week=2,
        n_sims=200,
        seed=DIAG.SEED,
    )
    assert DIAG.fingerprint_week(base) == DIAG.fingerprint_week(frozen)


def test_2018_field_has_six_playoff_teams_and_two_byes():
    n = 400
    W = np.zeros((n, 32, 32), dtype=np.float32)
    G = np.zeros((32, 32), dtype=np.float32)
    rng = np.random.default_rng(0)
    for i, home in enumerate(PO.TEAMS):
        for away in PO.TEAMS[i + 1 :]:
            if PO.DIV_OF[home] != PO.DIV_OF[away] and rng.random() > 0.15:
                continue
            h, a = PO.TEAM_IX[home], PO.TEAM_IX[away]
            G[h, a] = G[a, h] = 1
            if rng.random() < 0.5:
                W[:, h, a] = 1
            else:
                W[:, a, h] = 1
    coin = rng.random((n, 32)).astype(np.float32)
    res = DIAG.era_standings(W, G, coin, n_wild=2, n_bye=2)
    assert set(np.unique(res["make_playoffs"].sum(axis=1))) == {12}
    assert set(np.unique(res["bye"].sum(axis=1))) == {4}
    res7 = DIAG.era_standings(W, G, coin, n_wild=3, n_bye=1)
    assert set(np.unique(res7["make_playoffs"].sum(axis=1))) == {14}
    assert set(np.unique(res7["bye"].sum(axis=1))) == {2}


def test_one_week_slice_uses_one_week_blocks():
    import pandas as pd

    df = pd.DataFrame({"season": [2018, 2018, 2019, 2019], "week": [17, 17, 17, 17]})
    plan = DIAG.plan_for(df)
    assert plan["block_weeks_used"] == 1
    assert plan["scheme"] == "season_cluster"
    mixed = pd.DataFrame({"season": [2018, 2018, 2019, 2019], "week": [16, 17, 16, 17]})
    assert DIAG.plan_for(mixed)["block_weeks_used"] == 2


def test_asymmetric_game_separates_clinched_and_eliminated():
    g = _game(17, "BUF", "MIA", 20, 17, 2021)
    home_win = np.array([True, True, False, False])
    po = np.zeros((4, 32), dtype=bool)
    dw = np.zeros_like(po)
    bye = np.zeros_like(po)
    buf, mia = PO.TEAM_IX["BUF"], PO.TEAM_IX["MIA"]
    po[:, mia] = True
    po[:, buf] = home_win
    teams = {
        t: {"make_playoffs_prob": 0.5, "win_division_prob": 0.2, "bye_prob": 0.1} for t in PO.TEAMS
    }
    teams["BUF"] = {"make_playoffs_prob": 0.40, "win_division_prob": 0.2, "bye_prob": 0.1}
    teams["MIA"] = {"make_playoffs_prob": 0.995, "win_division_prob": 0.2, "bye_prob": 0.1}
    row = DIAG.game_leverage(g, home_win, po, dw, bye, teams)
    assert row["home_side"]["category"] == "playing_for_stakes"
    assert row["away_side"]["category"] == "locked_low_lev"
    assert row["asymmetric_game"] is True
    assert row["clinched_rest_risk"] is True
    assert row["eliminated_no_stakes"] is False


def test_fmt_p_avoids_literal_zero():
    assert DIAG.fmt_p(0.0) == "< 0.0001"
    assert DIAG.fmt_p(0.00005) == "< 0.0001"
    assert DIAG.fmt_p(0.0001) == "0.0001"
    assert DIAG.fmt_p(0.0014) == "0.0014"
    assert DIAG.fmt_p(None) == "NA"
