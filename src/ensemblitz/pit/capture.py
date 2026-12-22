"""Orchestration of one point-in-time capture for a (season, week)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from ensemblitz.data.stadiums import HOME_STADIUMS, NEUTRAL_VENUES
from ensemblitz.pit import constants as K
from ensemblitz.pit import fetch, normalize, store
from ensemblitz.pit.validate import assert_forward_only, is_forward_only

log = logging.getLogger(__name__)

ExecutionStatus = Literal[
    "written",
    "unchanged",
    "failed",
    "unavailable",
    "skipped",
    "post_kickoff",
]
EXECUTION_STATUSES: frozenset[str] = frozenset(
    ("written", "unchanged", "failed", "unavailable", "skipped", "post_kickoff")
)


@dataclass
class CaptureResult:
    written: list[Path] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    post_kickoff: list[str] = field(default_factory=list)
    failures: dict[str, str] = field(default_factory=dict)
    skipped: str | None = None


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def execution_log_path(out_dir: Path, season: int) -> Path:
    return out_dir / str(season) / "execution_log.jsonl"


def unresolved_execution_log_path(out_dir: Path) -> Path:
    """Execution-level log when ``week`` cannot be resolved (e.g. ``infer_week`` failure).

    Lives directly under the configured pit root so ``weekly.yml`` can ``git add pit/`` without
    fabricating ``pit/<season>/``.
    """
    return out_dir / "unresolved_execution_log.jsonl"


def append_execution_log(path: Path, record: dict) -> None:
    """Append one UTF-8 JSON line. An unknown status raises before the file is created."""
    status = record.get("status")
    if status not in EXECUTION_STATUSES:
        raise ValueError(f"unknown pit execution status: {status!r}")
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def infer_week(schedule, season: int, now: datetime) -> int | None:
    """First week of ``season`` with a game still to kick off, or None."""
    for week in sorted(schedule.loc[schedule["season"] == season, "week"].unique()):
        if any(g.kickoff > now for g in normalize.games_for_week(schedule, season, int(week))):
            return int(week)
    return None


def log_infer_week_failure(
    out_dir: Path,
    *,
    season: int | None,
    error: str,
    fail_soft: bool,
    attempted_at: datetime | None = None,
) -> None:
    """Append one execution-level ``failed`` line when ``infer_week`` cannot complete."""
    captured = (attempted_at or utc_now()).astimezone(UTC).replace(microsecond=0)
    append_execution_log(
        unresolved_execution_log_path(out_dir),
        {
            "attempted_at_utc": normalize.fmt_utc(captured),
            "season": season,
            "week": None,
            "source": "infer_week",
            "game_id": None,
            "status": "failed",
            "artifact_path": None,
            "sha256": None,
            "fail_soft": fail_soft,
            "reason": None,
            "error": error,
        },
    )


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
    fail_soft: bool = False,
) -> CaptureResult:
    """Capture every requested record type for games that have not kicked off.

    A source that fails to fetch or normalize is recorded in ``failures`` and writes nothing,
    so a partial source never reaches ``pit/``. The other sources still run. Each attempt is
    appended to ``<out_dir>/<season>/execution_log.jsonl``. ``fail_soft`` is stored on each
    log line; it does not change which sources run.
    """
    assert_forward_only(season, week)
    out_dir = out_dir or K.PIT_DIR
    raw_dir = raw_dir or K.RAW_DIR
    fetchers = fetchers or fetch.default_fetchers()
    captured = (now or utc_now()).astimezone(UTC).replace(microsecond=0)
    result = CaptureResult()
    log_path = execution_log_path(out_dir, season)
    no_records = "source returned no records"
    weather_skip = "no venue or beyond forecast horizon"

    def log_attempt(
        *,
        source: str,
        status: ExecutionStatus,
        game_id: str | None = None,
        artifact_path: str | None = None,
        sha256: str | None = None,
        reason: str | None = None,
        error: str | None = None,
        unchanged_game_ids: list[str] | None = None,
        empty_game_ids: list[str] | None = None,
    ) -> None:
        record: dict[str, object] = {
            "attempted_at_utc": normalize.fmt_utc(captured),
            "season": season,
            "week": week,
            "source": source,
            "game_id": game_id,
            "status": status,
            "artifact_path": artifact_path,
            "sha256": sha256,
            "fail_soft": fail_soft,
            "reason": reason,
            "error": error,
        }
        if unchanged_game_ids is not None:
            record["unchanged_game_ids"] = sorted(unchanged_game_ids)
        if empty_game_ids is not None:
            record["empty_game_ids"] = sorted(empty_game_ids)
        append_execution_log(log_path, record)

    try:
        games = normalize.games_for_week(fetchers.schedule(season), season, week)
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        result.failures["schedule"] = message
        log.warning("pit: schedule fetch failed, nothing captured: %s", exc)
        log_attempt(source="schedule", status="failed", error=message)
        return result
    open_games = []
    for g in games:
        if g.kickoff <= captured:
            result.post_kickoff.append(g.game_id)
            log_attempt(
                source="kickoff",
                status="post_kickoff",
                game_id=g.game_id,
                reason="attempt timestamp is at or after kickoff",
            )
        else:
            open_games.append(g)
    if result.post_kickoff:
        log.info("pit: %d game(s) at or past kickoff are not captured", len(result.post_kickoff))
    if not open_games:
        result.skipped = "no game in this week is still before kickoff"
        log_attempt(source="capture", status="skipped", reason=result.skipped)
        return result

    def commit(
        record_type: str,
        per_game: dict,
        *,
        empty_status: ExecutionStatus = "unavailable",
        empty_reason: str | None = None,
    ) -> None:
        _, unchanged_ids, empty_ids = store.classify_games(
            out_dir, record_type, season, week, per_game
        )
        try:
            path = store.append_capture(
                out_dir, raw_dir, record_type, season, week, captured, per_game
            )
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            log_attempt(source=record_type, status="failed", error=message)
            raise
        if path is None:
            result.unchanged.append(record_type)
            if unchanged_ids:
                log_attempt(
                    source=record_type,
                    status="unchanged",
                    unchanged_game_ids=unchanged_ids,
                    empty_game_ids=empty_ids,
                )
            else:
                log_attempt(source=record_type, status=empty_status, reason=empty_reason)
            return
        result.written.append(path)
        log_attempt(
            source=record_type,
            status="written",
            artifact_path=path.relative_to(out_dir).as_posix(),
            sha256=normalize.sha256_hex(path.read_bytes()),
            unchanged_game_ids=unchanged_ids,
            empty_game_ids=empty_ids,
        )

    def run(
        name: str,
        builder,
        *,
        empty_status: ExecutionStatus = "unavailable",
        empty_reason: str | None = None,
        skipped_ids: list[str] | None = None,
    ) -> None:
        try:
            per_game = builder()
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            result.failures[name] = message
            log.warning("pit: %s source failed, nothing written for it: %s", name, exc)
            log_attempt(source=name, status="failed", error=message)
            return
        commit(name, per_game, empty_status=empty_status, empty_reason=empty_reason)
        if per_game and skipped_ids:
            for game_id in skipped_ids:
                log_attempt(
                    source=name,
                    status="skipped",
                    game_id=game_id,
                    reason=empty_reason,
                )

    depth = None
    if "injury" in record_types or "starting_qb" in record_types:
        try:
            depth = fetchers.depth_charts(season)
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            result.failures["depth_charts"] = message
            log.warning("pit: depth chart fetch failed: %s", exc)
            log_attempt(source="depth_charts", status="failed", error=message)

    if "injury" in record_types:

        def build_injuries() -> dict:
            injuries = fetchers.injuries(season)
            return {
                g.game_id: normalize.normalize_injuries(g, injuries, depth, captured)
                for g in open_games
            }

        run("injury", build_injuries, empty_reason=no_records)

    if "starting_qb" in record_types and depth is None:
        log_attempt(
            source="starting_qb",
            status="skipped",
            reason="depth chart fetch failed",
        )
    elif "starting_qb" in record_types:
        run(
            "starting_qb",
            lambda: {
                g.game_id: normalize.normalize_starting_qb(g, depth, captured) for g in open_games
            },
            empty_reason=no_records,
        )

    if "weather" in record_types:
        omitted: list[str] = []

        def build_weather() -> dict:
            per_game = {}
            for g in open_games:
                venue = _venue(g)
                if venue is None or g.kickoff - captured > fetch.FORECAST_HORIZON:
                    omitted.append(g.game_id)
                    log.info(
                        "pit: no weather capture for %s (no venue or beyond horizon)", g.game_id
                    )
                    continue
                body = fetchers.weather(venue[0], venue[1], g.kickoff)
                per_game[g.game_id] = ([normalize.normalize_weather(g, body, captured)], body)
            return per_game

        run(
            "weather",
            build_weather,
            empty_status="skipped",
            empty_reason=weather_skip,
            skipped_ids=omitted,
        )
    return result


def _escape_workflow_command(value: object) -> str:
    """Escape GitHub Actions workflow command characters (%, CR, LF)."""
    return str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _sanitize_md_cell(value: object) -> str:
    """Keep a single Markdown table cell on one line and escape pipe separators."""
    return str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def format_failure_warnings(rows: list[dict]) -> list[str]:
    """GitHub Actions ``::warning::`` lines for any ``failed`` rows, safely escaped."""
    warnings: list[str] = []
    for row in rows:
        if row.get("status") != "failed":
            continue
        source = _escape_workflow_command(row.get("source") or "")
        error = _escape_workflow_command(row.get("error") or "")
        warnings.append(f"::warning::PIT fail-soft failure ({source}): {error}")
    return warnings


def format_failure_summary(rows: list[dict]) -> str | None:
    """Markdown warning table for any ``failed`` execution-log rows, or None when all succeeded."""
    failed = [row for row in rows if row.get("status") == "failed"]
    if not failed:
        return None
    lines = [
        "### WARNING: PIT capture recorded fail-soft failure(s)",
        "",
        "| Attempted (UTC) | Season | Week | Source | Fail-soft | Error |",
        "|---|---:|---:|---|---|---|",
    ]
    for row in failed:
        attempted = _sanitize_md_cell(row.get("attempted_at_utc") or "")
        season = _sanitize_md_cell("-" if row.get("season") is None else row.get("season"))
        week = _sanitize_md_cell("-" if row.get("week") is None else row.get("week"))
        source = _sanitize_md_cell(row.get("source") or "")
        fail_soft_str = _sanitize_md_cell(str(bool(row.get("fail_soft"))).lower())
        err = _sanitize_md_cell(row.get("error") or "")
        lines.append(
            f"| `{attempted}` | {season} | {week} | `{source}` | {fail_soft_str} | `{err}` |"
        )
    return "\n".join(lines) + "\n"


__all__ = [
    "EXECUTION_STATUSES",
    "CaptureResult",
    "append_execution_log",
    "execution_log_path",
    "format_failure_summary",
    "format_failure_warnings",
    "infer_week",
    "is_forward_only",
    "log_infer_week_failure",
    "run_capture",
    "unresolved_execution_log_path",
    "utc_now",
]
