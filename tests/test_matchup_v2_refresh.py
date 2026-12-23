"""Offline tests for scripts/build_matchup_v2_counts.py."""

from __future__ import annotations

import importlib.util
import json
import socket
from pathlib import Path

import pandas as pd
import pytest

from ensemblitz.site import matchup_v2 as MU2

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_matchup_v2_counts.py"
COMMITTED_COUNTS = ROOT / "src" / "ensemblitz" / "site" / "matchup_v2_counts.json"

_spec = importlib.util.spec_from_file_location("build_matchup_v2_counts", SCRIPT)
assert _spec is not None and _spec.loader is not None
REFRESH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(REFRESH)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("matchup v2 refresh tests must not touch the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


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
        # CC BY-SA columns present in raw data must be ignored/excluded.
        "was_pressure": 1,
        "defense_man_zone_type": "MAN_COVERAGE",
        "defense_coverage_type": "COVER_1",
        "number_of_pass_rushers": 5,
    }
    row.update(overrides)
    return row


def _synthetic_pbp() -> pd.DataFrame:
    plays = [
        # Week 1: BUF offense
        _play(play_id=1, week=1, sack=1, qb_hit=1, yards_gained=-6, down=1, qtr=1, wp=0.50),
        _play(play_id=2, week=1, yards_gained=22, down=2, qtr=2, wp=0.45),  # explosive pass
        _play(
            play_id=3,
            week=1,
            down=3,
            yards_gained=10,
            third_down_converted=1,
            yardline_100=18,
            touchdown=1,
            fixed_drive=2,
            fixed_drive_result="Touchdown",
            qtr=3,
            wp=0.75,
        ),  # 3rd conv + RZ TD
        # Non-neutral 4th quarter play (excluded from neutral pace, kept in scrimmage pace)
        _play(
            play_id=4,
            week=1,
            rush=1,
            **{"pass": 0},
            qb_dropback=0,
            yards_gained=4,
            down=1,
            fixed_drive=3,
            yardline_100=15,
            qtr=4,
            wp=0.50,
        ),  # RZ trip without TD
        # Excluded from scrimmage: kneel, spike, special teams
        _play(play_id=5, week=1, qb_kneel=1, qb_dropback=0, **{"pass": 0}, qtr=4, wp=0.95),
        _play(play_id=6, week=1, qb_spike=1, qb_dropback=0, **{"pass": 0}, qtr=4, wp=0.10),
        _play(play_id=7, week=1, special=1, qb_dropback=0, **{"pass": 0}, qtr=1, wp=0.50),
        # Week 1: NE offense
        _play(
            play_id=10,
            week=1,
            posteam="NE",
            defteam="BUF",
            rush=1,
            **{"pass": 0},
            qb_dropback=0,
            yards_gained=12,  # explosive rush
            down=3,
            third_down_failed=1,
            fixed_drive=4,
            yardline_100=45,
            qtr=2,
            wp=0.55,
        ),
        # Week 2: BUF offense
        _play(
            play_id=20,
            game_id="2026_02_MIA_BUF",
            week=2,
            posteam="BUF",
            defteam="MIA",
            qb_hit=1,
            yards_gained=5,
            down=2,
            fixed_drive=1,
            yardline_100=50,
            qtr=1,
            wp=0.50,
        ),
        # Week 2: MIA offense
        _play(
            play_id=21,
            game_id="2026_02_MIA_BUF",
            week=2,
            posteam="MIA",
            defteam="BUF",
            rush=1,
            **{"pass": 0},
            qb_dropback=0,
            yards_gained=3,
            down=1,
            fixed_drive=2,
            yardline_100=60,
            qtr=1,
            wp=0.50,
        ),
        # Postseason row must be ignored.
        _play(
            play_id=99,
            game_id="2026_02_BUF_KC",
            week=2,
            season_type="POST",
            posteam="BUF",
            defteam="KC",
            sack=1,
            qb_hit=1,
            yards_gained=40,
        ),
    ]
    return pd.DataFrame(plays)


