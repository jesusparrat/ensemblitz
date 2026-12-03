"""Orchestration of one point-in-time capture for a (season, week)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ensemblitz.data.stadiums import HOME_STADIUMS, NEUTRAL_VENUES
from ensemblitz.pit import constants as K
from ensemblitz.pit import fetch, normalize, store
from ensemblitz.pit.validate import assert_forward_only, is_forward_only

log = logging.getLogger(__name__)


@dataclass
class CaptureResult:
    written: list[Path] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    post_kickoff: list[str] = field(default_factory=list)
    failures: dict[str, str] = field(default_factory=dict)
    skipped: str | None = None


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def infer_week(schedule, season: int, now: datetime) -> int | None:
    """First week of ``season`` with a game still to kick off, or None."""
    for week in sorted(schedule.loc[schedule["season"] == season, "week"].unique()):
        if any(g.kickoff > now for g in normalize.games_for_week(schedule, season, int(week))):
            return int(week)
    return None


def _venue(game: normalize.Game) -> tuple[float, float] | None:
    if game.stadium_id in NEUTRAL_VENUES:
        return NEUTRAL_VENUES[game.stadium_id]
    return HOME_STADIUMS.get(game.home)


def run_capture(
    season: int,
    week: int,
    *,
    out_dir: Path | None = None,
    raw_dir: Path | None = None,
    fetchers: fetch.Fetchers | None = None,
    now: datetime | None = None,
    record_types: tuple[str, ...] = K.RECORD_TYPES,
) -> CaptureResult:
    """Capture every requested record type for games that have not kicked off.

    A source that fails to fetch or normalize is recorded in ``failures`` and writes nothing,
    so a partial source never reaches ``pit/``. The other sources still run.
    """
    assert_forward_only(season, week)
    out_dir = out_dir or K.PIT_DIR
    raw_dir = raw_dir or K.RAW_DIR
    fetchers = fetchers or fetch.default_fetchers()
    captured = (now or utc_now()).astimezone(UTC).replace(microsecond=0)
    result = CaptureResult()

    try:
        games = normalize.games_for_week(fetchers.schedule(season), season, week)
    except Exception as exc:
        result.failures["schedule"] = f"{type(exc).__name__}: {exc}"
        log.warning("pit: schedule fetch failed, nothing captured: %s", exc)
        return result
    open_games = []
    for g in games:
        if g.kickoff <= captured:
            result.post_kickoff.append(g.game_id)
        else:
            open_games.append(g)
    if result.post_kickoff:
        log.info("pit: %d game(s) at or past kickoff are not captured", len(result.post_kickoff))
    if not open_games:
        result.skipped = "no game in this week is still before kickoff"
        return result

    def commit(record_type: str, per_game: dict) -> None:
        path = store.append_capture(out_dir, raw_dir, record_type, season, week, captured, per_game)
        if path is None:
            result.unchanged.append(record_type)
        else:
            result.written.append(path)

    def run(name: str, builder) -> None:
        try:
            per_game = builder()
        except Exception as exc:
            result.failures[name] = f"{type(exc).__name__}: {exc}"
            log.warning("pit: %s source failed, nothing written for it: %s", name, exc)
            return
        commit(name, per_game)

    depth = None
    if "injury" in record_types or "starting_qb" in record_types:
        try:
            depth = fetchers.depth_charts(season)
        except Exception as exc:
            result.failures["depth_charts"] = f"{type(exc).__name__}: {exc}"
            log.warning("pit: depth chart fetch failed: %s", exc)

    if "injury" in record_types:

        def build_injuries() -> dict:
            injuries = fetchers.injuries(season)
            return {
                g.game_id: normalize.normalize_injuries(g, injuries, depth, captured)
                for g in open_games
            }

        run("injury", build_injuries)

    if "starting_qb" in record_types and depth is not None:
        run(
            "starting_qb",
            lambda: {
                g.game_id: normalize.normalize_starting_qb(g, depth, captured) for g in open_games
            },
        )

    if "weather" in record_types:

        def build_weather() -> dict:
            per_game = {}
            for g in open_games:
                venue = _venue(g)
                if venue is None or g.kickoff - captured > fetch.FORECAST_HORIZON:
                    log.info(
                        "pit: no weather capture for %s (no venue or beyond horizon)", g.game_id
                    )
                    continue
                body = fetchers.weather(venue[0], venue[1], g.kickoff)
                per_game[g.game_id] = ([normalize.normalize_weather(g, body, captured)], body)
            return per_game

        run("weather", build_weather)
    return result


__all__ = ["CaptureResult", "infer_week", "is_forward_only", "run_capture", "utc_now"]
