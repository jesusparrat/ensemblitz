"""Format stored starting_qb and weather captures for a game page.

Reads append-only JSONL under ``pit/``. Injury files are ignored: live coverage
does not yet have two clean multi-capture weeks. No network calls.
"""

from __future__ import annotations

import json
from pathlib import Path

SCOPED_TYPES = ("starting_qb", "weather")
WEATHER_KEYS = (
    "temperature",
    "wind_speed",
    "wind_gusts",
    "precipitation_probability",
    "precipitation",
    "roof",
    "surface",
)


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return rows
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            rows.append(rec)
    return rows


def load_index(root: Path) -> dict[tuple[int, int], dict[str, dict[str, list[dict]]]]:
    """``{(season, week): {game_id: {record_type: [records...]}}}`` for scoped types."""
    index: dict[tuple[int, int], dict[str, dict[str, list[dict]]]] = {}
    pit = root / "pit"
    if not pit.is_dir():
        return index
    for season_dir in sorted(p for p in pit.iterdir() if p.is_dir() and p.name.isdigit()):
        season = int(season_dir.name)
        for week_dir in sorted(season_dir.glob("week*")):
            suffix = week_dir.name[4:]
            if not suffix.isdigit():
                continue
            week = int(suffix)
            bucket = index.setdefault((season, week), {})
            for record_type in SCOPED_TYPES:
                folder = week_dir / record_type
                if not folder.is_dir():
                    continue
                for path in sorted(folder.glob("*.jsonl")):
                    for rec in _read_jsonl(path):
                        if rec.get("record_type") != record_type:
                            continue
                        gid = rec.get("game_id")
                        captured = rec.get("captured_at_utc")
                        if not isinstance(gid, str) or not isinstance(captured, str):
                            continue
                        game = bucket.setdefault(gid, {t: [] for t in SCOPED_TYPES})
                        game[record_type].append(rec)
    for games in index.values():
        for types in games.values():
            for record_type in SCOPED_TYPES:
                types[record_type].sort(key=lambda r: r["captured_at_utc"])
    return index


def _starters(records: list[dict], home: str, away: str) -> dict[str, str | None]:
    by_team: dict[str, list[dict]] = {home: [], away: []}
    for rec in records:
        payload = rec.get("payload") or {}
        team = payload.get("team")
        if team in by_team:
            by_team[team].append(payload)
    out: dict[str, str | None] = {}
    for team, rows in by_team.items():
        ranked = [
            p
            for p in rows
            if p.get("depth_chart_order") == 1 or p.get("starter_status") == "projected"
        ]
        pick = ranked[0] if ranked else (rows[0] if rows else None)
        name = pick.get("player_or_unit") if isinstance(pick, dict) else None
        out[team] = name if isinstance(name, str) and name else None
    return out


def _weather_view(record: dict | None) -> dict | None:
    if record is None:
        return None
    payload = record.get("payload") or {}
    fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {}
    roof = fields.get("roof")
    return {
        "stadium": payload.get("stadium_or_location"),
        "temp_f": fields.get("temperature"),
        "wind_mph": fields.get("wind_speed"),
        "gust_mph": fields.get("wind_gusts"),
        "precip_prob": fields.get("precipitation_probability"),
        "precip_mm": fields.get("precipitation"),
        "roof": roof if isinstance(roof, str) and roof else None,
        "surface": fields.get("surface") if isinstance(fields.get("surface"), str) else None,
    }


def _qb_key(starters: dict[str, str | None] | None) -> tuple:
    if not starters:
        return ()
    return tuple(sorted(starters.items()))


def _weather_key(view: dict | None) -> tuple:
    if not view:
        return ()
    return tuple(
        view.get(k) for k in ("temp_f", "wind_mph", "gust_mph", "precip_prob", "precip_mm", "roof")
    )


def game_timeline(
    index: dict,
    season: int,
    week: int,
    game_id: str,
    home: str,
    away: str,
) -> dict | None:
    """Language-independent timeline, or ``None`` when the game has no scoped snapshots."""
    games = index.get((season, week)) or {}
    stored = games.get(game_id)
    if not stored:
        return None
    qb_rows = stored.get("starting_qb") or []
    wx_rows = stored.get("weather") or []
    if not qb_rows and not wx_rows:
        return None

    qb_by_time: dict[str, list[dict]] = {}
    for rec in qb_rows:
        qb_by_time.setdefault(rec["captured_at_utc"], []).append(rec)
    wx_by_time: dict[str, dict] = {}
    for rec in wx_rows:
        wx_by_time[rec["captured_at_utc"]] = rec

    times = sorted(set(qb_by_time) | set(wx_by_time))
    captures: list[dict] = []
    last_qb: dict[str, str | None] | None = None
    last_wx: dict | None = None
    moved = False
    for captured in times:
        qb_changed = False
        wx_changed = False
        if captured in qb_by_time:
            starters = _starters(qb_by_time[captured], home, away)
            if last_qb is not None and _qb_key(starters) != _qb_key(last_qb):
                qb_changed = True
                moved = True
            last_qb = starters
        if captured in wx_by_time:
            view = _weather_view(wx_by_time[captured])
            if last_wx is not None and _weather_key(view) != _weather_key(last_wx):
                wx_changed = True
                moved = True
            last_wx = view
        wrote_qb = captured in qb_by_time
        wrote_weather = captured in wx_by_time
        captures.append(
            {
                "captured_at_utc": captured,
                # Only the source written at this timestamp. Carrying the other
                # source forward would attribute it to the wrong capture time.
                "qb": last_qb if wrote_qb else None,
                "weather": last_wx if wrote_weather else None,
                "qb_changed": qb_changed,
                "weather_changed": wx_changed,
                "wrote_qb": wrote_qb,
                "wrote_weather": wrote_weather,
            }
        )
    mode = "single" if len(captures) == 1 else "movement"
    return {
        "mode": mode,
        "captures": captures,
        "home": home,
        "away": away,
        "moved": moved,
        "has_qb": any(c["wrote_qb"] for c in captures),
        "has_weather": any(c["wrote_weather"] for c in captures),
    }
