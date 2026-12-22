"""Offline unit tests for Open-Meteo HTTP 429 retry and bounded exponential backoff."""

from __future__ import annotations

import io
import urllib.error
from datetime import UTC, datetime
from email.message import Message

import pytest

from ensemblitz.pit import fetch
from test_pit_fixtures import NOW, no_network, weather_body  # noqa: F401

pytestmark = pytest.mark.usefixtures("no_network")

KICKOFF = datetime(2026, 12, 13, 18, 0, 0, tzinfo=UTC)


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *_exc) -> None:
        return None


def _http_error(code: int, msg: str, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(
        url=fetch.OPEN_METEO_URL,
        code=code,
        msg=msg,
        hdrs=headers,
        fp=io.BytesIO(b""),
    )


def test_retry_after_seconds_parses_delta_http_date_and_invalid():
    assert fetch.retry_after_seconds("5") == 5.0
    assert fetch.retry_after_seconds(" 2.5 ") == 2.5
    assert fetch.retry_after_seconds("-3") == 0.0
    assert fetch.retry_after_seconds("Tue, 08 Dec 2026 22:00:07 GMT", now=NOW) == 7.0
    assert fetch.retry_after_seconds("Tue, 08 Dec 2026 21:59:00 GMT", now=NOW) == 0.0
    assert fetch.retry_after_seconds("") is None
    assert fetch.retry_after_seconds("not-a-date") is None
    assert fetch.retry_after_seconds(None) is None


def test_fetch_weather_retries_429_with_exponential_backoff_and_succeeds():
    payload = weather_body()
    sleeps: list[float] = []
    calls = {"n": 0}

    def fake_open(_req, timeout=None):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise _http_error(429, "Too Many Requests")
        return _FakeResponse(payload)

    got = fetch.fetch_weather(
        39.05,
        -94.48,
        KICKOFF,
        opener=fake_open,
        sleep=sleeps.append,
        max_retries=4,
        backoff_base_s=1.0,
        max_wait_s=30.0,
    )
    assert got == payload
    assert calls["n"] == 3
    assert sleeps == [1.0, 2.0]


def test_fetch_weather_honours_retry_after_within_max_wait():
    payload = weather_body()
    sleeps: list[float] = []
    calls = {"n": 0}

    def fake_open(_req, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _http_error(429, "Too Many Requests", retry_after="5")
        if calls["n"] == 2:
            raise _http_error(429, "Too Many Requests", retry_after="30")
        return _FakeResponse(payload)

    got = fetch.fetch_weather(
        39.05,
        -94.48,
        KICKOFF,
        opener=fake_open,
        sleep=sleeps.append,
        max_retries=4,
        backoff_base_s=1.0,
        max_wait_s=30.0,
    )
    assert got == payload
    assert calls["n"] == 3
    assert sleeps == [5.0, 30.0]


def test_fetch_weather_raises_immediately_when_retry_after_exceeds_max_wait():
    sleeps: list[float] = []
    calls = {"n": 0}

    def fake_open(_req, timeout=None):
        calls["n"] += 1
        raise _http_error(429, "Too Many Requests", retry_after="120")

    with pytest.raises(urllib.error.HTTPError) as exc_info:
        fetch.fetch_weather(
            39.05,
            -94.48,
            KICKOFF,
            opener=fake_open,
            sleep=sleeps.append,
            max_retries=4,
            backoff_base_s=1.0,
            max_wait_s=30.0,
        )
    assert exc_info.value.code == 429
    assert calls["n"] == 1
    assert sleeps == []


def test_fetch_weather_raises_429_when_retries_exhausted():
    sleeps: list[float] = []
    calls = {"n": 0}

    def always_429(_req, timeout=None):
        calls["n"] += 1
        raise _http_error(429, "Too Many Requests")

    with pytest.raises(urllib.error.HTTPError) as exc_info:
        fetch.fetch_weather(
            39.05,
            -94.48,
            KICKOFF,
            opener=always_429,
            sleep=sleeps.append,
            max_retries=4,
            backoff_base_s=1.0,
            max_wait_s=30.0,
        )
    assert exc_info.value.code == 429
    assert calls["n"] == 5
    assert sleeps == [1.0, 2.0, 4.0, 8.0]


def test_fetch_weather_does_not_retry_non_429_http_errors():
    sleeps: list[float] = []
    calls = {"n": 0}

    def fail_500(_req, timeout=None):
        calls["n"] += 1
        raise _http_error(500, "Internal Server Error")

    with pytest.raises(urllib.error.HTTPError) as exc_info:
        fetch.fetch_weather(39.05, -94.48, KICKOFF, opener=fail_500, sleep=sleeps.append)
    assert exc_info.value.code == 500
    assert calls["n"] == 1
    assert sleeps == []
