"""Shared offline fixtures for the pit.v1 tests. No network, no Odds API."""

from __future__ import annotations

import json
import socket
from datetime import UTC, datetime

import pandas as pd
import pytest

from ensemblitz.pit import fetch

NOW = datetime(2026, 12, 8, 22, 0, 0, tzinfo=UTC)
GAME_A = "2026_14_BUF_KC"
GAME_B = "2026_14_MIA_NYJ"
SHA = "a" * 64


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("pit tests must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def schedule_df() -> pd.DataFrame:
    rows = [
        (GAME_A, 14, "2026-12-13", "13:00", "BUF", "KC", "Arrowhead Stadium", "KAN00", "outdoors"),
        (GAME_B, 14, "2026-12-13", "16:25", "MIA", "NYJ", "MetLife Stadium", "NYC01", "outdoors"),
        (
            "2026_13_BUF_MIA",
            13,
            "2026-12-06",
            "13:00",
            "BUF",
            "MIA",
            "Hard Rock",
            "MIA00",
            "outdoors",
        ),
    ]
    return pd.DataFrame(
        {
            "game_id": [r[0] for r in rows],
            "season": 2026,
            "week": [r[1] for r in rows],
            "gameday": [r[2] for r in rows],
            "gametime": [r[3] for r in rows],
            "away_team": [r[4] for r in rows],
            "home_team": [r[5] for r in rows],
            "stadium": [r[6] for r in rows],
            "stadium_id": [r[7] for r in rows],
            "roof": [r[8] for r in rows],
            "surface": "grass",
        }
    )


def injuries_df() -> pd.DataFrame:
    cols = [
        "season",
        "week",
        "team",
        "gsis_id",
        "position",
        "full_name",
        "report_status",
        "practice_status",
    ]
    rows = [
        (
            2026,
            14,
            "KC",
            "00-0033873",
            "QB",
            "Patrick Mahomes",
            "Questionable",
            "Limited Participation in Practice",
        ),
        (2026, 14, "BUF", "00-0034857", "QB", "Josh Allen", None, "Full Participation in Practice"),
        (
            2026,
            14,
            "BUF",
            "00-0036000",
            "CB",
            "Out Player",
            "Out",
            "Did Not Participate In Practice",
        ),
        (2026, 14, "KC", None, "LT", "No Id Player", "Doubtful", None),
        (2026, 14, "KC", "00-0030000", "WR", "Healthy Player", None, None),
        (2026, 14, "MIA", "00-0031000", "S", "Other Game", "Out", None),
        (2026, 13, "KC", "00-0033873", "QB", "Patrick Mahomes", "Out", None),
    ]
    return pd.DataFrame(rows, columns=cols)


def depth_df() -> pd.DataFrame:
    cols = ["dt", "team", "player_name", "gsis_id", "pos_abb", "pos_slot", "pos_rank"]
    old, new, future = "2026-12-01T08:00:00Z", "2026-12-08T07:00:00Z", "2026-12-09T07:00:00Z"
    rows = [
        (old, "KC", "Old Starter", "00-0039999", "QB", 9, 1),
        (new, "KC", "Patrick Mahomes", "00-0033873", "QB", 9, 1),
        (new, "KC", "Backup QB", "00-0038000", "QB", 9, 2),
        (new, "KC", "Left Tackle", "00-0030001", "LT", 3, 1),
        (new, "BUF", "Josh Allen", "00-0034857", "QB", 9, 1),
        (new, "BUF", "Out Player", "00-0036000", "LCB", 8, 2),
        (future, "BUF", "Future QB", "00-0037000", "QB", 9, 1),
        (new, "MIA", "Tua", "00-0035000", "QB", 9, 1),
        (new, "NYJ", "Jets QB", "00-0036500", "QB", 9, 1),
    ]
    return pd.DataFrame(rows, columns=cols)


def weather_body(kickoff_hour: str = "2026-12-13T18:00", temp: float = 41.5) -> bytes:
    times = [f"2026-12-13T{h:02d}:00" for h in range(24)]
    n = len(times)
    doc = {
        "latitude": 39.05,
        "longitude": -94.48,
        "generationtime_ms": 0.0768,
        "hourly_units": {
            "time": "iso8601",
            "temperature_2m": "°F",
            "wind_speed_10m": "mp/h",
            "wind_gusts_10m": "mp/h",
            "precipitation_probability": "%",
            "precipitation": "mm",
        },
        "hourly": {
            "time": times,
            "temperature_2m": [temp] * n,
            "wind_speed_10m": [9.5] * n,
            "wind_gusts_10m": [18.0] * n,
            "precipitation_probability": [20] * n,
            "precipitation": [0.0] * n,
        },
    }
    return json.dumps(doc).encode()


class FakeFetchers:
    def __init__(self, **overrides):
        self.calls: dict[str, int] = {}
        self.overrides = overrides

    def _wrap(self, name, fn):
        def run(*args):
            self.calls[name] = self.calls.get(name, 0) + 1
            if name in self.overrides:
                raise self.overrides[name]
            return fn(*args)

        return run

    def build(self, depth=None, injuries=None, body=None) -> fetch.Fetchers:
        return fetch.Fetchers(
            schedule=self._wrap("schedule", lambda s: schedule_df()),
            injuries=self._wrap(
                "injuries", lambda s: injuries if injuries is not None else injuries_df()
            ),
            depth_charts=self._wrap(
                "depth_charts", lambda s: depth if depth is not None else depth_df()
            ),
            weather=self._wrap("weather", lambda lat, lon, ko: body or weather_body()),
        )


def valid_envelope(record_type: str, payload: dict) -> dict:
    return {
        "schema_version": "pit.v1",
        "record_type": record_type,
        "source": "nflverse:injuries",
        "published_at_utc": None,
        "captured_at_utc": "2026-12-08T22:00:00Z",
        "season": 2026,
        "week": 14,
        "game_id": GAME_A,
        "kickoff_utc": "2026-12-13T18:00:00Z",
        "cutoff_utc": "2026-12-13T18:00:00Z",
        "raw_sha256": SHA,
        "payload": payload,
    }


def injury_record(**payload_over) -> dict:
    payload = {
        "team": "KC",
        "gsis_id": "00-0033873",
        "player_or_unit": "Patrick Mahomes",
        "position": "QB",
        "injury_status": "questionable",
        "practice_status": "LP",
        "depth_chart_order": 1,
    }
    payload.update(payload_over)
    return valid_envelope("injury", payload)


def qb_record(**payload_over) -> dict:
    payload = {
        "team": "KC",
        "gsis_id": "00-0033873",
        "player_or_unit": "Patrick Mahomes",
        "position": "QB",
        "starter_status": "projected",
        "depth_chart_order": 1,
    }
    payload.update(payload_over)
    rec = valid_envelope("starting_qb", payload)
    rec["source"] = "nflverse:depth_charts"
    return rec


def weather_record(**payload_over) -> dict:
    payload = {
        "stadium_or_location": "Arrowhead Stadium",
        "observation_type": "forecast",
        "valid_at_utc": "2026-12-13T18:00:00Z",
        "fields": {
            "temperature": 41.5,
            "wind_speed": 9.5,
            "wind_gusts": 18.0,
            "precipitation_probability": 20.0,
            "precipitation": 0.0,
            "roof": "outdoors",
            "surface": "grass",
        },
        "units": {
            "temperature": "F",
            "wind_speed": "mph",
            "wind_gusts": "mph",
            "precipitation_probability": "%",
            "precipitation": "mm",
        },
    }
    payload.update(payload_over)
    rec = valid_envelope("weather", payload)
    rec["source"] = "open-meteo:forecast"
    return rec
