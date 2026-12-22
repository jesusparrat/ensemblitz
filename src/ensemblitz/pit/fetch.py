"""Keyless upstream fetchers: nflverse (via nflreadpy) and Open-Meteo. Network lives only here."""

from __future__ import annotations

import logging
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

import pandas as pd

from ensemblitz.pit.normalize import kickoff_hour

log = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "ensemblitz-pit/1 (+https://github.com/jesusparrat/ensemblitz)"
TIMEOUT_S = 20
# Open-Meteo serves up to 16 forecast days; one day of margin.
FORECAST_HORIZON = timedelta(days=15)
WEATHER_MAX_RETRIES = 4
WEATHER_BACKOFF_BASE_S = 1.0
WEATHER_MAX_WAIT_S = 30.0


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


def retry_after_seconds(header: str | None, *, now: datetime | None = None) -> float | None:
    """Parse an HTTP Retry-After header (delta-seconds or HTTP-date) into non-negative seconds."""
    if not header:
        return None
    raw = header.strip()
    if not raw:
        return None
    try:
        val = float(raw)
        if math.isfinite(val):
            return max(0.0, val)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    ref = (now or datetime.now(UTC)).astimezone(UTC)
    return max(0.0, (dt.astimezone(UTC) - ref).total_seconds())


def fetch_weather(
    lat: float,
    lon: float,
    kickoff: datetime,
    *,
    opener: Callable | None = None,
    sleep: Callable[[float], None] | None = None,
    max_retries: int = WEATHER_MAX_RETRIES,
    backoff_base_s: float = WEATHER_BACKOFF_BASE_S,
    max_wait_s: float = WEATHER_MAX_WAIT_S,
) -> bytes:
    """Fetch one Open-Meteo hourly forecast, retrying HTTP 429 with bounded backoff."""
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
    open_fn = opener or urllib.request.urlopen
    sleep_fn = sleep or time.sleep
    for attempt in range(max_retries + 1):
        try:
            with open_fn(req, timeout=TIMEOUT_S) as resp:  # noqa: S310
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt >= max_retries:
                raise
            header = exc.headers.get("Retry-After") if exc.headers is not None else None
            parsed = retry_after_seconds(header)
            if parsed is not None:
                if parsed > max_wait_s:
                    raise
                delay = parsed
            else:
                delay = min(backoff_base_s * (2**attempt), max_wait_s)
            log.warning(
                "pit: Open-Meteo HTTP 429, retrying in %.1fs (attempt %d/%d)",
                delay,
                attempt + 1,
                max_retries,
            )
            exc.close()
            sleep_fn(delay)
    raise AssertionError("unreachable")  # pragma: no cover


def _weather(lat: float, lon: float, kickoff: datetime) -> bytes:
    return fetch_weather(lat, lon, kickoff)


def default_fetchers() -> Fetchers:
    return Fetchers(
        schedule=_schedule, injuries=_injuries, depth_charts=_depth_charts, weather=_weather
    )
