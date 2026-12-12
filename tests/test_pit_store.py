"""Append-only storage, duplicate suppression, guardrails and the capture run."""

from __future__ import annotations

import hashlib
from datetime import timedelta

import pytest

from ensemblitz.pit import ForwardOnlyError, run_capture, store
from ensemblitz.pit import constants as K
from ensemblitz.pit import normalize as N
from ensemblitz.pit.normalize import sha256_hex
from test_pit_fixtures import (
    GAME_A,
    GAME_B,
    NOW,
    FakeFetchers,
    depth_df,
    injuries_df,
    no_network,  # noqa: F401
    schedule_df,
    weather_body,
)

pytestmark = pytest.mark.usefixtures("no_network")


def tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != "execution_log.jsonl"
    }


def capture(tmp_path, now=NOW, fakes=None, **kw):
    fakes = fakes or FakeFetchers()
    result = run_capture(
        2026,
        14,
        out_dir=tmp_path / "pit",
        raw_dir=tmp_path / "raw",
        fetchers=fakes.build(**kw),
        now=now,
    )
    return result


def test_first_capture_writes_one_file_per_record_type_and_raw_outside_pit(tmp_path):
    result = capture(tmp_path)
    assert result.failures == {}
    names = sorted(p.relative_to(tmp_path / "pit").parts[2] for p in result.written)
    assert names == ["injury", "starting_qb", "weather"]
    for path in result.written:
        assert path.suffix == ".jsonl" and path.name == "20261208T220000Z.jsonl"
        assert not path.is_relative_to(tmp_path / "raw")
    pit_files = tree(tmp_path / "pit")
    assert all(name.endswith(".jsonl") for name in pit_files)
    raw_files = tree(tmp_path / "raw")
    assert raw_files and all(name.endswith(".json") for name in raw_files)
    for name, data in raw_files.items():
        assert name.split("/")[-1] == f"{hashlib.sha256(data).hexdigest()}.json"


def test_every_record_links_to_a_stored_raw_artifact_by_sha(tmp_path):
    capture(tmp_path)
    raw_hashes = {n.split("/")[-1][:-5] for n in tree(tmp_path / "raw")}
    count = 0
    for path in (tmp_path / "pit").rglob("*.jsonl"):
        if path.name == "execution_log.jsonl":
            continue
        for rec in store.read_records(path):
            assert rec["raw_sha256"] in raw_hashes
            count += 1
    assert count > 10


def test_repeat_run_with_unchanged_upstream_writes_nothing(tmp_path):
    capture(tmp_path)
    before_pit, before_raw = tree(tmp_path / "pit"), tree(tmp_path / "raw")
    later = capture(tmp_path, now=NOW + timedelta(hours=6))
    assert later.written == []
    assert sorted(later.unchanged) == ["injury", "starting_qb", "weather"]
    assert tree(tmp_path / "pit") == before_pit
    assert tree(tmp_path / "raw") == before_raw


def test_changed_upstream_appends_a_new_file_and_never_edits_old_ones(tmp_path):
    capture(tmp_path)
    before = tree(tmp_path / "pit")
    inj = injuries_df()
    inj.loc[inj["full_name"] == "Patrick Mahomes", "report_status"] = "Out"
    inj.loc[inj["week"] == 13, "report_status"] = "Doubtful"
    later = capture(tmp_path, now=NOW + timedelta(hours=6), injuries=inj)
    assert [p.parent.name for p in later.written] == ["injury"]
    new = later.written[0]
    assert new.name == "20261209T040000Z.jsonl"
    after = tree(tmp_path / "pit")
    for name, data in before.items():
        assert after[name] == data
    assert len(after) == len(before) + 1
    recs = store.read_records(new)
    assert {r["game_id"] for r in recs} == {GAME_A}
    assert {
        r["payload"]["injury_status"] for r in recs if r["payload"]["gsis_id"] == "00-0033873"
    } == {"out"}


