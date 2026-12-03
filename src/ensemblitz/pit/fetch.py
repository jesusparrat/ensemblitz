"""Keyless upstream fetchers: nflverse (via nflreadpy) and Open-Meteo. Network lives only here."""

from __future__ import annotations

import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

from ensemblitz.pit.normalize import kickoff_hour

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "ensemblitz-pit/1 (+https://github.com/jesusparrat/ensemblitz)"
TIMEOUT_S = 20
# Open-Meteo serves up to 16 forecast days; one day of margin.
FORECAST_HORIZON = timedelta(days=15)


@dataclass(frozen=True)
class Fetchers:
    schedule: Callable[[int], pd.DataFrame]
    injuries: Callable[[int], pd.DataFrame]
    depth_charts: Callable[[int], pd.DataFrame]
    weather: Callable[[float, float, datetime], bytes]


def _schedule(season: int) -> pd.DataFrame:
    import nflreadpy as nfl

    return nfl.load_schedules([season]).to_pandas()


def _injuries(season: int) -> pd.DataFrame:
    import nflreadpy as nfl

    return nfl.load_injuries([season]).to_pandas()


def _depth_charts(season: int) -> pd.DataFrame:
    import nflreadpy as nfl

    return nfl.load_depth_charts([season]).to_pandas()


def _weather(lat: float, lon: float, kickoff: datetime) -> bytes:
    hour = kickoff_hour(kickoff)
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": "temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation_probability,precipitation",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "mm",
        "timezone": "GMT",
        "start_date": hour.strftime("%Y-%m-%d"),
        "end_date": hour.strftime("%Y-%m-%d"),
    }
    req = urllib.request.Request(
        f"{OPEN_METEO_URL}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310
        return resp.read()


def default_fetchers() -> Fetchers:
    return Fetchers(
        schedule=_schedule, injuries=_injuries, depth_charts=_depth_charts, weather=_weather
    )
