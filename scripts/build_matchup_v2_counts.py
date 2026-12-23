"""Regenerate ``src/ensemblitz/site/matchup_v2_counts.json`` from nflverse play-by-play.

Uses the exact CC BY 4.0 family definitions and metadata validator in
``src/ensemblitz/site/matchup_v2.py`` (matching ``scripts/diag_matchup_signals_audit.py``).
CC BY-SA columns/families (true pressure, man/zone, coverage shell, blitz) are
explicitly excluded. Zero calls to The Odds API.

Usage:
    uv run --frozen python scripts/build_matchup_v2_counts.py \\
        --season 2026 --through-week 16 \\
        --out src/ensemblitz/site/matchup_v2_counts.json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

from ensemblitz.site import matchup_v2 as MU2

# Only CC BY 4.0 nflverse PBP columns consumed by matchup_v2.counts_from_pbp.
# CC BY-SA columns (was_pressure, defense_man_zone_type, defense_coverage_type,
# number_of_pass_rushers, etc.) are intentionally excluded.
REQUIRED_PBP_COLS = (
    "game_id",
    "season",
    "week",
    "posteam",
    "defteam",
    "qb_kneel",
    "qb_spike",
    "special",
    "pass",
    "rush",
    "qb_dropback",
    "yards_gained",
    "down",
    "third_down_converted",
    "third_down_failed",
    "wp",
    "qtr",
    "sack",
    "qb_hit",
    "fixed_drive",
    "yardline_100",
    "touchdown",
    "fixed_drive_result",
)
OPTIONAL_PBP_COLS = ("season_type",)
EXCLUDED_CC_BY_SA_COLS = frozenset(
    {
        "was_pressure",
        "defense_man_zone_type",
        "defense_coverage_type",
        "number_of_pass_rushers",
    }
)


def _load_pbp(season: int, pbp_path: Path | None) -> pd.DataFrame:
    if pbp_path is not None:
        return pd.read_parquet(pbp_path)
    import nflreadpy as nfl

    return nfl.load_pbp([season]).to_pandas()


def _select_allowed_columns(pbp: pd.DataFrame) -> pd.DataFrame:
    missing = [col for col in REQUIRED_PBP_COLS if col not in pbp.columns]
    if missing:
        raise ValueError(f"PBP input missing required columns: {', '.join(missing)}")
    cols = list(REQUIRED_PBP_COLS) + [col for col in OPTIONAL_PBP_COLS if col in pbp.columns]
    assert not (set(cols) & EXCLUDED_CC_BY_SA_COLS)
    return pbp.loc[:, cols].copy()


def _validate_before_write(doc: dict, season: int, through_week: int) -> None:
    rows = doc.get("team_games") or []
    expected_weeks = list(range(1, through_week + 1))

    if doc.get("season") != season:
        raise ValueError(f"season mismatch: expected {season}, got {doc.get('season')}")
    if doc.get("weeks") != expected_weeks:
        raise ValueError(f"weeks mismatch: expected {expected_weeks}, got {doc.get('weeks')}")
    if doc.get("max_week_included") != through_week:
        raise ValueError(
            f"max_week_included mismatch: expected {through_week}, "
            f"got {doc.get('max_week_included')}"
        )
    if doc.get("n_team_games") != len(rows):
        raise ValueError(
            f"n_team_games mismatch: declared {doc.get('n_team_games')}, actual {len(rows)}"
        )

    seen_keys: set[tuple[int, int, str]] = set()
    observed_weeks: set[int] = set()
    for row in rows:
        key = (int(row["season"]), int(row["week"]), str(row["team"]))
        if key in seen_keys:
            raise ValueError(f"duplicate team-game key detected: {key}")
        seen_keys.add(key)
        observed_weeks.add(int(row["week"]))

    missing_weeks = sorted(set(expected_weeks) - observed_weeks)
    if missing_weeks:
        raise ValueError(
            f"incomplete coverage for season {season} weeks 1..{through_week}; "
            f"missing week(s): {missing_weeks}"
        )

    extra_weeks = sorted(observed_weeks - set(expected_weeks))
    if extra_weeks:
        raise ValueError(f"unexpected week(s) outside 1..{through_week}: {extra_weeks}")

    if MU2.validate_counts(doc) is None:
        raise ValueError("generated document failed matchup_v2.validate_counts")


def build_document(pbp: pd.DataFrame, *, season: int, through_week: int) -> dict:
    """Aggregate, validate, and return the Matchup Card v2 JSON document."""
    if through_week < 1:
        raise ValueError(f"--through-week must be >= 1, got {through_week}")

    clean = _select_allowed_columns(pbp)
    season_col = pd.to_numeric(clean["season"], errors="coerce")
    week_col = pd.to_numeric(clean["week"], errors="coerce")
    filtered = clean[(season_col == season) & (week_col >= 1) & (week_col <= through_week)].copy()

    rows = MU2.counts_from_pbp(filtered)
    rows.sort(key=lambda r: (r["season"], r["week"], r["game_id"], r["team"]))

    weeks = list(range(1, through_week + 1))
    doc = {
        "source": "nflverse play-by-play",
        "license": "CC BY 4.0",
        "url": "https://github.com/nflverse",
        "season": season,
        "season_type": "REG",
        "weeks": weeks,
        "max_week_included": through_week,
        "n_team_games": len(rows),
        "team_games": rows,
    }
    _validate_before_write(doc, season, through_week)
    return doc


def serialize_document(doc: dict) -> str:
    """Deterministic compact JSON serialization matching the committed file format."""
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n"


def _write_atomic(out: Path, text: str) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out.name}.", dir=out.parent)
    tmp_path = Path(tmp_name)
    try:
        with open(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        tmp_path.replace(out)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build src/ensemblitz/site/matchup_v2_counts.json from nflverse PBP."
    )
    parser.add_argument("--season", type=int, required=True, help="Regular season year (e.g. 2026)")
    parser.add_argument(
        "--through-week",
        type=int,
        required=True,
        help="Latest completed week to include (e.g. 15 or 16)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=MU2.COUNTS_PATH,
        help=f"Output JSON path (default: {MU2.COUNTS_PATH})",
    )
    parser.add_argument(
        "--pbp-path",
        type=Path,
        default=None,
        help="Optional local PBP Parquet file (avoids network access)",
    )
    args = parser.parse_args(argv)

    try:
        pbp = _load_pbp(args.season, args.pbp_path)
        doc = build_document(pbp, season=args.season, through_week=args.through_week)
        _write_atomic(args.out, serialize_document(doc))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"wrote {args.out}: season={doc['season']} "
        f"weeks=1..{doc['max_week_included']} n_team_games={doc['n_team_games']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
