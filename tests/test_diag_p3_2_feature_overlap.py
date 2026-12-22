"""Offline tests for the P3.2 feature-overlap diagnostic (synthetic data, no nflverse)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from ensemblitz.features.build import build_features, feature_columns

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_p3_2_feature_overlap", ROOT / "scripts/diag_p3_2_feature_overlap.py"
)
DIAG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DIAG)


def _tiny_league() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows = []
    tg = []
    qg = []
    teams = [("BUF", "BAL"), ("KC", "DEN")]
    for season in (2015, 2016):
        for week in (1, 2):
            for i, (away, home) in enumerate(teams):
                gid = f"{season}_{week:02d}_{away}_{home}"
                hs, aws = 24 + i, 17
                rows.append(
                    {
                        "game_id": gid,
                        "season": season,
                        "week": week,
                        "kickoff_utc": pd.Timestamp(f"{season}-09-{10 + week:02d}T17:00:00Z"),
                        "home_team": home,
                        "away_team": away,
                        "played": True,
                        "neutral": 0,
                        "div_game": 0,
                        "home_qb_id": f"{home}-qb",
                        "away_qb_id": f"{away}-qb",
                        "home_rest": 7,
                        "away_rest": 7,
                        "stadium_id": "BUF00" if home == "BAL" else "KAN00",
                        "roof": "outdoors",
                        "temp": 60.0,
                        "wind": 5.0,
                        "surface": "grass",
                        "spread_line": -3.0,
                        "total_line": 44.0,
                        "home_moneyline": -150,
                        "away_moneyline": 130,
                        "result": float(hs - aws),
                        "total": float(hs + aws),
                        "home_score": hs,
                        "away_score": aws,
                    }
                )
                for team, opp, epa in ((home, away, 0.2), (away, home, -0.1)):
                    tg.append(
                        {
                            "game_id": gid,
                            "season": season,
                            "week": week,
                            "team": team,
                            "opp": opp,
                            "n_pass": 30,
                            "n_rush": 25,
                            "epa_pass": epa * 30,
                            "epa_rush": epa * 10,
                            "succ": 20,
                        }
                    )
                    qg.append(
                        {
                            "game_id": gid,
                            "season": season,
                            "week": week,
                            "team": team,
                            "qb_id": f"{team}-qb",
                            "n_db": 30,
                            "epa_db": epa * 30,
                        }
                    )
    return pd.DataFrame(rows), pd.DataFrame(tg), pd.DataFrame(qg)


def test_inventory_lists_consumed_unit_columns_and_raw_ratings_left_out():
    games, tg, qg = _tiny_league()
    feats = build_features(games, tg, qg)
    inv = DIAG.inventory_features(list(feats.columns))
    consumed = feature_columns(False)
    assert inv["lgbm_market_free_columns"] == consumed
    assert inv["unit_columns_consumed_by_lgbm"] == [
        "h_vs_a_pass",
        "a_vs_h_pass",
        "net_pass",
        "h_vs_a_rush",
        "a_vs_h_rush",
        "net_rush",
        "h_vs_a_sr",
        "a_vs_h_sr",
        "net_sr",
    ]
    for col in ("h_off_pass", "a_def_rush", "h_off_sr_rank", "net_pass"):
        assert col in feats.columns
    assert "h_off_pass" in inv["unit_columns_computed_not_consumed"]
    assert "h_off_sr_rank" in inv["unit_columns_computed_not_consumed"]
    assert "net_pass" not in inv["unit_columns_computed_not_consumed"]
    families = {row["family"]: row["redundant_with_current_lgbm"] for row in inv["not_represented"]}
    assert families["success_rate"] is True
    assert families["pass_epa_and_rush_epa"] is True
    assert families["raw_unit_ratings"] is False
    assert families["special_teams_epa"] is False
    assert inv["lookback"]["decay_per_game"] == 0.92
    assert inv["lookback"]["season_keep"] == 0.55


def test_net_unit_equals_matchup_difference_on_built_features():
    games, tg, qg = _tiny_league()
    feats = build_features(games, tg, qg)
    for unit in ("pass", "rush", "sr"):
        lhs = feats[f"net_{unit}"].to_numpy(float)
        rhs = (feats[f"h_vs_a_{unit}"] - feats[f"a_vs_h_{unit}"]).to_numpy(float)
        assert np.allclose(lhs, rhs)


def test_qb_masks_partition_the_frame():
    frame = pd.DataFrame({"game_id": ["g1", "g2", "g3", "g4"]})
    labels = pd.DataFrame(
        {
            "game_id": ["g1", "g2", "g3", "g4"],
            "h_qb_change": [1, 0, 0, 1],
            "a_qb_change": [0, 0, 1, 1],
        }
    )
    change, stable, joined = DIAG.qb_masks(frame, labels)
    assert list(joined["game_id"]) == ["g1", "g2", "g3", "g4"]
    assert change.tolist() == [True, False, True, True]
    assert stable.tolist() == [False, True, False, False]
    assert int(change.sum() + stable.sum()) == 4


def test_median_split_and_unit_metrics_on_stable_slice():
    frame = pd.DataFrame(
        {
            "game_id": ["g1", "g2", "g3", "g4"],
            "week": [1, 2, 3, 4],
            "season": [2018, 2018, 2018, 2018],
            "result": [3.0, -1.0, 7.0, -4.0],
            "model_only_prob": [0.6, 0.4, 0.55, 0.45],
            "market_prob": [0.58, 0.42, 0.52, 0.48],
        }
    )
    feats = pd.DataFrame(
        {
            "game_id": ["g1", "g2", "g3", "g4"],
            "week": [1, 2, 3, 4],
            **{c: [0.0, 0.0, 0.0, 0.0] for c in DIAG.unit_columns_computed()},
        }
    )
    feats["net_pass"] = [0.4, 0.1, -0.3, 0.0]
    feats["net_rush"] = [0.0, 0.1, 0.2, -0.1]
    feats["net_sr"] = [0.1, 0.0, 0.0, 0.05]
    feats["h_off_pass_rank"] = [1, 10, 20, 16]
    feats["h_def_pass_rank"] = [2, 11, 4, 16]
    feats["a_off_pass_rank"] = [8, 12, 18, 15]
    feats["a_def_pass_rank"] = [9, 12, 6, 15]
    metrics = DIAG.attach_unit_metrics(frame, feats)
    assert np.allclose(metrics["pass_rush_gap"], [0.4, 0.0, 0.5, 0.1])
    stable = np.array([True, True, True, False])
    high, low, med = DIAG.median_split(metrics["pass_rush_gap"].to_numpy(float), stable)
    assert med == 0.4
    assert high.tolist() == [True, False, True, False]
    assert low.tolist() == [False, True, False, False]
    assert int(high.sum() + low.sum()) == int(stable.sum())


def test_slice_aggregation_uses_paired_excess_and_share():
    frame = pd.DataFrame(
        {
            "game_id": [f"g{i}" for i in range(6)],
            "season": [2018, 2018, 2018, 2018, 2019, 2019],
            "week": [1, 2, 3, 4, 1, 2],
            "result": [3.0, -2.0, 1.0, -7.0, 4.0, -1.0],
            "model_only_prob": [0.7, 0.4, 0.6, 0.3, 0.55, 0.45],
            "market_prob": [0.65, 0.35, 0.52, 0.4, 0.6, 0.5],
        }
    )
    fr = DIAG.AUDIT.Frame(frame)
    mask = np.array([True, True, False, False, True, False])
    stats = fr.stats(mask)
    assert stats["n"] == 3
    assert stats["share_of_games"] == 0.5
    expected = float(fr.diff[mask].mean())
    assert abs(stats["delta_log_loss"] - expected) < 1e-12
    table = DIAG.slice_table(fr, {"subset": mask, "rest": ~mask})
    assert table["subset"]["n"] + table["rest"]["n"] == 6
    rho = DIAG.spearman(np.array([1.0, 2.0, 3.0, 4.0]), np.array([1.0, 2.0, 3.0, 5.0]))
    assert rho is not None and rho > 0.9


def test_recommendation_marks_same_family_nogo_when_stable_excess_is_flat():
    inventory = DIAG.inventory_features()
    slices = {
        "qb": {
            "stable_qb_matchup": {
                "delta_log_loss": 0.018,
                "ci_95_low": 0.010,
            },
            "qb_starter_change_either_team": {"delta_log_loss": 0.048},
        },
        "stable_unit": {
            "mismatch_l1_high": {"delta_log_loss": 0.019},
            "mismatch_l1_low": {"delta_log_loss": 0.017},
            "pass_rush_gap_high": {"delta_log_loss": 0.018},
            "pass_rush_gap_low": {"delta_log_loss": 0.018},
            "off_def_rank_div_high": {"delta_log_loss": 0.017},
            "off_def_rank_div_low": {"delta_log_loss": 0.019},
        },
    }
    rec = DIAG.recommendation(slices, inventory)
    assert rec["verdict"] == "NO_GO_SAME_UNIT_FAMILY"
    assert rec["stable_excess_concentrated_in_unit_mismatch"] is False
    assert "success_rate" in rec["redundant_families"]
    assert "raw_unit_ratings" in rec["nonredundant_candidate_families"]
