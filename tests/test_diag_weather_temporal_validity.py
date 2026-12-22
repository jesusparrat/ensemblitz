"""Offline tests for the weather temporal-validity diagnostic (synthetic data, no nflverse)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_weather_temporal_validity", ROOT / "scripts/diag_weather_temporal_validity.py"
)
DIAG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(DIAG)


def _game(**kwargs) -> dict:
    row = {
        "game_id": "2026_01_BUF_MIA",
        "season": 2026,
        "week": 1,
        "gameday": "2026-09-10",
        "gametime": "13:00",
        "home_team": "MIA",
        "away_team": "BUF",
        "location": "Home",
        "result": 3.0,
        "roof": "outdoors",
        "temp": 70.0,
        "wind": 8.0,
        "home_score": 20,
        "away_score": 17,
    }
    row.update(kwargs)
    return row


def test_nan_is_not_observed_outdoor():
    assert DIAG.classify_weather("outdoors", None, None) == "outdoor_both_missing_filled_58_7"
    assert DIAG.classify_weather("open", float("nan"), float("nan")) == (
        "outdoor_both_missing_filled_58_7"
    )
    assert DIAG.classify_weather("outdoors", 70.0, 8.0) == "outdoor_observed"


def test_missing_roof_is_outdoor_and_gets_58_7():
    filled = DIAG.fill_weather(None, None, None)
    assert filled["dome"] == 0
    assert filled["temp"] == 58.0
    assert filled["wind"] == 7.0
    assert filled["weather_known"] == 0
    assert DIAG.classify_weather(None, None, None) == "outdoor_both_missing_filled_58_7"


def test_dome_overwrites_raw_reading_to_70_0():
    filled = DIAG.fill_weather("dome", 57.0, 4.0)
    assert filled == {"dome": 1, "temp": 70.0, "wind": 0.0, "weather_known": 1}
    closed = DIAG.fill_weather("closed", None, None)
    assert closed["temp"] == 70.0
    assert closed["wind"] == 0.0
    assert closed["weather_known"] == 0


def test_observed_defaults_stay_known():
    filled = DIAG.fill_weather("outdoors", 58.0, 7.0)
    assert filled["weather_known"] == 1
    assert filled["temp"] == 58.0
    assert filled["wind"] == 7.0


def test_weather_table_and_season_week_rates():
    raw = pd.DataFrame(
        [
            _game(game_id="2015_01_BUF_MIA", season=2015, week=1, temp=60.0, wind=5.0),
            _game(
                game_id="2015_01_NE_NYJ",
                season=2015,
                week=1,
                home_team="NYJ",
                away_team="NE",
                roof="dome",
                temp=None,
                wind=None,
            ),
            _game(
                game_id="2026_01_BUF_MIA",
                season=2026,
                week=1,
                temp=74.0,
                wind=6.0,
                result=7.0,
            ),
            _game(
                game_id="2026_05_CHI_GB",
                season=2026,
                week=5,
                home_team="GB",
                away_team="CHI",
                gameday="2026-10-04",
                temp=None,
                wind=None,
                result=1.0,
            ),
            _game(
                game_id="2026_16_HOU_PHI",
                season=2026,
                week=16,
                home_team="PHI",
                away_team="HOU",
                gameday="2026-12-25",
                roof=None,
                temp=None,
                wind=None,
                result=None,
                home_score=None,
                away_score=None,
            ),
        ]
    )
    flags = DIAG.weather_table(raw)
    hist = DIAG.season_row(flags, 2015)
    assert hist["n"] == 2
    assert hist["outdoor_observed"] == 1
    assert hist["dome_closed"] == 1
    live = DIAG.season_row(flags, 2026)
    assert live["n"] == 3
    assert live["played"] == 2
    assert live["unplayed"] == 1
    assert live["outdoor_observed"] == 1
    assert live["outdoor_both_missing"] == 2
    assert live["played_outdoor_missing"] == 1
    assert live["unplayed_outdoor_missing"] == 1
    assert live["roof_missing"] == 1
    week16 = DIAG.week_row_2026(flags, 16)
    assert week16["status"] == "unplayed"
    assert week16["outdoor_both_missing"] == 1
    assert week16["unplayed_outdoor_observed"] == 0
    week5 = DIAG.week_row_2026(flags, 5)
    assert week5["status"] == "completed"
    assert week5["played_outdoor_missing"] == 1


def test_json_ready_replaces_nan_and_dump_forbids_nan():
    payload = DIAG.json_ready({"x": float("nan"), "y": [1.0, float("inf")]})
    assert payload == {"x": None, "y": [1.0, None]}
    text = json.dumps(payload, allow_nan=False)
    assert "NaN" not in text


def test_source_contract_on_current_tree():
    code = DIAG.audit_code_path()
    assert code["feature_columns_false_weather"] == ["dome", "temp", "wind"]
    assert code["weather_known_in_model_inputs"] is False
    assert code["predict_reads_pit"] is False
    assert code["imputation"]["outdoor_missing"]["temp_f"] == 58.0
    cites = code["citations"]
    assert cites["build.py_temp_fill"]["line"] == 170
    assert cites["build.py_wind_fill"]["line"] == 171
    assert cites["build.py_weather_known"]["line"] == 173


def test_snapshot_and_pit_helpers(tmp_path: Path):
    pred = tmp_path / "predictions" / "2026"
    pred.mkdir(parents=True)
    (pred / "week16.json").write_text(
        json.dumps(
            {
                "week": 16,
                "generated_at_utc": "2026-12-22T14:41:32Z",
                "games": [
                    {"game_id": "a", "context": {"dome": True, "weather_known": False}},
                    {"game_id": "b", "context": {"dome": False, "weather_known": False}},
                    {"game_id": "c", "context": {"dome": False, "weather_known": True}},
                ],
            }
        )
    )
    snaps = DIAG.snapshot_accounting(pred)
    assert snaps["game_rows"] == 3
    assert snaps["dome"] == 1
    assert snaps["weather_unknown_outdoor"] == 1
    assert snaps["weather_known_outdoor"] == 1

    pit_dir = tmp_path / "pit" / "2026" / "week16" / "weather"
    pit_dir.mkdir(parents=True)
    (pit_dir / "20261222T144230Z.jsonl").write_text(
        json.dumps(
            {
                "game_id": "2026_16_BUF_DEN",
                "week": 16,
                "captured_at_utc": "2026-12-22T14:42:30Z",
                "source": "open-meteo:forecast",
                "payload": {
                    "observation_type": "forecast",
                    "fields": {"temperature": 48.3, "wind_speed": 1.4, "roof": "outdoors"},
                },
            }
        )
        + "\n"
    )
    rows = DIAG.load_pit_weather(tmp_path / "pit" / "2026")
    assert len(rows) == 1
    assert rows[0]["observation_type"] == "forecast"
    flags = pd.DataFrame(
        [
            {
                "game_id": "2026_16_BUF_DEN",
                "played": False,
                "roof": "outdoors",
                "temp": None,
                "wind": None,
                "dome": 0,
                "roof_missing": False,
            }
        ]
    )
    compared = DIAG.compare_pit(flags, rows)
    assert compared["present"] is True
    assert compared["latest_schedule_temp_present"] == 0
    assert compared["predict_reads_pit"] is False
    assert compared["outdoor_forecast_temp_mean"] == 48.3


def test_script_does_not_call_odds_api_or_write_protected_paths():
    src = (ROOT / "scripts/diag_weather_temporal_validity.py").read_text()
    assert "the-odds-api" not in src.lower()
    assert "The Odds API" in src
    assert DIAG.REPORT.name == "weather_temporal_validity.json"
    assert "src/" not in str(DIAG.REPORT)
