"""Append-only per-attempt execution log for pit capture. Offline, tmp_path only."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import timedelta
from pathlib import Path

import pytest

from ensemblitz.pit import constants as K
from ensemblitz.pit.capture import (
    EXECUTION_STATUSES,
    append_execution_log,
    execution_log_path,
    run_capture,
)
from test_pit_fixtures import (
    GAME_A,
    GAME_B,
    NOW,
    FakeFetchers,
    injuries_df,
    no_network,  # noqa: F401
)

pytestmark = pytest.mark.usefixtures("no_network")

ROOT = Path(__file__).resolve().parents[1]
REPO_LOG = ROOT / "pit" / "2026" / "execution_log.jsonl"


def _run(tmp_path, *, now=NOW, fail_soft=None, fetchers=None, out_dir=None, **kw):
    pit = out_dir if out_dir is not None else tmp_path / "pit"
    fakes = fetchers or FakeFetchers()
    kwargs = {
        "out_dir": pit,
        "raw_dir": tmp_path / "raw",
        "fetchers": fakes.build(**kw),
        "now": now,
    }
    if fail_soft is not None:
        kwargs["fail_soft"] = fail_soft
    result = run_capture(2026, 14, **kwargs)
    return result, pit


def _rows(pit: Path) -> list[dict]:
    path = pit / "2026" / "execution_log.jsonl"
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    return [json.loads(line) for line in text.splitlines()]


def _payloads(pit: Path) -> list[Path]:
    return [p for p in pit.rglob("*") if p.is_file() and p.name != "execution_log.jsonl"]


def test_written_records_artifact_and_sha256(tmp_path):
    result, pit = _run(tmp_path)
    assert not result.failures
    rows = {row["source"]: row for row in _rows(pit)}
    assert [rows[name]["status"] for name in ("injury", "starting_qb", "weather")] == [
        "written",
        "written",
        "written",
    ]
    injury = rows["injury"]
    artifact = pit / injury["artifact_path"]
    assert artifact.is_file()
    assert injury["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert injury["game_id"] is None
    assert injury["error"] is None and injury["reason"] is None
    assert injury["fail_soft"] is False
    assert injury["attempted_at_utc"] == "2026-12-08T22:00:00Z"
    assert not REPO_LOG.exists()


def test_unchanged_leaves_the_artifact_byte_identical(tmp_path):
    _, pit = _run(tmp_path)
    before = {p.relative_to(pit).as_posix(): p.read_bytes() for p in _payloads(pit)}
    result, _ = _run(tmp_path, now=NOW + timedelta(hours=6))
    assert result.written == []
    assert sorted(result.unchanged) == ["injury", "starting_qb", "weather"]
    after = {p.relative_to(pit).as_posix(): p.read_bytes() for p in _payloads(pit)}
    assert after == before
    second = [row for row in _rows(pit) if row["attempted_at_utc"] == "2026-12-09T04:00:00Z"]
    assert {row["source"]: row["status"] for row in second} == {
        "injury": "unchanged",
        "starting_qb": "unchanged",
        "weather": "unchanged",
    }
    assert all(row["artifact_path"] is None and row["sha256"] is None for row in second)


@pytest.mark.parametrize("fail_soft", [False, True])
def test_failed_source_is_logged_and_does_not_abort_the_rest(tmp_path, fail_soft):
    result, pit = _run(
        tmp_path,
        fail_soft=fail_soft,
        fetchers=FakeFetchers(injuries=TimeoutError("nflverse timed out")),
    )
    assert "TimeoutError: nflverse timed out" in result.failures["injury"]
    assert not any(path.parent.name == "injury" for path in result.written)
    assert sorted(path.parent.name for path in result.written) == ["starting_qb", "weather"]
    rows = _rows(pit)
    injury = [row for row in rows if row["source"] == "injury"]
    assert len(injury) == 1
    assert injury[0]["status"] == "failed"
    assert injury[0]["fail_soft"] is fail_soft
    assert injury[0]["error"] == "TimeoutError: nflverse timed out"
    assert injury[0]["artifact_path"] is None and injury[0]["sha256"] is None
    assert {row["source"] for row in rows if row["status"] == "written"} == {
        "starting_qb",
        "weather",
    }


def test_unavailable_is_distinct_from_failed(tmp_path):
    empty = injuries_df().iloc[0:0]
    result, pit = _run(tmp_path, injuries=empty)
    assert result.failures == {}
    assert not any(path.parent.name == "injury" for path in result.written)
    injury = next(row for row in _rows(pit) if row["source"] == "injury")
    assert injury["status"] == "unavailable"
    assert injury["error"] is None
    assert injury["reason"] == "source returned no records"
    assert injury["artifact_path"] is None
    assert any(row["source"] == "weather" and row["status"] == "written" for row in _rows(pit))


def test_weather_beyond_horizon_is_skipped(tmp_path):
    result, pit = _run(tmp_path, now=NOW - timedelta(days=12))
    assert result.failures == {}
    assert not any(path.parent.name == "weather" for path in _payloads(pit))
    weather = [row for row in _rows(pit) if row["source"] == "weather"]
    assert len(weather) == 1
    assert weather[0]["status"] == "skipped"
    assert weather[0]["reason"] == "no venue or beyond forecast horizon"
    assert weather[0]["artifact_path"] is None and weather[0]["error"] is None


def test_post_kickoff_writes_no_capture_payload(tmp_path):
    result, pit = _run(tmp_path, now=NOW.replace(day=14, hour=3))
    assert result.written == []
    assert result.post_kickoff == [GAME_A, GAME_B]
    assert result.skipped
    assert _payloads(pit) == []
    rows = _rows(pit)
    blocked = [row for row in rows if row["status"] == "post_kickoff"]
    assert [row["game_id"] for row in blocked] == [GAME_A, GAME_B]
    assert all(row["artifact_path"] is None and row["sha256"] is None for row in blocked)
    assert all(row["error"] is None for row in blocked)
    skipped = [row for row in rows if row["status"] == "skipped"]
    assert len(skipped) == 1 and skipped[0]["game_id"] is None
    assert skipped[0]["reason"] == "no game in this week is still before kickoff"


def test_consecutive_runs_keep_earlier_log_bytes(tmp_path):
    _, pit = _run(tmp_path)
    log = pit / "2026" / "execution_log.jsonl"
    first = log.read_bytes()
    assert first.endswith(b"\n")
    _run(tmp_path, now=NOW + timedelta(hours=6))
    second = log.read_bytes()
    assert second.startswith(first)
    assert second[len(first) :]
    assert log.read_bytes()[: len(first)] == first


def test_unknown_status_raises_and_writes_nothing(tmp_path):
    path = tmp_path / "season" / "execution_log.jsonl"
    with pytest.raises(ValueError, match="unknown pit execution status"):
        append_execution_log(path, {"status": "partial"})
    assert not path.exists()
    assert "partial" not in EXECUTION_STATUSES
    assert {
        "written",
        "unchanged",
        "failed",
        "unavailable",
        "skipped",
        "post_kickoff",
    } == EXECUTION_STATUSES


def test_default_log_path_resolves_inside_the_pit_root(tmp_path, monkeypatch):
    pit = tmp_path / "pit"
    monkeypatch.setattr(K, "PIT_DIR", pit)
    assert execution_log_path(K.PIT_DIR, 2026) == pit / "2026" / "execution_log.jsonl"
    result = run_capture(
        2026,
        14,
        raw_dir=tmp_path / "raw",
        fetchers=FakeFetchers().build(),
        now=NOW,
    )
    assert result.written
    log = pit / "2026" / "execution_log.jsonl"
    assert log.is_file()
    assert log.is_relative_to(pit)
    assert not REPO_LOG.exists()


def test_omitted_fail_soft_follows_process_argv_and_explicit_argument_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ensemblitz", "pit-capture", "--fail-soft"])
    _, pit = _run(tmp_path, fetchers=FakeFetchers(injuries=TimeoutError("nflverse timed out")))
    injury = next(row for row in _rows(pit) if row["source"] == "injury")
    assert injury["status"] == "failed" and injury["fail_soft"] is True

    _, other = _run(
        tmp_path / "explicit",
        fail_soft=False,
        fetchers=FakeFetchers(injuries=TimeoutError("nflverse timed out")),
    )
    forced = next(row for row in _rows(other) if row["source"] == "injury")
    assert forced["status"] == "failed" and forced["fail_soft"] is False
