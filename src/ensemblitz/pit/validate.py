"""Validation of pit.v1 records: the schema plus the temporal rules a schema cannot express.

The project carries no JSON Schema library, so this is a small validator for the subset the
schema uses (``$ref``, ``const``, ``enum``, ``type``, ``pattern``, bounds, ``anyOf``,
``oneOf``, ``allOf``, ``if``/``then``, ``additionalProperties: false``).
"""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from ensemblitz.pit import constants as K


class ForwardOnlyError(ValueError):
    """A capture was requested for a (season, week) before 2026 week 14."""


@lru_cache(maxsize=1)
def load_schema() -> dict:
    return json.loads(K.SCHEMA_PATH.read_text())


def is_forward_only(season: int, week: int) -> bool:
    if season > K.FIRST_SEASON:
        return week >= 1
    return season == K.FIRST_SEASON and week >= K.FIRST_WEEK_OF_FIRST_SEASON


def assert_forward_only(season: int, week: int) -> None:
    if not is_forward_only(season, week):
        raise ForwardOnlyError(
            f"pit.v1 starts at {K.FIRST_SEASON} week {K.FIRST_WEEK_OF_FIRST_SEASON}; "
            f"{season} week {week} is not captured and is never backfilled"
        )


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _resolve(ref: str, root: dict) -> dict:
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "null": lambda v: v is None,
}


def _errors(value: object, node: dict, root: dict, path: str) -> list[str]:
    if "$ref" in node:
        return _errors(value, _resolve(node["$ref"], root), root, path)
    out: list[str] = []
    if "const" in node and (value != node["const"] or type(value) is not type(node["const"])):
        return [f"{path}: must be {node['const']!r}, got {value!r}"]
    if "enum" in node and value not in node["enum"]:
        return [f"{path}: {value!r} is not one of {node['enum']}"]
    if "type" in node and not _TYPES[node["type"]](value):
        return [f"{path}: expected {node['type']}, got {type(value).__name__}"]
    if isinstance(value, float) and not math.isfinite(value):
        return [f"{path}: NaN or infinity is not allowed (use null)"]
    if "anyOf" in node:
        subs = [_errors(value, o, root, path) for o in node["anyOf"]]
        if all(subs):
            out.append(f"{path}: matches no allowed form")
    if "oneOf" in node:
        subs = [_errors(value, o, root, path) for o in node["oneOf"]]
        hits = [s for s in subs if not s]
        if len(hits) != 1:
            if not hits:
                out.extend(min(subs, key=len))
            else:
                out.append(f"{path}: matches more than one form")
    for sub_node in node.get("allOf", []):
        out.extend(_errors(value, sub_node, root, path))
    if "if" in node and not _errors(value, node["if"], root, path) and "then" in node:
        out.extend(_errors(value, node["then"], root, path))
    if isinstance(value, int | float) and not isinstance(value, bool):
        if "minimum" in node and value < node["minimum"]:
            out.append(f"{path}: {value} is below {node['minimum']}")
        if "maximum" in node and value > node["maximum"]:
            out.append(f"{path}: {value} is above {node['maximum']}")
    if isinstance(value, str):
        if "pattern" in node and not re.search(node["pattern"], value):
            out.append(f"{path}: {value!r} does not match {node['pattern']}")
        if "minLength" in node and len(value) < node["minLength"]:
            out.append(f"{path}: shorter than {node['minLength']}")
    if isinstance(value, dict):
        for key in node.get("required", []):
            if key not in value:
                out.append(f"{path}: missing required field {key!r}")
        props = node.get("properties", {})
        for key, item in value.items():
            if key in props:
                out.extend(_errors(item, props[key], root, f"{path}.{key}"))
            elif node.get("additionalProperties", True) is False:
                out.append(f"{path}: unexpected field {key!r}")
    return out


def schema_errors(record: object) -> list[str]:
    schema = load_schema()
    return _errors(record, schema, schema, "$")


def _try_parse_utc(value: str, path: str, out: list[str]) -> datetime | None:
    try:
        return parse_utc(value)
    except ValueError:
        out.append(f"{path}: invalid UTC timestamp {value!r}")
        return None


def semantic_errors(record: dict) -> list[str]:
    """Temporal and identity rules. Assumes the record is structurally valid."""
    out: list[str] = []
    captured = _try_parse_utc(record["captured_at_utc"], "$.captured_at_utc", out)
    kickoff = _try_parse_utc(record["kickoff_utc"], "$.kickoff_utc", out)
    cutoff = _try_parse_utc(record["cutoff_utc"], "$.cutoff_utc", out)
    if cutoff is not None and kickoff is not None and cutoff > kickoff:
        out.append("$: cutoff_utc is later than kickoff_utc")
    if captured is not None and cutoff is not None and captured > cutoff:
        out.append("$: captured_at_utc is after cutoff_utc, not a valid pre-kickoff capture")
    if captured is not None and kickoff is not None and captured > kickoff:
        out.append("$: captured_at_utc is after kickoff_utc, not a valid pre-kickoff capture")
    published = record["published_at_utc"]
    if published is not None:
        pub_dt = _try_parse_utc(published, "$.published_at_utc", out)
        if pub_dt is not None and captured is not None and pub_dt > captured:
            out.append("$: published_at_utc is after captured_at_utc")
    season, week = record["season"], record["week"]
    if not record["game_id"].startswith(f"{season}_{week:02d}_"):
        out.append(f"$: game_id {record['game_id']} does not match season {season} week {week}")
    payload = record["payload"]
    if record["record_type"] == "weather":
        valid_at = payload["valid_at_utc"]
        if valid_at is not None:
            valid_dt = _try_parse_utc(valid_at, "$.payload.valid_at_utc", out)
            if (
                valid_dt is not None
                and kickoff is not None
                and abs((valid_dt - kickoff).total_seconds()) > 12 * 3600
            ):
                out.append("$.payload: valid_at_utc is more than 12 hours from kickoff")
    elif payload["team"] not in record["game_id"].split("_")[2:]:
        out.append("$.payload: team is not one of the two teams of game_id")
    return out


def validate_record(record: object) -> list[str]:
    """All pit.v1 errors of a record (empty list = valid, forward-only and pre-kickoff)."""
    errors = schema_errors(record)
    if errors:
        return errors
    assert isinstance(record, dict)
    return semantic_errors(record)
