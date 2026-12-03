"""Fixed paths and limits of the pit.v1 capture contract (docs/CONTRACT.md)."""

from __future__ import annotations

from pathlib import Path

from ensemblitz import config as C

SCHEMA_VERSION = "pit.v1"
SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schemas" / "pit_capture.v1.schema.json"
PIT_DIR = C.ROOT / "pit"
RAW_DIR = C.DATA_DIR / "pit_raw"

FIRST_SEASON = 2026
FIRST_WEEK_OF_FIRST_SEASON = 14

RECORD_TYPES = ("injury", "starting_qb", "weather")

SOURCE_INJURY = "nflverse:injuries"
SOURCE_DEPTH = "nflverse:depth_charts"
SOURCE_WEATHER = "open-meteo:forecast"

# A capture file above this size is refused instead of committed.
MAX_FILE_BYTES = 2 * 1024 * 1024
