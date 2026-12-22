"""Append-only storage of normalized records (tracked) and raw artifacts (untracked)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ensemblitz.pit import constants as K
from ensemblitz.pit.normalize import canonical_bytes, sha256_hex
from ensemblitz.pit.validate import validate_record


class InvalidRecordError(ValueError):
    """A record failed pit.v1 validation and nothing was written."""


class GuardrailError(RuntimeError):
    """A capture file would exceed the repository size guardrail."""


def week_dir(out_dir: Path, season: int, week: int, record_type: str) -> Path:
    return out_dir / str(season) / f"week{week:02d}" / record_type


def file_stamp(captured: datetime) -> str:
    return captured.strftime("%Y%m%dT%H%M%SZ")


def read_records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def latest_state(out_dir: Path, season: int, week: int, record_type: str) -> dict[str, list[dict]]:
    """Records per game from the most recent file that carries that game."""
    state: dict[str, list[dict]] = {}
    folder = week_dir(out_dir, season, week, record_type)
    for path in sorted(folder.glob("*.jsonl")):
        by_game: dict[str, list[dict]] = {}
        for rec in read_records(path):
            by_game.setdefault(rec["game_id"], []).append(rec)
        state.update(by_game)
    return state


def fingerprint(records: list[dict]) -> list[bytes]:
    """Content of a game's records without capture time and raw hash, for duplicate suppression."""
    keep = []
    for rec in records:
        core = {k: v for k, v in rec.items() if k not in ("captured_at_utc", "raw_sha256")}
        keep.append(canonical_bytes(core))
    return sorted(keep)


def classify_games(
    out_dir: Path,
    record_type: str,
    season: int,
    week: int,
    per_game: dict[str, tuple[list[dict], bytes]],
) -> tuple[list[str], list[str], list[str]]:
    """Split open games into sorted ``(written, unchanged, empty)`` game_id lists."""
    previous = latest_state(out_dir, season, week, record_type)
    written: list[str] = []
    unchanged: list[str] = []
    empty: list[str] = []
    for game_id in sorted(per_game):
        recs, _raw = per_game[game_id]
        if not recs:
            empty.append(game_id)
        elif fingerprint(recs) == fingerprint(previous.get(game_id, [])):
            unchanged.append(game_id)
        else:
            written.append(game_id)
    return written, unchanged, empty


def write_raw(raw_dir: Path, season: int, week: int, data: bytes) -> Path:
    """Content-addressed raw artifact. An existing file with the same hash is left as is."""
    folder = raw_dir / str(season) / f"week{week:02d}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha256_hex(data)}.json"
    if not path.exists():
        with path.open("xb") as fh:
            fh.write(data)
    return path


def append_capture(
    out_dir: Path,
    raw_dir: Path,
    record_type: str,
    season: int,
    week: int,
    captured: datetime,
    per_game: dict[str, tuple[list[dict], bytes]],
) -> Path | None:
    """Write one new file with the games whose content changed. Returns None when nothing did.

    Existing files are never opened for writing. Unchanged upstream data writes no file and
    no raw artifact.
    """
    for recs, _ in per_game.values():
        for rec in recs:
            errors = validate_record(rec)
            if errors:
                raise InvalidRecordError(f"{rec.get('game_id')}: {'; '.join(errors)}")
    previous = latest_state(out_dir, season, week, record_type)
    changed: list[dict] = []
    raws: list[bytes] = []
    for game_id in sorted(per_game):
        recs, raw = per_game[game_id]
        if not recs or fingerprint(recs) == fingerprint(previous.get(game_id, [])):
            continue
        changed.extend(recs)
        raws.append(raw)
    if not changed:
        return None
    changed.sort(key=lambda r: (r["game_id"], canonical_bytes(r)))
    body = b"".join(canonical_bytes(r) + b"\n" for r in changed)
    if len(body) > K.MAX_FILE_BYTES:
        raise GuardrailError(f"capture file would be {len(body)} bytes (limit {K.MAX_FILE_BYTES})")
    folder = week_dir(out_dir, season, week, record_type)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{file_stamp(captured)}.jsonl"
    for raw in raws:
        write_raw(raw_dir, season, week, raw)
    with path.open("xb") as fh:
        fh.write(body)
    return path
