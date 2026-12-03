"""pit.v1 schema: envelope, per-record-type payloads, forward-only and temporal rules."""

from __future__ import annotations

import copy
import json

import pytest

from ensemblitz.pit import (
    ForwardOnlyError,
    assert_forward_only,
    is_forward_only,
    validate_record,
)
from ensemblitz.pit import constants as K
from ensemblitz.pit.validate import schema_errors
from test_pit_fixtures import (
    injury_record,
    no_network,  # noqa: F401
    qb_record,
    weather_record,
)

pytestmark = pytest.mark.usefixtures("no_network")


def test_schema_file_and_paths_are_the_contract_ones():
    assert K.SCHEMA_PATH.name == "pit_capture.v1.schema.json"
    assert K.SCHEMA_PATH.parent.name == "schemas"
    assert K.SCHEMA_PATH.is_file()
    assert K.PIT_DIR.name == "pit"
    assert K.RAW_DIR.parts[-2:] == ("data", "pit_raw")
    assert (K.PIT_DIR / ".gitkeep").is_file()
    schema = json.loads(K.SCHEMA_PATH.read_text())
    assert schema["properties"]["schema_version"] == {"const": "pit.v1"}
    assert "team" not in schema["properties"]
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("make", [injury_record, qb_record, weather_record])
def test_valid_records_pass(make):
    assert validate_record(make()) == []


def test_team_required_on_injury_and_starting_qb():
    for make in (injury_record, qb_record):
        rec = make()
        del rec["payload"]["team"]
        assert validate_record(rec), make.__name__
        rec = make()
        rec["payload"]["team"] = None
        assert validate_record(rec), make.__name__


def test_team_rejected_on_weather_and_in_the_envelope():
    rec = weather_record()
    rec["payload"]["team"] = "KC"
    assert any("unexpected field 'team'" in e for e in validate_record(rec))
    rec = injury_record()
    rec["team"] = "KC"
    assert any("unexpected field 'team'" in e for e in validate_record(rec))


def test_cross_type_field_mixing_is_rejected():
    rec = injury_record()
    rec["payload"]["starter_status"] = "projected"
    assert validate_record(rec)
    rec = qb_record()
    rec["payload"]["injury_status"] = "out"
    assert validate_record(rec)
    rec = qb_record()
    rec["record_type"] = "injury"
    assert validate_record(rec)
    rec = weather_record()
    rec["record_type"] = "injury"
    assert validate_record(rec)
    rec = injury_record()
    rec["payload"]["fields"] = {}
    assert validate_record(rec)


def test_published_null_is_valid_and_separate_from_captured():
    rec = injury_record()
    assert rec["published_at_utc"] is None
    assert validate_record(rec) == []
    rec["published_at_utc"] = "2026-12-08T10:00:00Z"
    assert validate_record(rec) == []
    assert rec["published_at_utc"] != rec["captured_at_utc"]
    rec["published_at_utc"] = "2026-12-08T23:00:00Z"
    assert any("published_at_utc is after captured_at_utc" in e for e in validate_record(rec))
    rec["published_at_utc"] = "not a time"
    assert validate_record(rec)
    rec = injury_record()
    del rec["published_at_utc"]
    assert any("published_at_utc" in e for e in validate_record(rec))


@pytest.mark.parametrize(
    ("field", "good", "bad"),
    [
        (
            "injury_status",
            ["out", "doubtful", "questionable", "ir", "inactive", None],
            ["Out", "healthy"],
        ),
        ("practice_status", ["DNP", "LP", "FP", None], ["dnp", "Full"]),
        ("depth_chart_order", [1, 3, None], [0, -1, 1.5, "1"]),
        ("gsis_id", ["00-0033873", None], ["0033873", "", "00-003387X"]),
    ],
)
def test_injury_normalized_enums_and_ids(field, good, bad):
    for value in good:
        assert validate_record(injury_record(**{field: value})) == [], value
    for value in bad:
        assert validate_record(injury_record(**{field: value})), value


def test_starting_qb_enums_and_position():
    for status in ("confirmed", "projected", "unknown"):
        assert validate_record(qb_record(starter_status=status)) == []
    assert validate_record(qb_record(starter_status="starter"))
    assert validate_record(qb_record(position="RB"))
    assert validate_record(qb_record(depth_chart_order=None)) == []


