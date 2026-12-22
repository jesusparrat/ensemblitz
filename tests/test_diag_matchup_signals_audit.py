"""Offline tests for the Matchup Card v2 signals audit (synthetic data, no nflverse)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_matchup_signals_audit", ROOT / "scripts/diag_matchup_signals_audit.py"
)
DIAG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DIAG)


def _play(**kwargs) -> dict:
    row = {
        "game_id": "2018_01_BUF_NE",
        "play_id": 1,
        "season": 2018,
        "week": 1,
        "season_type": "REG",
        "posteam": "BUF",
        "defteam": "NE",
        "epa": 0.1,
        "pass": 1,
        "rush": 0,
        "qb_dropback": 1,
        "qb_kneel": 0,
        "qb_spike": 0,
        "special": 0,
        "play_type": "pass",
        "sack": 0,
        "qb_hit": 0,
        "yards_gained": 8,
        "down": 1,
        "yardline_100": 55,
        "third_down_converted": 0,
        "third_down_failed": 0,
        "touchdown": 0,
        "fixed_drive": 1,
        "fixed_drive_result": "Punt",
        "wp": 0.5,
        "qtr": 1,
    }
    row.update(kwargs)
    return row


def test_aggregate_counts_sack_explosive_third_and_red_zone():
    pbp = pd.DataFrame(
        [
            _play(play_id=1, sack=1, qb_hit=1, yards_gained=0, down=1),
            _play(play_id=2, yards_gained=25, down=2, epa=1.4),
            _play(
                play_id=3,
                down=3,
                yards_gained=12,
                third_down_converted=1,
                yardline_100=18,
                touchdown=1,
                fixed_drive=2,
                fixed_drive_result="Touchdown",
            ),
            _play(
                play_id=4,
                posteam="NE",
                defteam="BUF",
                rush=1,
                **{"pass": 0},
                qb_dropback=0,
                play_type="run",
                yards_gained=11,
                down=1,
                yardline_100=40,
            ),
        ]
    )
    tg = DIAG.aggregate_team_games(pbp)
    buf = tg[tg["team"] == "BUF"].iloc[0]
    ne = tg[tg["team"] == "NE"].iloc[0]
    assert int(buf["n_dropbacks"]) == 3
    assert int(buf["n_sacks"]) == 1
    assert int(buf["n_qb_hits"]) == 1
    assert int(buf["n_explosive"]) == 1
    assert int(buf["n_third"]) == 1
    assert int(buf["n_third_conv"]) == 1
    assert int(buf["n_rz_trips"]) == 1
    assert int(buf["n_rz_td"]) == 1
    assert int(ne["n_explosive"]) == 1
    assert int(ne["n_dropbacks"]) == 0


def test_lagged_features_ignore_current_week_and_later_games():
    games = pd.DataFrame(
        [
            {
                "game_id": "2018_01_BUF_NE",
                "season": 2018,
                "week": 1,
                "home_team": "NE",
                "away_team": "BUF",
                "played": True,
            },
            {
                "game_id": "2018_02_NE_MIA",
                "season": 2018,
                "week": 2,
                "home_team": "MIA",
                "away_team": "NE",
                "played": True,
            },
            {
                "game_id": "2018_03_MIA_BUF",
                "season": 2018,
                "week": 3,
                "home_team": "BUF",
                "away_team": "MIA",
                "played": True,
            },
        ]
    )
    tg = pd.DataFrame(
        [
            {
                "game_id": "2018_01_BUF_NE",
                "season": 2018,
                "week": 1,
                "team": "BUF",
                "opp": "NE",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 2,
                "n_qb_hits": 3,
                "n_hit_sack": 3,
                "n_explosive": 1,
                "n_epa_explosive": 1,
                "n_third": 4,
                "n_third_conv": 2,
                "n_plays": 10,
                "n_neutral": 6,
                "n_rz_trips": 1,
                "n_rz_td": 1,
            },
            {
                "game_id": "2018_01_BUF_NE",
                "season": 2018,
                "week": 1,
                "team": "NE",
                "opp": "BUF",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 0,
                "n_qb_hits": 1,
                "n_hit_sack": 1,
                "n_explosive": 2,
                "n_epa_explosive": 1,
                "n_third": 4,
                "n_third_conv": 1,
                "n_plays": 10,
                "n_neutral": 5,
                "n_rz_trips": 2,
                "n_rz_td": 1,
            },
            {
                "game_id": "2018_02_NE_MIA",
                "season": 2018,
                "week": 2,
                "team": "NE",
                "opp": "MIA",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 1,
                "n_qb_hits": 1,
                "n_hit_sack": 1,
                "n_explosive": 1,
                "n_epa_explosive": 0,
                "n_third": 3,
                "n_third_conv": 1,
                "n_plays": 10,
                "n_neutral": 4,
                "n_rz_trips": 1,
                "n_rz_td": 0,
            },
            {
                "game_id": "2018_02_NE_MIA",
                "season": 2018,
                "week": 2,
                "team": "MIA",
                "opp": "NE",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 4,
                "n_qb_hits": 4,
                "n_hit_sack": 5,
                "n_explosive": 0,
                "n_epa_explosive": 0,
                "n_third": 3,
                "n_third_conv": 0,
                "n_plays": 10,
                "n_neutral": 4,
                "n_rz_trips": 1,
                "n_rz_td": 0,
            },
            {
                "game_id": "2018_03_MIA_BUF",
                "season": 2018,
                "week": 3,
                "team": "MIA",
                "opp": "BUF",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 0,
                "n_qb_hits": 0,
                "n_hit_sack": 0,
                "n_explosive": 3,
                "n_epa_explosive": 2,
                "n_third": 2,
                "n_third_conv": 2,
                "n_plays": 10,
                "n_neutral": 7,
                "n_rz_trips": 2,
                "n_rz_td": 2,
            },
            {
                "game_id": "2018_03_MIA_BUF",
                "season": 2018,
                "week": 3,
                "team": "BUF",
                "opp": "MIA",
                "n_scrim": 10,
                "n_dropbacks": 10,
                "n_sacks": 1,
                "n_qb_hits": 1,
                "n_hit_sack": 1,
                "n_explosive": 1,
                "n_epa_explosive": 1,
                "n_third": 2,
                "n_third_conv": 1,
                "n_plays": 10,
                "n_neutral": 7,
                "n_rz_trips": 1,
                "n_rz_td": 0,
            },
        ]
    )
    lagged = DIAG.lagged_game_features(games, tg)
    week1 = lagged[lagged["game_id"] == "2018_01_BUF_NE"].iloc[0]
    week2 = lagged[lagged["game_id"] == "2018_02_NE_MIA"].iloc[0]
    week3 = lagged[lagged["game_id"] == "2018_03_MIA_BUF"].iloc[0]
    assert np.isnan(week1["h_off_sack"])
    assert week2["a_off_sack"] == 0.0
    assert week3["h_off_sack"] == 0.2
    scrambled = tg.copy()
    scrambled.loc[scrambled["week"] >= 3, "n_sacks"] = 9
    alt = DIAG.lagged_game_features(games, scrambled)
    early = ["2018_01_BUF_NE", "2018_02_NE_MIA"]
    a = lagged[lagged["game_id"].isin(early)].sort_values("game_id")
    b = alt[alt["game_id"].isin(early)].sort_values("game_id")
    assert np.allclose(a["net_sack"].to_numpy(float), b["net_sack"].to_numpy(float), equal_nan=True)


def test_participation_join_counts_pressure_and_man_zone():
    pbp = pd.DataFrame(
        [
            _play(play_id=10, qb_dropback=1),
            _play(play_id=11, qb_dropback=1),
            _play(play_id=12, qb_dropback=0, **{"pass": 0}, rush=1, play_type="run"),
        ]
    )
    tg = DIAG.aggregate_team_games(pbp)
    part = pd.DataFrame(
        {
            "nflverse_game_id": ["2018_01_BUF_NE"] * 3,
            "play_id": [10, 11, 12],
            "was_pressure": [True, False, None],
            "defense_man_zone_type": ["MAN_COVERAGE", "ZONE_COVERAGE", ""],
            "defense_coverage_type": ["COVER_1", "COVER_3", ""],
            "number_of_pass_rushers": [4, 5, 0],
        }
    )
    out = DIAG.attach_participation(tg, pbp, part)
    buf = out[out["team"] == "BUF"].iloc[0]
    assert int(buf["n_press_charted"]) == 2
    assert int(buf["n_pressured"]) == 1
    assert int(buf["n_man"]) == 1
    assert int(buf["n_zone"]) == 1
    cov = DIAG.coverage_table_participation(part, pbp)
    assert cov["available"] is True
    assert cov["man_zone_present_on_dropbacks"] == 1.0


def test_spearman_and_contrast_cross_zero_on_null_association():
    rng = np.random.default_rng(20260)
    n = 48
    x = rng.normal(size=n)
    y = rng.normal(size=n)
    seasons = np.array([2018] * 24 + [2019] * 24)
    weeks = np.array(list(range(1, 25)) + list(range(1, 25)))
    rho = DIAG.spearman(x, y)
    assert rho is not None
    ci = DIAG.spearman_ci(x, y, seasons, weeks)
    assert ci["n"] == n
    contrast = DIAG.high_low_contrast(x, y, seasons, weeks, np.ones(n, dtype=bool))
    assert contrast["n"] == n
    assert "crosses_zero" in contrast


def test_recommendation_nogo_when_residual_cis_cross_zero():
    sources = {"coverage_shell": {"redistribution_block_for_current_site_license": True}}
    overlap = {
        name: {"max_abs_vs_unit_features": 0.1}
        for name in (
            "net_hit_sack",
            "net_explosive",
            "net_third",
            "net_rz_td",
            "net_pace",
            "net_man",
        )
    }

    def _metric():
        return {
            "spearman_vs_excess_ll": {
                "spearman": 0.01,
                "ci_95_low": -0.04,
                "ci_95_high": 0.05,
                "crosses_zero": True,
            },
            "high_low_contrast": {
                "contrast_high_minus_low": 0.001,
                "ci_95_low": -0.01,
                "ci_95_high": 0.012,
                "crosses_zero": True,
            },
        }

    residual = {}
    for family in DIAG.FAMILIES:
        residual[family] = {
            DIAG.PRIMARY_RESIDUAL[family]: _metric(),
            DIAG.SIGNED_RESIDUAL[family]: _metric(),
        }
    rec = DIAG.recommendations(sources, overlap, residual, residual)
    assert rec["matchup_card_v2"]["explosive"]["verdict"] == "GO"
    assert rec["matchup_card_v2"]["coverage_shell"]["verdict"] == "NO-GO"
    assert rec["p3_2b"]["verdict"] == "NO-GO"
    assert rec["p3_2b"]["families_with_residual_ci_excluding_zero"] == []


def test_clean_replaces_nan_with_null():
    assert DIAG.clean({"x": float("nan"), "y": 1.5}) == {"x": None, "y": 1.5}
