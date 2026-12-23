"""Refresh ``src/ensemblitz/site/matchup_v2_counts.json`` from completed REG weeks.

Selects ``--season`` / ``--through-week`` from the nflverse schedule and PBP:
a week is included only when every scheduled regular-season game in that week
has a result and a matching PBP ``game_id``. Partial weeks, playoffs, and
offseason gaps never overwrite the committed file. For the same season,
``max_week_included`` never regresses. Zero calls to The Odds API.

Usage:
    uv run --frozen python scripts/refresh_matchup_v2_counts.py
    uv run --frozen python scripts/refresh_matchup_v2_counts.py --fail-soft
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

from ensemblitz.data.download import current_season
from ensemblitz.site import matchup_v2 as MU2

ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = ROOT / "scripts" / "build_matchup_v2_counts.py"
COUNTS_REL = Path("src/ensemblitz/site/matchup_v2_counts.json")

_spec = importlib.util.spec_from_file_location("build_matchup_v2_counts", BUILD_SCRIPT)
assert _spec is not None and _spec.loader is not None
BUILD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BUILD)


def _as_int(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def regular_season_games(schedule: pd.DataFrame, season: int) -> pd.DataFrame:
    """Scheduled regular-season games for ``season``. Playoff rows are dropped."""
    if schedule.empty:
        return schedule.copy()
    missing = [col for col in ("game_id", "season", "week") if col not in schedule.columns]
    if missing:
        raise ValueError(f"schedule missing required columns: {', '.join(missing)}")

    season_col = _as_int(schedule["season"])
    week_col = _as_int(schedule["week"])
    mask = (season_col == season) & week_col.ge(1)
    if "game_type" in schedule.columns:
        mask &= schedule["game_type"].astype(str).str.upper().eq("REG")
    elif "season_type" in schedule.columns:
        st = schedule["season_type"].fillna("REG").astype(str).str.upper()
        mask &= st.isin(("REG", "REGULAR"))
    out = schedule.loc[mask].copy()
    out["week"] = week_col.loc[mask].astype(int)
    out["game_id"] = out["game_id"].astype(str)
    return out


def _game_played(row: pd.Series) -> bool:
    if "result" in row.index and pd.notna(row["result"]):
        return True
    home = row["home_score"] if "home_score" in row.index else None
    away = row["away_score"] if "away_score" in row.index else None
    return pd.notna(home) and pd.notna(away)


def pbp_reg_game_ids(pbp: pd.DataFrame, season: int) -> set[str]:
    if pbp.empty or "game_id" not in pbp.columns:
        return set()
    frame = pbp
    if "season" in frame.columns:
        frame = frame.loc[_as_int(frame["season"]) == season]
    if "season_type" in frame.columns:
        st = frame["season_type"].fillna("REG").astype(str).str.upper()
        frame = frame.loc[st.isin(("REG", "REGULAR"))]
    if "week" in frame.columns:
        frame = frame.loc[_as_int(frame["week"]).ge(1)]
    return set(frame["game_id"].astype(str))


def last_complete_through_week(
    schedule: pd.DataFrame, pbp: pd.DataFrame, season: int
) -> int | None:
    """Latest contiguous REG week whose every scheduled game is played and in PBP."""
    games = regular_season_games(schedule, season)
    if games.empty:
        return None
    pbp_ids = pbp_reg_game_ids(pbp, season)
    complete: int | None = None
    expected = 1
    weeks = sorted({int(w) for w in games["week"].tolist() if int(w) >= 1})
    for week in weeks:
        if week != expected:
            break
        week_games = games.loc[games["week"] == week]
        if week_games.empty:
            break
        if not all(_game_played(row) for _, row in week_games.iterrows()):
            break
        game_ids = set(week_games["game_id"].astype(str))
        if not game_ids or not game_ids.issubset(pbp_ids):
            break
        complete = week
        expected += 1
    return complete


def read_committed_coverage(path: Path) -> tuple[int, int] | None:
    """Return ``(season, max_week_included)`` from a valid counts file, else ``None``."""
    doc = MU2.load_counts(path)
    if doc is None:
        return None
    return int(doc["season"]), int(doc["max_week_included"])


def should_refresh(
    committed: tuple[int, int] | None, season: int, through_week: int | None
) -> bool:
    """True when a rebuild is safe: complete week exists and coverage does not regress."""
    if through_week is None or through_week < 1:
        return False
    if committed is None:
        return True
    committed_season, committed_max = committed
    if committed_season != season:
        return True
    return through_week >= committed_max


def _load_schedule(season: int, schedule_path: Path | None) -> pd.DataFrame:
    if schedule_path is not None:
        return pd.read_parquet(schedule_path)
    import nflreadpy as nfl

    return nfl.load_schedules([season]).to_pandas()


def refresh(
    *,
    season: int,
    out: Path,
    schedule: pd.DataFrame,
    pbp: pd.DataFrame,
) -> str:
    """Rebuild ``out`` when coverage can advance or stay level. Return a status token."""
    through_week = last_complete_through_week(schedule, pbp, season)
    committed = read_committed_coverage(out) if out.is_file() else None
    if not should_refresh(committed, season, through_week):
        if through_week is None:
            return "skip-no-complete-week"
        return "skip-non-regression"
    assert through_week is not None
    doc = BUILD.build_document(pbp, season=season, through_week=through_week)
    BUILD._write_atomic(out, BUILD.serialize_document(doc))
    return "wrote"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Refresh matchup_v2_counts.json from completed regular-season weeks."
    )
    parser.add_argument(
        "--season",
        type=int,
        default=None,
        help="Regular season year (default: ensemblitz.data.download.current_season)",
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
    parser.add_argument(
        "--schedule-path",
        type=Path,
        default=None,
        help="Optional local schedule Parquet file (avoids network access)",
    )
    parser.add_argument(
        "--fail-soft",
        action="store_true",
        help="Log errors and exit 0 so a weekly refresh cannot fail the workflow",
    )
    args = parser.parse_args(argv)
    season = int(args.season) if args.season is not None else current_season()

    try:
        schedule = _load_schedule(season, args.schedule_path)
        pbp = BUILD._load_pbp(season, args.pbp_path)
        status = refresh(season=season, out=args.out, schedule=schedule, pbp=pbp)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 0 if args.fail_soft else 1

    if status == "wrote":
        loaded = json.loads(args.out.read_text(encoding="utf-8"))
        print(
            f"wrote {args.out}: season={loaded['season']} "
            f"weeks=1..{loaded['max_week_included']} n_team_games={loaded['n_team_games']}"
        )
    else:
        print(f"{status}: season={season} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
