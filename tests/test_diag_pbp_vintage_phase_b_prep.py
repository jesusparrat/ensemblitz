"""Offline tests for the Phase B prep diagnostic (synthetic data, no nflverse, no Odds API)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from ensemblitz.features.build import build_features

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_pbp_vintage_phase_b_prep", ROOT / "scripts/diag_pbp_vintage_phase_b_prep.py"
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


def test_column_diff_bit_exact_and_detects_one_ulp():
    cached = pd.DataFrame({"game_id": ["g1", "g2"], "elo_prob": [0.5, 0.6]})
    fresh = cached.copy()
    merged = cached.merge(fresh, on="game_id", suffixes=("_c", "_f"))
    same = DIAG.column_diff(merged, "elo_prob")
    assert same["n_diff"] == 0
    assert same["max_abs"] == 0.0
    fresh.loc[1, "elo_prob"] = np.nextafter(0.6, 1.0)
    merged = cached.merge(fresh, on="game_id", suffixes=("_c", "_f"))
    moved = DIAG.column_diff(merged, "elo_prob")
    assert moved["n_diff"] == 1
    assert moved["worst_game_id"] == "g2"


def test_consumed_schedules_hash_is_order_independent():
    a = pd.DataFrame(
        {
            "game_id": ["b", "a"],
            "spread_line": [1.0, -2.0],
            "home_moneyline": [-110, 120],
        }
    )
    b = a.iloc[::-1].reset_index(drop=True)
    cols = ("game_id", "spread_line", "home_moneyline")
    assert DIAG.consumed_schedules_hash(a, cols) == DIAG.consumed_schedules_hash(b, cols)
    b.loc[0, "spread_line"] = 9.0
    assert DIAG.consumed_schedules_hash(a, cols) != DIAG.consumed_schedules_hash(b, cols)


def test_dropping_2015_changes_2016_elo_and_epa_ratings():
    games, tg, qg = _tiny_league()
    full = build_features(games, tg, qg)
    dropped = build_features(
        games[games["season"] >= 2016],
        tg[tg["season"] >= 2016],
        qg[qg["season"] >= 2016],
    )
    later_full = full[full["season"] >= 2016].reset_index(drop=True)
    later_drop = dropped[dropped["season"] >= 2016].reset_index(drop=True)
    assert not np.allclose(later_full["elo_diff"], later_drop["elo_diff"])
    assert not np.allclose(later_full["h_off_pass"], later_drop["h_off_pass"])


def test_write_order_pitfall_detects_manifest_before_diagnostics():
    # Historical prep recorded the old write-before-check order. Phase B moved the
    # write behind diagnostics and the gate; the live inspector must see that order.
    pit = DIAG.write_order_pitfall()
    src = (ROOT / "scripts/check_baseline.py").read_text()
    assert "write_candidate_if_green" in src
    assert pit["writes_manifest_before_diagnostics"] is False
    assert pit["closed_seasons_omits_2015"] is False
    assert 2015 in pit["closed_seasons"]
    assert any("write-pbp-manifest" in item for item in pit["checklist"])


def test_feature_columns_block_matches_cache_commit():
    lineage_src = (ROOT / "src/ensemblitz/features/build.py").read_text()
    assert "def feature_columns" in DIAG._feature_columns_block(lineage_src)


def test_render_rejects_no_emdash_and_lists_required_sections():
    # Minimal document: renderer must emit the five required sections and no em dash.
    schema = [{"name": "game_id", "dtype": "object"}]
    pbp_row = {
        "season": 2015,
        "sha256": "a" * 64,
        "e2_sha256": "a" * 64,
        "bytes_match_e2": True,
        "schema_hash": "82accb216a792c15",
        "season_pbp_hash": "b" * 64,
        "row_count": 1,
        "file_size": 1,
        "schema": schema,
    }
    doc = {
        "verdict": "PREP COMPLETE (Phase B not executed)",
        "verdict_detail": "unit",
        "download": {"started_at_utc": "t0", "finished_at_utc": "t1"},
        "protected_untouched": True,
        "guessed": "none",
        "provenance": {
            "repository_commit_sha": "c" * 40,
            "origin_main_sha": "d" * 40,
            "generated_at_utc": "t2",
            "odds_api_calls": 0,
            "vintage_id": "nflverse-pbp-2015-2025-deadbeefdeadbeef",
            "uv_lock": {"sha256": "e" * 64},
            "e2_uv_lock_sha256": "e" * 64,
            "kf_params": {"sha256": "f" * 64},
            "e2_kf_params_sha256": "f" * 64,
            "baseline_components": {"sha256": "1" * 64},
            "schedules": {
                "sha256": "2" * 64,
                "row_count": 1,
                "schema": schema,
            },
            "injuries": {
                "sha256": "3" * 64,
                "row_count": 1,
                "schema": schema,
            },
            "e2_schedules_sha256": "2" * 64,
            "phase_a_schedules_sha256": "2" * 64,
            "e2_injuries_sha256": "3" * 64,
            "phase_a_injuries_sha256": "3" * 64,
            "library_versions": {
                "lightgbm": "4.7.0",
                "numpy": "2.0.0",
                "pandas": "2.0.0",
                "scikit-learn": "1.0.0",
            },
            "pbp": [pbp_row],
        },
        "warmup": {
            "first_season": 2015,
            "warmup_season": 2016,
            "closed_seasons": [2016, 2017],
            "closed_seasons_starts_at": 2016,
            "n_2015_schedule_games": 2,
            "n_2015_played": 2,
            "n_2015_team_games": 4,
            "n_2016plus_compared": 2,
            "ratings_move_without_2015": True,
            "kf_margin_n_diff_without_2015": 2,
            "kf_margin_max_abs_without_2015": 1.5,
            "gbm_train_2016_week1_includes_2015_rows": 2,
            "pin_2015_hash": True,
            "rating_diffs": [
                {
                    "column": "elo_diff",
                    "n_diff": 2,
                    "n_total": 2,
                    "max_abs": 10.0,
                    "worst_game_id": "g",
                }
            ],
        },
        "schedules": {
            "schedules_sha256": "2" * 64,
            "schedules_rows": 1,
            "match_e2_file": True,
            "e2_schedules_sha256": "2" * 64,
            "match_phase_a_file": True,
            "phase_a_schedules_sha256": "2" * 64,
            "consumed_hash": "4" * 64,
            "hard_parity_hash": "5" * 64,
            "consumed_missing": [],
            "consumed_present": ["game_id"],
            "unconsumed_columns": [],
            "cache_commit": DIAG.CACHE_COMMIT,
            "cache_git_log": ["abc commit"],
            "baseline_json_git_log": ["def json"],
            "src_tree_now": "now",
            "src_tree_at_cache": "then",
            "src_tree_changed": True,
            "build_py_changed": True,
            "gbm_py_changed": True,
            "pipeline_py_changed": True,
            "load_py_changed": False,
            "feature_columns_unchanged_since_cache": True,
            "uv_lock_existed_at_cache_commit": False,
            "requires_python_at_cache": 'requires-python = ">=3.11"',
            "requires_python_now": 'requires-python = ">=3.12"',
            "lineage_commits": ["c777fdc feat"],
        },
        "baseline": {
            "n_cached": 2761,
            "n_fresh": 2761,
            "dup_cached": 0,
            "dup_fresh": 0,
            "n_merged": 2761,
            "n_score_cached": 2133,
            "n_score_fresh": 2133,
            "score_ids_equal": True,
            "score_ids_sha256": "6" * 64,
            "origin_score_ids_sha256": "6" * 64,
            "walk_forward": "ensemblitz.baseline.walk_forward",
            "gate_metrics": "ensemblitz.baseline.gate_metrics",
            "ensemble_called": True,
            "hard_parity": True,
            "diffs": [
                {
                    "column": "market_prob",
                    "n_diff": 0,
                    "max_abs": 0.0,
                    "worst_game_id": None,
                    "cached": None,
                    "fresh": None,
                }
            ],
            "gate_rows": [
                {
                    "source": "ens",
                    "metric": "log_loss",
                    "origin_main": 0.61,
                    "cached_restack": 0.61,
                    "fresh": 0.61,
                    "delta_fresh_minus_origin": 0.0,
                    "tolerance": 0.0015,
                    "within_tolerance": True,
                }
            ],
            "lgbm_margin_n_diff": 1,
            "lgbm_margin_by_season": {2016: {"n_diff": 1, "max_abs": 0.5, "worst_game_id": "g"}},
            "lgbm_margin_worst": [
                {
                    "game_id": "g",
                    "season": 2016,
                    "week": 1,
                    "cached": 1.0,
                    "fresh": 1.5,
                    "abs": 0.5,
                }
            ],
        },
        "write_order": {
            "write_pbp_manifest_line": 309,
            "full_diagnostics_line": 321,
            "gate_metrics_line": 324,
            "writes_manifest_before_diagnostics": True,
            "writes_manifest_before_gate": True,
            "closed_seasons_omits_2015": True,
            "hashes_current_cache_not_fresh": True,
            "full_mode_does_not_rewrite_cache": True,
            "snippet": ["309: write", "321: diag"],
            "checklist": ["write after diagnostics"],
        },
    }
    text = DIAG.render(doc)
    assert "\u2014" not in text
    assert "\u2013" not in text
    for heading in (
        "## 1. Input provenance snapshot",
        "## 2. 2015 warm-up check",
        "## 3. Schedules isolation and code lineage",
        "## 4. Full baseline path including real ensemble",
        "## 5. Manifest write-order pitfall",
    ):
        assert heading in text
    assert "real `Ensemble` called: `true`" in text


def test_protected_paths_are_not_outputs():
    assert DIAG.OUT.name == "pbp-vintage-phase-b-prep.md"
    assert DIAG.CACHE.name == "baseline_components.parquet"
    assert "reports" not in str(DIAG.OUT)
    src = (ROOT / "scripts/diag_pbp_vintage_phase_b_prep.py").read_text()
    assert "odds" not in src.lower() or "odds_api_calls" in src
    assert "The Odds API" not in src or "Does not call The Odds API" in src


def test_closed_seasons_helper_starts_at_warmup():
    cb = DIAG.load_check_baseline()
    closed = list(cb.closed_seasons())
    assert closed[0] == 2015
    assert 2015 in closed
    assert closed[-1] == 2025