def test_exact_counts_for_all_five_families_and_schema(tmp_path: Path) -> None:
    pbp_path = tmp_path / "pbp_2026.parquet"
    out_path = tmp_path / "matchup_v2_counts.json"
    _synthetic_pbp().to_parquet(pbp_path, index=False)

    rc = REFRESH.main(
        [
            "--season",
            "2026",
            "--through-week",
            "2",
            "--pbp-path",
            str(pbp_path),
            "--out",
            str(out_path),
        ]
    )
    assert rc == 0

    loaded = MU2.load_counts(out_path)
    assert loaded is not None

    committed = json.loads(COMMITTED_COUNTS.read_text(encoding="utf-8"))
    assert list(loaded.keys()) == list(committed.keys())
    assert list(loaded["team_games"][0].keys()) == list(committed["team_games"][0].keys())

    assert loaded["source"] == "nflverse play-by-play"
    assert loaded["license"] == "CC BY 4.0"
    assert loaded["url"] == "https://github.com/nflverse"
    assert loaded["season"] == 2026
    assert loaded["season_type"] == "REG"
    assert loaded["weeks"] == [1, 2]
    assert loaded["max_week_included"] == 2
    assert loaded["n_team_games"] == 4

    by_key = {(r["week"], r["team"]): r for r in loaded["team_games"]}
    buf_w1 = by_key[(1, "BUF")]
    assert buf_w1["n_dropbacks"] == 3
    assert buf_w1["n_sacks"] == 1
    assert buf_w1["n_qb_hits"] == 1
    assert buf_w1["n_scrim"] == 4
    assert buf_w1["n_explosive"] == 1
    assert buf_w1["n_third"] == 1
    assert buf_w1["n_third_conv"] == 1
    assert buf_w1["n_rz_trips"] == 2
    assert buf_w1["n_rz_td"] == 1
    assert buf_w1["n_plays"] == 4
    assert buf_w1["n_neutral"] == 3

    ne_w1 = by_key[(1, "NE")]
    assert ne_w1["n_dropbacks"] == 0
    assert ne_w1["n_scrim"] == 1
    assert ne_w1["n_explosive"] == 1
    assert ne_w1["n_third"] == 1
    assert ne_w1["n_third_conv"] == 0
    assert ne_w1["n_rz_trips"] == 0
    assert ne_w1["n_neutral"] == 1


def test_deterministic_output_and_shuffled_input(tmp_path: Path) -> None:
    pbp = _synthetic_pbp()
    p1, p2 = tmp_path / "a.parquet", tmp_path / "b.parquet"
    o1, o2 = tmp_path / "out1.json", tmp_path / "out2.json"
    pbp.to_parquet(p1, index=False)
    pbp.sample(frac=1.0, random_state=42).to_parquet(p2, index=False)

    assert (
        REFRESH.main(
            ["--season", "2026", "--through-week", "2", "--pbp-path", str(p1), "--out", str(o1)]
        )
        == 0
    )
    assert (
        REFRESH.main(
            ["--season", "2026", "--through-week", "2", "--pbp-path", str(p2), "--out", str(o2)]
        )
        == 0
    )
    assert o1.read_bytes() == o2.read_bytes()
    assert MU2.load_counts(o1) is not None


def test_missing_week_gap_fails_without_overwriting_out(tmp_path: Path) -> None:
    pbp = _synthetic_pbp()
    # Keep week 1 and week 3, drop week 2 -> gap.
    w3 = pbp[pbp["week"] == 2].copy()
    w3["week"] = 3
    w3["game_id"] = "2026_03_MIA_BUF"
    gapped = pd.concat([pbp[pbp["week"] == 1], w3], ignore_index=True)

    pbp_path = tmp_path / "gapped.parquet"
    out_path = tmp_path / "counts.json"
    sentinel = b'{"sentinel":"keep-me"}\n'
    gapped.to_parquet(pbp_path, index=False)
    out_path.write_bytes(sentinel)

    rc = REFRESH.main(
        [
            "--season",
            "2026",
            "--through-week",
            "3",
            "--pbp-path",
            str(pbp_path),
            "--out",
            str(out_path),
        ]
    )
    assert rc == 1
    assert out_path.read_bytes() == sentinel


def test_future_through_week_fails_without_overwriting_out(tmp_path: Path) -> None:
    pbp_path = tmp_path / "pbp.parquet"
    out_path = tmp_path / "counts.json"
    sentinel = b'{"sentinel":"keep-me"}\n'
    _synthetic_pbp().to_parquet(pbp_path, index=False)
    out_path.write_bytes(sentinel)

    rc = REFRESH.main(
        [
            "--season",
            "2026",
            "--through-week",
            "4",
            "--pbp-path",
            str(pbp_path),
            "--out",
            str(out_path),
        ]
    )
    assert rc == 1
    assert out_path.read_bytes() == sentinel


def test_duplicate_team_game_key_is_rejected_without_writing() -> None:
    doc = REFRESH.build_document(_synthetic_pbp(), season=2026, through_week=2)
    dup = json.loads(json.dumps(doc))
    dup["team_games"].append(dict(dup["team_games"][0]))
    dup["n_team_games"] = len(dup["team_games"])
    with pytest.raises(ValueError, match="duplicate team-game key"):
        REFRESH._validate_before_write(dup, season=2026, through_week=2)
