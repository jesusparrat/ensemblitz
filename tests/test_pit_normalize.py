"""Deterministic normalization and raw hashing from fixture artifacts."""

from __future__ import annotations

import json

import pytest

from ensemblitz.pit import normalize as N
from ensemblitz.pit import validate_record
from test_pit_fixtures import (
    GAME_A,
    NOW,
    depth_df,
    injuries_df,
    no_network,  # noqa: F401
    schedule_df,
    weather_body,
)

pytestmark = pytest.mark.usefixtures("no_network")


def game(game_id=GAME_A):
    return next(g for g in N.games_for_week(schedule_df(), 2026, 14) if g.game_id == game_id)


def test_games_for_week_kickoff_is_eastern_converted_to_utc():
    g = game()
    assert (g.home, g.away) == ("KC", "BUF")
    assert N.fmt_utc(g.kickoff) == "2026-12-13T18:00:00Z"
    assert N.games_for_week(schedule_df(), 2026, 99) == []


def test_injury_normalization_maps_enums_and_gsis():
    records, raw = N.normalize_injuries(game(), injuries_df(), depth_df(), NOW)
    by_name = {r["payload"]["player_or_unit"]: r["payload"] for r in records}
    assert set(by_name) == {"Patrick Mahomes", "Josh Allen", "Out Player", "No Id Player"}
    assert by_name["Patrick Mahomes"]["injury_status"] == "questionable"
    assert by_name["Patrick Mahomes"]["practice_status"] == "LP"
    assert by_name["Josh Allen"]["injury_status"] is None
    assert by_name["Josh Allen"]["practice_status"] == "FP"
    assert by_name["Out Player"]["injury_status"] == "out"
    assert by_name["Out Player"]["practice_status"] == "DNP"
    assert by_name["No Id Player"]["gsis_id"] is None
    assert by_name["No Id Player"]["depth_chart_order"] is None
    assert by_name["Patrick Mahomes"]["depth_chart_order"] == 1
    assert by_name["Out Player"]["depth_chart_order"] == 2
    assert all(validate_record(r) == [] for r in records)
    assert all(r["published_at_utc"] is None for r in records)
    assert all(r["captured_at_utc"] == "2026-12-08T22:00:00Z" for r in records)
    assert N.sha256_hex(raw) == records[0]["raw_sha256"]
    assert {r["raw_sha256"] for r in records} == {N.sha256_hex(raw)}


def test_injury_rows_of_other_games_and_weeks_are_not_included():
    records, raw = N.normalize_injuries(game(), injuries_df(), None, NOW)
    names = {r["payload"]["player_or_unit"] for r in records}
    assert "Other Game" not in names
    rows = json.loads(raw)
    assert {r["week"] for r in rows} == {14}
    assert {r["team"] for r in rows} == {"KC", "BUF"}
    assert all(r["payload"]["depth_chart_order"] is None for r in records)


def test_normalization_is_deterministic_regardless_of_input_order():
    a = N.normalize_injuries(game(), injuries_df(), depth_df(), NOW)
    shuffled = injuries_df().sample(frac=1, random_state=3).reset_index(drop=True)
    depth = depth_df().sample(frac=1, random_state=5).reset_index(drop=True)
    b = N.normalize_injuries(game(), shuffled, depth, NOW)
    assert a == b
    assert [N.canonical_bytes(r) for r in a[0]] == [N.canonical_bytes(r) for r in b[0]]
    qa = N.normalize_starting_qb(game(), depth_df(), NOW)
    qb = N.normalize_starting_qb(game(), depth, NOW)
    assert qa == qb


def test_raw_sha256_is_the_hash_of_the_raw_bytes():
    body = weather_body()
    rec = N.normalize_weather(game(), body, NOW)
    assert rec["raw_sha256"] == N.sha256_hex(body)
    assert rec["raw_sha256"] != N.sha256_hex(weather_body(temp=50.0))
    _, raw_a = N.normalize_starting_qb(game(), depth_df(), NOW)
    recs, raw_b = N.normalize_starting_qb(game(), depth_df(), NOW)
    assert raw_a == raw_b
    assert {r["raw_sha256"] for r in recs} == {N.sha256_hex(raw_b)}


def test_starting_qb_uses_latest_snapshot_before_capture_only():
    records, raw = N.normalize_starting_qb(game(), depth_df(), NOW)
    names = {r["payload"]["player_or_unit"]: r for r in records}
    assert set(names) == {"Patrick Mahomes", "Backup QB", "Josh Allen"}
    assert "Future QB" not in names and "Old Starter" not in names
    assert names["Patrick Mahomes"]["payload"]["starter_status"] == "projected"
    assert names["Backup QB"]["payload"]["starter_status"] == "unknown"
    assert names["Backup QB"]["payload"]["depth_chart_order"] == 2
    assert all(r["payload"]["position"] == "QB" for r in records)
    assert all(r["published_at_utc"] is None for r in records)
    assert all(validate_record(r) == [] for r in records)
    raw_rows = json.loads(raw)
    raw_names = {r["player_name"] for r in raw_rows}
    assert {"Patrick Mahomes", "Backup QB", "Left Tackle", "Josh Allen", "Out Player"} == raw_names
    assert all(r["dt"] == "2026-12-08T07:00:00Z" for r in raw_rows)


def test_starting_qb_empty_when_depth_chart_has_no_snapshot_yet():
    depth = depth_df()
    depth["dt"] = "2026-12-20T00:00:00Z"
    assert N.normalize_starting_qb(game(), depth, NOW) == ([], b"")


def test_weather_record_picks_hour_nearest_kickoff_and_leaves_published_null():
    g = next(x for x in N.games_for_week(schedule_df(), 2026, 14) if x.game_id.endswith("NYJ"))
    assert N.fmt_utc(g.kickoff) == "2026-12-13T21:25:00Z"
    rec = N.normalize_weather(g, weather_body(), NOW)
    assert rec["payload"]["valid_at_utc"] == "2026-12-13T21:00:00Z"
    assert rec["published_at_utc"] is None
    assert rec["captured_at_utc"] == "2026-12-08T22:00:00Z"
    assert rec["payload"]["units"] == {
        "temperature": "F",
        "wind_speed": "mph",
        "wind_gusts": "mph",
        "precipitation_probability": "%",
        "precipitation": "mm",
    }
    assert rec["payload"]["fields"]["roof"] == "outdoors"
    assert "team" not in rec["payload"]
    assert validate_record(rec) == []


def test_weather_with_null_hour_values_stays_null_not_zero():
    doc = json.loads(weather_body())
    doc["hourly"]["wind_gusts_10m"][18] = None
    rec = N.normalize_weather(game(), json.dumps(doc).encode(), NOW)
    assert rec["payload"]["fields"]["wind_gusts"] is None
    assert validate_record(rec) == []


def test_weather_unknown_unit_or_missing_hour_raises():
    doc = json.loads(weather_body())
    doc["hourly_units"]["temperature_2m"] = "K"
    with pytest.raises(KeyError):
        N.normalize_weather(game(), json.dumps(doc).encode(), NOW)
    doc = json.loads(weather_body())
    doc["hourly"]["time"] = ["2026-12-14T00:00"]
    with pytest.raises(ValueError):
        N.normalize_weather(game(), json.dumps(doc).encode(), NOW)
