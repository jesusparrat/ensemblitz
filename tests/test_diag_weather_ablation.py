"""Offline tests for the weather ablation diagnostic (synthetic data, no nflverse)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ensemblitz.features.build import feature_columns
from ensemblitz.pipeline import _train_mask

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_weather_ablation", ROOT / "scripts/diag_weather_ablation.py"
)
DIAG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DIAG)


def test_arm_a_drops_temp_and_wind_keeps_dome():
    base = DIAG.arm_feature_columns("arm_a", False)
    mkt = DIAG.arm_feature_columns("arm_a", True)
    assert "dome" in base and "dome" in mkt
    assert "temp" not in base and "wind" not in base
    assert "temp" not in mkt and "wind" not in mkt
    assert base == [c for c in feature_columns(False) if c not in ("temp", "wind")]
    assert "spread_line" in mkt


def test_control_and_arm_b_keep_weather_columns():
    for arm in ("control", "arm_b"):
        cols = DIAG.arm_feature_columns(arm, False)
        assert cols == feature_columns(False)
        for name in ("dome", "temp", "wind"):
            assert name in cols


def test_arm_b_forces_outdoor_defaults_and_keeps_dome_fill():
    feats = pd.DataFrame(
        {
            "game_id": ["a", "b", "c"],
            "dome": [0, 0, 1],
            "temp": [12.0, 58.0, 70.0],
            "wind": [22.0, 7.0, 0.0],
        }
    )
    out = DIAG.apply_arm_weather(feats, "arm_b")
    assert list(out.loc[out["dome"] == 0, "temp"]) == [58.0, 58.0]
    assert list(out.loc[out["dome"] == 0, "wind"]) == [7.0, 7.0]
    assert float(out.loc[out["dome"] == 1, "temp"].iloc[0]) == 70.0
    assert float(out.loc[out["dome"] == 1, "wind"].iloc[0]) == 0.0
    control = DIAG.apply_arm_weather(feats, "control")
    pd.testing.assert_frame_equal(control, feats)


def test_missing_roof_is_outdoor_under_arm_b():
    from ensemblitz.features.build import _roof_dome

    assert _roof_dome(None) == 0
    feats = pd.DataFrame({"dome": [_roof_dome(None)], "temp": [41.0], "wind": [3.0]})
    out = DIAG.apply_arm_weather(feats, "arm_b")
    assert float(out["temp"].iloc[0]) == 58.0
    assert float(out["wind"].iloc[0]) == 7.0


def test_train_mask_excludes_week_w_and_later():
    df = pd.DataFrame(
        {
            "season": [2018, 2018, 2018, 2019],
            "week": [1, 2, 3, 1],
            "played": [True, True, True, True],
            "result": [3.0, -1.0, 7.0, 4.0],
        }
    )
    mask = _train_mask(df, 2018, 2)
    assert mask.tolist() == [True, False, False, False]


def test_gate_flags_worsening_beyond_tolerance():
    baseline = {
        "model_only": {"log_loss": 0.63, "brier": 0.22},
        "ens": {"log_loss": 0.61, "brier": 0.21},
    }
    worse = {
        "model_only": {"log_loss": 0.63 + 0.0016, "brier": 0.22},
        "ens": {"log_loss": 0.61, "brier": 0.21},
    }
    ok = {
        "model_only": {"log_loss": 0.63 + 0.0014, "brier": 0.22},
        "ens": {"log_loss": 0.61, "brier": 0.21},
    }
    assert DIAG.gate_vs_baseline(worse, baseline)["passes_existing_gate"] is False
    assert DIAG.gate_vs_baseline(ok, baseline)["passes_existing_gate"] is True


def test_verdict_requires_ci_below_zero_and_gate():
    def payload(ci, gate_ok):
        return {
            "paired": {
                "arm_a_minus_control": {"model_only": {"log_loss_ci95": ci}},
                "arm_b_minus_control": {"model_only": {"log_loss_ci95": [0.0, 0.1]}},
            },
            "gate_vs_adopted_baseline": {
                "arm_a": {"passes_existing_gate": gate_ok},
                "arm_b": {"passes_existing_gate": True},
            },
        }

    no_go = DIAG.verdict_from_results(payload([-0.001, 0.0002], True))
    assert no_go["label"] == "NO-GO keep as-is"
    assert no_go["authorizes_production_change"] is False
    go = DIAG.verdict_from_results(payload([-0.002, -0.0001], True))
    assert go["label"] == "GO for production PR on Arm A"
    assert go["authorizes_production_change"] is False
    blocked = DIAG.verdict_from_results(payload([-0.002, -0.0001], False))
    assert blocked["label"] == "NO-GO keep as-is"


def test_json_ready_replaces_nan_and_dump_forbids_nan():
    payload = DIAG.json_ready({"x": float("nan"), "y": [1.0, float("inf")]})
    assert payload == {"x": None, "y": [1.0, None]}
    text = json.dumps(payload, allow_nan=False)
    assert "NaN" not in text


def test_source_contract_on_current_tree():
    code = DIAG.assert_source_contract()
    assert code["weather_known_in_model_inputs"] is False
    assert code["fill_outdoor_missing"]["temp_f"] == 58.0
    assert "temp" not in code["arm_a_columns_false"]
    assert "dome" in code["arm_a_columns_false"]


def test_script_is_offline_and_writes_only_allowed_paths():
    src = (ROOT / "scripts/diag_weather_ablation.py").read_text()
    assert "the-odds-api" not in src.lower()
    assert "The Odds API" in src
    assert "does not download" in src
    assert DIAG.JSON_OUT.name == "weather_ablation.json"
    assert DIAG.MD_OUT.name == "weather-ablation.md"
    allowed = {p.resolve() for p in DIAG.ALLOWED_WRITES}
    assert DIAG.JSON_OUT.resolve() in allowed
    assert DIAG.MD_OUT.resolve() in allowed
    for path in DIAG.PROTECTED:
        assert path.resolve() not in allowed


def test_paired_delta_sign_on_identical_frames_is_zero():
    frame = pd.DataFrame(
        {
            "game_id": [f"g{i}" for i in range(8)],
            "season": [2018] * 8,
            "week": [1, 1, 2, 2, 3, 3, 4, 4],
            "result": [3.0, -2.0, 1.0, 4.0, -3.0, 6.0, 2.0, -1.0],
            "model_only_prob": [0.6, 0.4, 0.55, 0.7, 0.45, 0.8, 0.52, 0.33],
            "ens_prob": [0.62, 0.38, 0.57, 0.68, 0.44, 0.77, 0.51, 0.35],
        }
    )
    row = DIAG.paired_delta(frame, frame, "model_only")
    assert row["n"] == 8
    assert abs(row["log_loss"]) < 1e-15
    assert abs(row["brier"]) < 1e-15
    assert row["log_loss_ci95"][0] <= 0.0 <= row["log_loss_ci95"][1]


def test_slice_metrics_empty_mask():
    frame = pd.DataFrame(
        {
            "result": [1.0],
            "model_only_prob": [0.6],
            "ens_prob": [0.6],
        }
    )
    out = DIAG.slice_metrics(frame, np.array([False]))
    assert out == {"n": 0}