def test_weather_payload_rules():
    assert validate_record(weather_record(valid_at_utc=None)) == []
    assert validate_record(weather_record(observation_type="observation")) == []
    assert validate_record(weather_record(observation_type="guess"))
    rec = weather_record()
    rec["payload"]["fields"]["humidity"] = 50
    assert validate_record(rec)
    rec = weather_record()
    rec["payload"]["units"]["temperature"] = "K"
    assert validate_record(rec)
    rec = weather_record()
    del rec["payload"]["units"]
    assert validate_record(rec)
    rec = weather_record()
    rec["payload"]["fields"]["temperature"] = float("nan")
    assert any("NaN" in e for e in validate_record(rec))
    rec = weather_record()
    rec["payload"]["fields"]["temperature"] = None
    assert validate_record(rec) == []


def test_envelope_is_strict():
    rec = injury_record()
    rec["extra"] = 1
    assert validate_record(rec)
    for key in list(injury_record()):
        rec = injury_record()
        del rec[key]
        assert validate_record(rec), key
    rec = injury_record()
    rec["payload"]["extra"] = 1
    assert validate_record(rec)
    rec = injury_record()
    rec["source"] = ""
    assert validate_record(rec)
    rec = injury_record()
    rec["schema_version"] = "pit.v2"
    assert validate_record(rec)


@pytest.mark.parametrize("bad", ["ABC", "A" * 64, "g" * 64, "a" * 63, "a" * 65])
def test_raw_sha256_is_lowercase_hex64(bad):
    rec = injury_record()
    rec["raw_sha256"] = bad
    assert validate_record(rec)


def test_forward_only_season_week_rules():
    cases = [(2018, 1, False), (2025, 18, False), (2026, 1, False), (2026, 13, False)]
    cases += [(2026, 14, True), (2026, 18, True), (2027, 1, True)]
    for season, week, expected in cases:
        assert is_forward_only(season, week) is expected, (season, week)
    assert_forward_only(2026, 14)
    with pytest.raises(ForwardOnlyError):
        assert_forward_only(2026, 13)
    with pytest.raises(ForwardOnlyError):
        assert_forward_only(2025, 22)


def test_schema_rejects_pre_week_14_and_pre_2026_records():
    rec = injury_record()
    rec["week"], rec["game_id"] = 13, "2026_13_BUF_KC"
    assert any("below 14" in e for e in schema_errors(rec))
    rec = injury_record()
    rec["season"], rec["game_id"] = 2025, "2025_14_BUF_KC"
    assert any("below 2026" in e for e in schema_errors(rec))
    rec = injury_record()
    rec["season"], rec["week"], rec["game_id"] = 2027, 1, "2027_01_BUF_KC"
    assert validate_record(rec) == []


def test_kickoff_and_cutoff_temporal_rules():
    rec = injury_record()
    rec["captured_at_utc"] = "2026-12-13T18:00:01Z"
    errors = validate_record(rec)
    assert any("not a valid pre-kickoff capture" in e for e in errors)
    rec = injury_record()
    rec["cutoff_utc"] = "2026-12-13T18:00:01Z"
    assert any("cutoff_utc is later than kickoff_utc" in e for e in validate_record(rec))
    rec = injury_record()
    rec["captured_at_utc"] = "2026-12-13T17:59:59Z"
    assert validate_record(rec) == []


def test_identity_rules():
    rec = injury_record()
    rec["game_id"] = "2026_15_BUF_KC"
    assert any("does not match season" in e for e in validate_record(rec))
    rec = injury_record(team="MIA")
    assert any("team is not one of the two teams" in e for e in validate_record(rec))
    rec = weather_record(valid_at_utc="2026-12-15T18:00:00Z")
    assert any("more than 12 hours" in e for e in validate_record(rec))


def test_validate_does_not_mutate_input():
    rec = injury_record()
    before = copy.deepcopy(rec)
    validate_record(rec)
    assert rec == before


@pytest.mark.parametrize(
    "bad_ts",
    ["2026-99-99T99:99:99Z", "2026-02-30T12:00:00Z", "2026-12-08T25:00:00Z"],
)
def test_impossible_timestamps_return_validation_errors(bad_ts):
    for field in ("captured_at_utc", "kickoff_utc", "cutoff_utc", "published_at_utc"):
        rec = injury_record()
        rec[field] = bad_ts
        errors = validate_record(rec)
        assert any("invalid UTC timestamp" in e for e in errors), (field, bad_ts, errors)
    rec = weather_record(valid_at_utc=bad_ts)
    errors = validate_record(rec)
    assert any("invalid UTC timestamp" in e for e in errors), (bad_ts, errors)
