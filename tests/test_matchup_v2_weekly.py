"""Offline tests for weekly Matchup Card v2 count refresh and workflow isolation."""

from __future__ import annotations

import importlib.util
import json
import re
import socket
from pathlib import Path

import pandas as pd
import pytest

from ensemblitz.site import matchup_v2 as MU2

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "refresh_matchup_v2_counts.py"
WEEKLY = ROOT / ".github" / "workflows" / "weekly.yml"
PAGES = ROOT / ".github" / "workflows" / "pages.yml"
COUNTS_REL = "src/ensemblitz/site/matchup_v2_counts.json"

_spec = importlib.util.spec_from_file_location("refresh_matchup_v2_counts", SCRIPT)
assert _spec is not None and _spec.loader is not None
WEEKLY_REFRESH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WEEKLY_REFRESH)

WF_TEXT = WEEKLY.read_text(encoding="utf-8")
PAGES_TEXT = PAGES.read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("matchup v2 weekly tests must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def _jobs() -> dict[str, str]:
    body = WF_TEXT.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([A-Za-z0-9_-]+):\n", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def _steps(job: str) -> list[str]:
    return re.split(r"^      - ", job.split("    steps:\n", 1)[1], flags=re.M)[1:]


JOBS = _jobs()
PREDICT = JOBS["predict"]
PIT = JOBS["pit"]
MATCHUP = JOBS["matchup"]


def _play(**overrides) -> dict:
    row = {
        "game_id": "2026_01_BUF_NE",
        "play_id": 1,
        "season": 2026,
        "week": 1,
        "season_type": "REG",
        "posteam": "BUF",
        "defteam": "NE",
        "qb_kneel": 0,
        "qb_spike": 0,
        "special": 0,
        "pass": 1,
        "rush": 0,
        "qb_dropback": 1,
        "yards_gained": 7,
        "down": 1,
        "third_down_converted": 0,
        "third_down_failed": 0,
        "wp": 0.50,
        "qtr": 1,
        "sack": 0,
        "qb_hit": 0,
        "fixed_drive": 1,
        "yardline_100": 55,
        "touchdown": 0,
        "fixed_drive_result": "Punt",
    }
    row.update(overrides)
    return row


def _pbp_two_weeks(*, week2: bool = True, playoff: bool = False) -> pd.DataFrame:
    plays = [
        _play(play_id=1, week=1, posteam="BUF", defteam="NE"),
        _play(play_id=2, week=1, posteam="NE", defteam="BUF", game_id="2026_01_BUF_NE"),
    ]
    if week2:
        plays.extend(
            [
                _play(
                    play_id=3,
                    game_id="2026_02_MIA_BUF",
                    week=2,
                    posteam="BUF",
                    defteam="MIA",
                ),
                _play(
                    play_id=4,
                    game_id="2026_02_MIA_BUF",
                    week=2,
                    posteam="MIA",
                    defteam="BUF",
                ),
            ]
        )
    if playoff:
        plays.append(
            _play(
                play_id=99,
                game_id="2026_19_BUF_KC",
                week=19,
                season_type="POST",
                posteam="BUF",
                defteam="KC",
            )
        )
    return pd.DataFrame(plays)


def _sched_row(**overrides) -> dict:
    row = {
        "game_id": "2026_01_BUF_NE",
        "season": 2026,
        "week": 1,
        "game_type": "REG",
        "result": 3,
        "home_score": 20,
        "away_score": 17,
    }
    row.update(overrides)
    return row


def _schedule_two_weeks(*, week2_played: bool = True, playoff: bool = False) -> pd.DataFrame:
    rows = [_sched_row()]
    week2 = _sched_row(game_id="2026_02_MIA_BUF", week=2)
    if not week2_played:
        week2["result"] = pd.NA
        week2["home_score"] = pd.NA
        week2["away_score"] = pd.NA
    rows.append(week2)
    if playoff:
        rows.append(
            _sched_row(
                game_id="2026_19_BUF_KC",
                week=19,
                game_type="WC",
                result=7,
            )
        )
    return pd.DataFrame(rows)


def _write_counts(path: Path, *, season: int, through_week: int, pbp: pd.DataFrame) -> None:
    doc = WEEKLY_REFRESH.BUILD.build_document(pbp, season=season, through_week=through_week)
    path.write_text(WEEKLY_REFRESH.BUILD.serialize_document(doc), encoding="utf-8")


def test_complete_weeks_stop_before_partial_week() -> None:
    pbp = _pbp_two_weeks(week2=False)
    sched = _schedule_two_weeks(week2_played=False)
    assert WEEKLY_REFRESH.last_complete_through_week(sched, pbp, 2026) == 1


def test_mnf_lag_keeps_previous_complete_week() -> None:
    pbp = _pbp_two_weeks(week2=True)
    sched = _schedule_two_weeks(week2_played=False)
    assert WEEKLY_REFRESH.last_complete_through_week(sched, pbp, 2026) == 1


def test_played_game_missing_from_pbp_is_incomplete() -> None:
    pbp = _pbp_two_weeks(week2=False)
    sched = _schedule_two_weeks(week2_played=True)
    assert WEEKLY_REFRESH.last_complete_through_week(sched, pbp, 2026) == 1


def test_playoff_rows_do_not_advance_or_crash() -> None:
    pbp = _pbp_two_weeks(week2=True, playoff=True)
    sched = _schedule_two_weeks(week2_played=True, playoff=True)
    assert WEEKLY_REFRESH.last_complete_through_week(sched, pbp, 2026) == 2


def test_offseason_with_no_complete_week_returns_none() -> None:
    pbp = _pbp_two_weeks(week2=False)
    sched = _schedule_two_weeks(week2_played=False)
    empty_next = sched.assign(season=2027, result=pd.NA, home_score=pd.NA, away_score=pd.NA)
    assert WEEKLY_REFRESH.last_complete_through_week(empty_next, pbp, 2027) is None


def test_non_regression_skips_when_complete_weeks_drop(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    full_pbp = _pbp_two_weeks(week2=True)
    _write_counts(out, season=2026, through_week=2, pbp=full_pbp)
    before = out.read_bytes()

    status = WEEKLY_REFRESH.refresh(
        season=2026,
        out=out,
        schedule=_schedule_two_weeks(week2_played=False),
        pbp=_pbp_two_weeks(week2=False),
    )
    assert status == "skip-non-regression"
    assert out.read_bytes() == before
    loaded = MU2.load_counts(out)
    assert loaded is not None
    assert loaded["max_week_included"] == 2


def test_partial_week_does_not_advance_committed_coverage(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    _write_counts(out, season=2026, through_week=1, pbp=_pbp_two_weeks(week2=False))
    WEEKLY_REFRESH.refresh(
        season=2026,
        out=out,
        schedule=_schedule_two_weeks(week2_played=False),
        pbp=_pbp_two_weeks(week2=True),
    )
    loaded = MU2.load_counts(out)
    assert loaded is not None
    assert loaded["max_week_included"] == 1
    assert loaded["weeks"] == [1]
    assert all(row["week"] == 1 for row in loaded["team_games"])


def test_refresh_advances_when_next_week_is_complete(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    _write_counts(out, season=2026, through_week=1, pbp=_pbp_two_weeks(week2=False))
    status = WEEKLY_REFRESH.refresh(
        season=2026,
        out=out,
        schedule=_schedule_two_weeks(week2_played=True),
        pbp=_pbp_two_weeks(week2=True),
    )
    assert status == "wrote"
    loaded = MU2.load_counts(out)
    assert loaded is not None
    assert loaded["weeks"] == [1, 2]
    assert loaded["max_week_included"] == 2
    assert loaded["n_team_games"] == 4


def test_same_week_stat_correction_rewrites(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    pbp = _pbp_two_weeks(week2=False)
    _write_counts(out, season=2026, through_week=1, pbp=pbp)
    corrected = pbp.copy()
    corrected.loc[corrected["posteam"] == "BUF", "yards_gained"] = 22
    status = WEEKLY_REFRESH.refresh(
        season=2026,
        out=out,
        schedule=_schedule_two_weeks(week2_played=False),
        pbp=corrected,
    )
    assert status == "wrote"
    loaded = json.loads(out.read_text(encoding="utf-8"))
    buf = next(row for row in loaded["team_games"] if row["team"] == "BUF")
    assert buf["n_explosive"] == 1


def test_new_season_replaces_previous_season_file(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    _write_counts(out, season=2026, through_week=1, pbp=_pbp_two_weeks(week2=False))
    pbp_2027 = _pbp_two_weeks(week2=False).assign(season=2027, game_id="2027_01_BUF_NE")
    sched_2027 = pd.DataFrame([_sched_row(game_id="2027_01_BUF_NE", season=2027)])
    status = WEEKLY_REFRESH.refresh(season=2027, out=out, schedule=sched_2027, pbp=pbp_2027)
    assert status == "wrote"
    loaded = MU2.load_counts(out)
    assert loaded is not None
    assert loaded["season"] == 2027
    assert loaded["max_week_included"] == 1


def test_cli_fail_soft_exits_zero_on_missing_inputs(tmp_path: Path) -> None:
    out = tmp_path / "counts.json"
    sentinel = b'{"sentinel":"keep-me"}\n'
    out.write_bytes(sentinel)
    rc = WEEKLY_REFRESH.main(
        [
            "--season",
            "2026",
            "--out",
            str(out),
            "--pbp-path",
            str(tmp_path / "missing.parquet"),
            "--schedule-path",
            str(tmp_path / "missing-sched.parquet"),
            "--fail-soft",
        ]
    )
    assert rc == 0
    assert out.read_bytes() == sentinel


def test_cli_offline_paths_write_complete_weeks(tmp_path: Path) -> None:
    pbp_path = tmp_path / "pbp.parquet"
    sched_path = tmp_path / "sched.parquet"
    out = tmp_path / "counts.json"
    _pbp_two_weeks(week2=True).to_parquet(pbp_path, index=False)
    _schedule_two_weeks(week2_played=True).to_parquet(sched_path, index=False)
    rc = WEEKLY_REFRESH.main(
        [
            "--season",
            "2026",
            "--out",
            str(out),
            "--pbp-path",
            str(pbp_path),
            "--schedule-path",
            str(sched_path),
        ]
    )
    assert rc == 0
    loaded = MU2.load_counts(out)
    assert loaded is not None
    assert loaded["max_week_included"] == 2


def test_predict_job_untouched_by_matchup_refresh() -> None:
    assert list(JOBS) == ["predict", "pit", "matchup"]
    for banned in (
        "matchup_v2_counts",
        "refresh_matchup_v2_counts",
        "build_matchup_v2_counts",
    ):
        assert banned not in PREDICT
        assert banned not in PIT
    steps = _steps(PREDICT)
    commit = next(i for i, s in enumerate(steps) if "Commit predictions and results" in s)
    assert "git add predictions results reports/odds" in steps[commit]
    assert COUNTS_REL not in steps[commit]
    attest = steps[commit + 1]
    assert "Attest finalized manifest" in attest
    assert COUNTS_REL not in attest
    collect = next(s for s in steps if "Collect finalized prediction artifacts" in s)
    assert COUNTS_REL not in collect
    assert "predictions/MANIFEST.json" not in MATCHUP
    assert "actions/attest" not in MATCHUP


def test_matchup_job_is_fail_soft_and_isolated() -> None:
    assert re.search(r"^    needs: predict$", MATCHUP, re.M)
    assert "needs: pit" not in MATCHUP
    assert re.search(r"^    if: github\.ref == 'refs/heads/main'$", MATCHUP, re.M)
    assert re.search(r"^    continue-on-error: true$", MATCHUP, re.M)
    checkout = _steps(MATCHUP)[0]
    assert "ref: main" in checkout
    refresh = next(s for s in _steps(MATCHUP) if "refresh_matchup_v2_counts.py" in s)
    assert "--fail-soft" in refresh
    assert "ODDS_API_KEY" not in MATCHUP
    assert "THE_ODDS_API_KEY" not in MATCHUP
    assert "ensemblitz odds" not in MATCHUP
    assert "secrets." not in MATCHUP
    run = next(s for s in _steps(MATCHUP) if "git commit" in s)
    assert run.count("git add") == 1
    assert f"git add {COUNTS_REL}\n" in run
    assert "git add predictions" not in run
    assert "git add pit/" not in run
    assert "git diff --cached --quiet" in run
    assert "[skip ci]" in run
    seq = "git fetch origin main && git rebase origin/main"
    assert run.count(seq) == 2
    assert run.count("git push") == 2


def test_pages_deploys_weekly_success_from_main_after_jobs_finish() -> None:
    assert 'workflows: ["Weekly predictions"]' in PAGES_TEXT
    assert "github.event.workflow_run.conclusion == 'success'" in PAGES_TEXT
    assert "ref: main" in PAGES_TEXT
    # workflow_run waits for every weekly.yml job, so the matchup commit is on main
    # before Pages checks out, provided the workflow conclusion stays success.
    assert "continue-on-error: true" in MATCHUP


def test_refresh_script_never_calls_odds_api() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    for banned in ("ODDS_API", "odds_api", "the-odds-api", "ensemblitz odds"):
        assert banned not in text
