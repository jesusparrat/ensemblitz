"""Deterministic normalizers: raw upstream rows to pit.v1 records. No network, no clock."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pandas as pd

from ensemblitz.data.load import fix_team, kickoff_utc
from ensemblitz.pit import constants as K

_GSIS = re.compile(r"^\d{2}-\d{7}$")
_NON_DEPTH_POS = {"PK", "P", "H", "PR", "KR", "LS"}

INJURY_STATUS = {"out": "out", "doubtful": "doubtful", "questionable": "questionable"}
PRACTICE_STATUS = {
    "did not participate in practice": "DNP",
    "limited participation in practice": "LP",
    "full participation in practice": "FP",
}
WEATHER_UNITS = {
    "°F": "F",
    "°C": "C",
    "mp/h": "mph",
    "mph": "mph",
    "km/h": "km/h",
    "%": "%",
    "mm": "mm",
    "inch": "in",
}
WEATHER_VARS = {
    "temperature": "temperature_2m",
    "wind_speed": "wind_speed_10m",
    "wind_gusts": "wind_gusts_10m",
    "precipitation_probability": "precipitation_probability",
    "precipitation": "precipitation",
}


@dataclass(frozen=True)
class Game:
    game_id: str
    season: int
    week: int
    home: str
    away: str
    kickoff: datetime
    stadium: str | None
    stadium_id: str | None
    roof: str | None
    surface: str | None

    @property
    def teams(self) -> tuple[str, str]:
        return (self.away, self.home)


def fmt_utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _clean(value: object) -> object:
    if value is None or (isinstance(value, float) and value != value) or value is pd.NA:
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def raw_rows_bytes(df: pd.DataFrame) -> bytes:
    """Canonical serialization of fetched rows, all columns as received, NaN as null."""
    rows = [{str(k): _clean(v) for k, v in r.items()} for r in df.to_dict("records")]
    rows.sort(key=lambda r: canonical_bytes(r))
    return canonical_bytes(rows)


def _text(value: object) -> str | None:
    value = _clean(value)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def games_for_week(schedule: pd.DataFrame, season: int, week: int) -> list[Game]:
    df = schedule[(schedule["season"] == season) & (schedule["week"] == week)].copy()
    if df.empty:
        return []
    df["kickoff_utc"] = kickoff_utc(df)
    out = []
    for team_col in ("home_team", "away_team"):
        df[team_col] = fix_team(df[team_col])
    for r in df.sort_values("game_id").itertuples(index=False):
        if pd.isna(r.kickoff_utc):
            continue
        out.append(
            Game(
                game_id=str(r.game_id),
                season=int(r.season),
                week=int(r.week),
                home=str(r.home_team),
                away=str(r.away_team),
                kickoff=r.kickoff_utc.to_pydatetime(),
                stadium=_text(getattr(r, "stadium", None)),
                stadium_id=_text(getattr(r, "stadium_id", None)),
                roof=_text(getattr(r, "roof", None)),
                surface=_text(getattr(r, "surface", None)),
            )
        )
    return out


def _envelope(
    game: Game,
    record_type: str,
    source: str,
    published: str | None,
    captured: datetime,
    raw_sha256: str,
    payload: dict,
) -> dict:
    return {
        "schema_version": K.SCHEMA_VERSION,
        "record_type": record_type,
        "source": source,
        "published_at_utc": published,
        "captured_at_utc": fmt_utc(captured),
        "season": game.season,
        "week": game.week,
        "game_id": game.game_id,
        "kickoff_utc": fmt_utc(game.kickoff),
        "cutoff_utc": fmt_utc(game.kickoff),
        "raw_sha256": raw_sha256,
        "payload": payload,
    }


def _gsis(value: object) -> str | None:
    text = _text(value)
    return text if text and _GSIS.match(text) else None


def depth_snapshot(depth: pd.DataFrame, teams: tuple[str, ...], captured: datetime) -> pd.DataFrame:
    """Latest depth chart per team at or before ``captured``. Rows after it never count."""
    if depth is None or depth.empty:
        return pd.DataFrame()
    df = depth.copy()
    df["team"] = fix_team(df["team"])
    df = df[df["team"].isin(teams)]
    df["_dt"] = pd.to_datetime(df["dt"], utc=True, errors="coerce")
    df = df[df["_dt"].notna() & (df["_dt"] <= pd.Timestamp(captured))]
    if df.empty:
        return df
    newest = df.groupby("team")["_dt"].transform("max")
    return df[df["_dt"] == newest]


def _published(snapshot: pd.DataFrame, team: str) -> str | None:
    rows = snapshot[snapshot["team"] == team]
    return fmt_utc(rows["_dt"].max().to_pydatetime()) if not rows.empty else None


def normalize_injuries(
    game: Game,
    injuries: pd.DataFrame,
    depth: pd.DataFrame | None,
    captured: datetime,
) -> tuple[list[dict], bytes]:
    """Records and the canonical raw bytes for the injury rows of both teams of ``game``."""
    df = injuries.copy()
    df["team"] = fix_team(df["team"])
    df = df[(df["season"] == game.season) & (df["week"] == game.week) & df["team"].isin(game.teams)]
    raw = raw_rows_bytes(df)
    order: dict[tuple[str, str], int] = {}
    if depth is not None:
        snap = depth_snapshot(depth, game.teams, captured)
        if not snap.empty:
            snap = snap[~snap["pos_abb"].isin(_NON_DEPTH_POS)]
            for (team, gsis), grp in snap.groupby(["team", "gsis_id"]):
                order[(team, gsis)] = int(grp["pos_rank"].min())
    sha = sha256_hex(raw)
    records = []
    for r in df.to_dict("records"):
        injury = INJURY_STATUS.get((_text(r.get("report_status")) or "").lower())
        practice = PRACTICE_STATUS.get((_text(r.get("practice_status")) or "").lower())
        if injury is None and practice is None:
            continue
        gsis = _gsis(r.get("gsis_id"))
        payload = {
            "team": r["team"],
            "gsis_id": gsis,
            "player_or_unit": _text(r.get("full_name")) or "unknown",
            "position": _text(r.get("position")) or "unknown",
            "injury_status": injury,
            "practice_status": practice,
            "depth_chart_order": order.get((r["team"], gsis)) if gsis else None,
        }
        records.append(_envelope(game, "injury", K.SOURCE_INJURY, None, captured, sha, payload))
    records.sort(key=canonical_bytes)
    return records, raw


def normalize_starting_qb(
    game: Game, depth: pd.DataFrame, captured: datetime
) -> tuple[list[dict], bytes]:
    snap = depth_snapshot(depth, game.teams, captured)
    if snap.empty:
        return [], b""
    snap = snap[snap["pos_abb"] == "QB"]
    if snap.empty:
        return [], b""
    raw = raw_rows_bytes(snap.drop(columns=["_dt"]))
    sha = sha256_hex(raw)
    records = []
    for r in snap.to_dict("records"):
        rank = _clean(r.get("pos_rank"))
        order = int(rank) if rank is not None and int(rank) >= 1 else None
        payload = {
            "team": r["team"],
            "gsis_id": _gsis(r.get("gsis_id")),
            "player_or_unit": _text(r.get("player_name")) or "unknown",
            "position": "QB",
            "starter_status": "projected" if order == 1 else "unknown",
            "depth_chart_order": order,
        }
        records.append(
            _envelope(
                game,
                "starting_qb",
                K.SOURCE_DEPTH,
                fmt_utc(r["_dt"].to_pydatetime()),
                captured,
                sha,
                payload,
            )
        )
    records.sort(key=canonical_bytes)
    return records, raw


def kickoff_hour(kickoff: datetime) -> datetime:
    base = kickoff.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    return base + timedelta(hours=1) if kickoff.minute >= 30 else base


def normalize_weather(game: Game, body: bytes, captured: datetime) -> dict:
    """One forecast record from a verbatim Open-Meteo response body (hour nearest kickoff)."""
    doc = json.loads(body)
    hourly, units_raw = doc["hourly"], doc["hourly_units"]
    target = kickoff_hour(game.kickoff)
    stamp = target.strftime("%Y-%m-%dT%H:%M")
    idx = hourly["time"].index(stamp)
    fields: dict[str, object] = {}
    units: dict[str, str] = {}
    for name, var in WEATHER_VARS.items():
        value = hourly[var][idx]
        fields[name] = None if value is None else float(value)
        units[name] = WEATHER_UNITS[units_raw[var]]
    fields["roof"] = game.roof
    fields["surface"] = game.surface
    payload = {
        "stadium_or_location": game.stadium or game.stadium_id or game.home,
        "observation_type": "forecast",
        "valid_at_utc": fmt_utc(target),
        "fields": fields,
        "units": units,
    }
    sha = sha256_hex(body)
    return _envelope(game, "weather", K.SOURCE_WEATHER, None, captured, sha, payload)