def test_weather_change_in_one_game_writes_only_that_game(tmp_path):
    capture(tmp_path)

    class Weather(FakeFetchers):
        def build(self, **kw):
            f = super().build(**kw)
            return f.__class__(
                schedule=f.schedule,
                injuries=f.injuries,
                depth_charts=f.depth_charts,
                weather=lambda lat, lon, ko: weather_body(temp=30.0 if lat > 39.5 else 41.5),
            )

    later = capture(tmp_path, now=NOW + timedelta(hours=6), fakes=Weather())
    assert [p.parent.name for p in later.written] == ["weather"]
    games = {r["game_id"] for r in store.read_records(later.written[0])}
    assert games == {GAME_B}


def test_existing_capture_file_is_never_overwritten(tmp_path):
    capture(tmp_path)
    path = next((tmp_path / "pit").rglob("weather/*.jsonl"))
    original = path.read_bytes()
    g = N.games_for_week(schedule_df(), 2026, 14)[0]
    body = weather_body(temp=10.0)
    per_game = {g.game_id: ([N.normalize_weather(g, body, NOW)], body)}
    with pytest.raises(FileExistsError):
        store.append_capture(tmp_path / "pit", tmp_path / "raw", "weather", 2026, 14, NOW, per_game)
    assert path.read_bytes() == original


def test_post_kickoff_games_are_not_captured(tmp_path):
    after_a = NOW.replace(day=13, hour=18, minute=0) + timedelta(minutes=5)
    result = capture(tmp_path, now=after_a)
    assert result.post_kickoff == [GAME_A]
    for path in (tmp_path / "pit").rglob("*.jsonl"):
        if path.name == "execution_log.jsonl":
            continue
        assert {r["game_id"] for r in store.read_records(path)} == {GAME_B}
        assert all(r["captured_at_utc"] <= r["kickoff_utc"] for r in store.read_records(path))
    all_started = NOW.replace(day=14, hour=3)
    fresh = capture(tmp_path / "second", now=all_started)
    assert fresh.written == [] and fresh.skipped
    payloads = [
        p
        for p in (tmp_path / "second" / "pit").rglob("*")
        if p.is_file() and p.name != "execution_log.jsonl"
    ]
    assert payloads == []


def test_invalid_record_is_refused_and_nothing_is_written(tmp_path):
    from test_pit_fixtures import injury_record

    rec = injury_record()
    rec["captured_at_utc"] = "2026-12-13T19:00:00Z"
    with pytest.raises(store.InvalidRecordError):
        store.append_capture(
            tmp_path / "pit", tmp_path / "raw", "injury", 2026, 14, NOW, {GAME_A: ([rec], b"{}")}
        )
    assert not (tmp_path / "pit").exists() and not (tmp_path / "raw").exists()


def test_size_guardrail(tmp_path, monkeypatch):
    from test_pit_fixtures import injury_record

    monkeypatch.setattr(K, "MAX_FILE_BYTES", 100)
    with pytest.raises(store.GuardrailError):
        store.append_capture(
            tmp_path / "pit",
            tmp_path / "raw",
            "injury",
            2026,
            14,
            NOW,
            {GAME_A: ([injury_record()], b"{}")},
        )
    assert not (tmp_path / "pit").exists()


def test_forward_only_guard_blocks_pre_week_14_and_writes_nothing(tmp_path):
    fakes = FakeFetchers()
    for season, week in [(2026, 13), (2026, 1), (2025, 14), (2018, 1)]:
        with pytest.raises(ForwardOnlyError):
            run_capture(
                season,
                week,
                out_dir=tmp_path / "pit",
                raw_dir=tmp_path / "raw",
                fetchers=fakes.build(),
                now=NOW,
            )
    assert fakes.calls == {}
    assert not (tmp_path / "pit").exists()


def test_weather_beyond_forecast_horizon_is_skipped_without_failure(tmp_path):
    early = NOW - timedelta(days=12)
    result = capture(tmp_path, now=early)
    assert result.failures == {}
    assert sorted(p.parent.name for p in result.written) == ["injury"]


def test_sha256_hex_matches_hashlib():
    assert sha256_hex(b"abc") == hashlib.sha256(b"abc").hexdigest()
    assert sha256_hex(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_depth_fixture_is_not_mutated_by_capture(tmp_path):
    depth = depth_df()
    before = depth.copy()
    capture(tmp_path, depth=depth)
    assert depth.equals(before)
