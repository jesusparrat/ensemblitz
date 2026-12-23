"""Matchup Card v2: lagged PBP rates, offline rendering, and graceful omission."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from ensemblitz.site import matchup_v2 as V2
from ensemblitz.site.build import build_site
from ensemblitz.site.strings import STRINGS

ROOT = Path(__file__).resolve().parents[1]
COUNTS = ROOT / "src/ensemblitz/site/matchup_v2_counts.json"


def _play(**kwargs) -> dict:
    row = {
        "game_id": "2026_01_BUF_NE",
        "play_id": 1,
        "season": 2026,
        "week": 1,
        "season_type": "REG",
        "posteam": "BUF",
        "defteam": "NE",
        "epa": 0.1,
        "pass": 1,
        "rush": 0,
        "qb_dropback": 1,
        "qb_kneel": 0,
        "qb_spike": 0,
        "special": 0,
        "play_type": "pass",
        "sack": 0,
        "qb_hit": 0,
        "yards_gained": 8,
        "down": 1,
        "yardline_100": 55,
        "third_down_converted": 0,
        "third_down_failed": 0,
        "touchdown": 0,
        "fixed_drive": 1,
        "fixed_drive_result": "Punt",
        "wp": 0.5,
        "qtr": 1,
    }
    row.update(kwargs)
    return row


def _row(week: int, team: str, opp: str, **counts) -> dict:
    base = {k: 0 for k in V2.COUNT_FIELDS}
    base.update(
        n_dropbacks=30,
        n_sacks=2,
        n_qb_hits=4,
        n_scrim=60,
        n_explosive=6,
        n_third=12,
        n_third_conv=5,
        n_rz_trips=3,
        n_rz_td=2,
        n_plays=60,
        n_neutral=40,
    )
    base.update(counts)
    return {
        "game_id": f"2026_{week:02d}_{team}_{opp}",
        "season": 2026,
        "week": week,
        "team": team,
        "opp": opp,
        **base,
    }


def _counts(weeks: range | list[int] = range(1, 4), *, season: int = 2026) -> dict:
    week_list = sorted(set(weeks))
    games = []
    for week in week_list:
        r1 = _row(week, "IND", "HOU")
        r2 = _row(week, "HOU", "IND", n_sacks=3, n_explosive=4)
        r1["season"] = r2["season"] = season
        r1["game_id"] = f"{season}_{week:02d}_IND_HOU"
        r2["game_id"] = f"{season}_{week:02d}_HOU_IND"
        games.extend([r1, r2])
    return {
        "source": "nflverse play-by-play",
        "license": "CC BY 4.0",
        "url": "https://github.com/nflverse",
        "season": season,
        "season_type": "REG",
        "weeks": week_list,
        "max_week_included": max(week_list) if week_list else 0,
        "n_team_games": len(games),
        "team_games": games,
    }


def test_aggregate_matches_audit_definitions():
    pbp = pd.DataFrame(
        [
            _play(play_id=1, sack=1, qb_hit=1, yards_gained=0, down=1),
            _play(play_id=2, yards_gained=25, down=2, epa=1.4),
            _play(
                play_id=3,
                down=3,
                yards_gained=12,
                third_down_converted=1,
                yardline_100=18,
                touchdown=1,
                fixed_drive=2,
                fixed_drive_result="Touchdown",
            ),
            _play(
                play_id=4,
                posteam="NE",
                defteam="BUF",
                rush=1,
                **{"pass": 0},
                qb_dropback=0,
                play_type="run",
                yards_gained=11,
                down=1,
                yardline_100=40,
            ),
        ]
    )
    rows = {(r["team"], r["week"]): r for r in V2.counts_from_pbp(pbp)}
    buf, ne = rows[("BUF", 1)], rows[("NE", 1)]
    assert buf["n_dropbacks"] == 3 and buf["n_sacks"] == 1 and buf["n_qb_hits"] == 1
    assert buf["n_explosive"] == 1 and buf["n_third"] == 1 and buf["n_third_conv"] == 1
    assert buf["n_rz_trips"] == 1 and buf["n_rz_td"] == 1
    assert ne["n_explosive"] == 1 and ne["n_dropbacks"] == 0


def test_lagged_rates_ignore_the_current_week_and_later():
    counts = _counts([1, 2, 3])
    base = V2.build_card_v2("HOU", "IND", 2026, 3, counts)
    scrambled = json.loads(json.dumps(counts))
    for row in scrambled["team_games"]:
        if row["week"] >= 3:
            row["n_sacks"] = 99
            row["n_explosive"] = 99
            row["n_plays"] = 1
    later = V2.build_card_v2("HOU", "IND", 2026, 3, scrambled)
    assert base == later
    week4 = V2.build_card_v2("HOU", "IND", 2026, 4, scrambled)
    assert week4["blocks"][0]["rows"][0]["off"] != base["blocks"][0]["rows"][0]["off"]


def test_week_one_and_missing_counts_omit_the_card():
    counts = _counts([1, 2])
    assert V2.build_card_v2("HOU", "IND", 2026, 1, counts)["available"] is False
    assert V2.build_card_v2("HOU", "IND", 2026, 3, None)["available"] is False
    assert V2.build_card_v2("HOU", "IND", 2025, 3, counts)["available"] is False
    empty_team = {
        "season": 2026,
        "weeks": [1],
        "max_week_included": 1,
        "n_team_games": 1,
        "team_games": [_row(1, "IND", "HOU")],
    }
    assert V2.build_card_v2("HOU", "IND", 2026, 2, empty_team)["available"] is False


def test_card_rates_use_prior_weeks_only():
    card = V2.build_card_v2("HOU", "IND", 2026, 3, _counts([1, 2, 3]))
    assert card["available"] is True
    assert card["through_week"] == 2
    assert card["target_through_week"] == 2
    assert card["actual_through_week"] == 2
    assert card["coverage_complete"] is True
    assert card["n_away"] == 2 and card["n_home"] == 2
    away_off = {r["key"]: r for r in card["blocks"][0]["rows"]}
    assert away_off["sack"]["off"] == pytest.approx(2 / 30)
    assert away_off["explosive"]["off"] == pytest.approx(6 / 60)
    home_def_sack = away_off["sack"]["def"]
    assert home_def_sack == pytest.approx(2 / 30)
    assert card["pace"]["away"]["plays"] == pytest.approx(60)
    assert card["pace"]["home"]["neutral"] == pytest.approx(40)


def test_season_separation_never_mixes_matching_weeks():
    c2026 = _counts([1, 2], season=2026)
    c2025 = _counts([1, 2], season=2025)
    for row in c2025["team_games"]:
        row["n_sacks"] = 25
        row["n_explosive"] = 50
    # lagged_team_rates isolates matching season even when rows from another season share weeks.
    mixed_rows = c2026["team_games"] + c2025["team_games"]
    rates_2026 = V2.lagged_team_rates(mixed_rows, 2026, 3)
    assert rates_2026["IND"]["off"]["sack"] == pytest.approx(2 / 30)
    assert rates_2026["IND"]["off"]["explosive"] == pytest.approx(6 / 60)
    # build_card_v2 refuses mismatched season metadata or foreign-season rows inside the file.
    assert V2.build_card_v2("HOU", "IND", 2026, 3, c2025)["available"] is False
    polluted = json.loads(json.dumps(c2026))
    polluted["team_games"].append(c2025["team_games"][0])
    polluted["n_team_games"] = len(polluted["team_games"])
    assert V2.validate_counts(polluted) is None
    assert V2.build_card_v2("HOU", "IND", 2026, 3, polluted)["available"] is False


def test_intermediate_week_gap_omits_card():
    gapped_weeks = [*range(1, 6), *range(7, 16)]  # week 6 missing
    counts = _counts(gapped_weeks)
    assert V2.validate_counts(counts) is None
    card = V2.build_card_v2("HOU", "IND", 2026, 16, counts)
    assert card["available"] is False
    assert card["coverage_complete"] is False


def test_inconsistent_metadata_is_rejected():
    base = _counts([1, 2, 3])
    assert V2.validate_counts(base) is not None

    bad_max = {**base, "max_week_included": 2}
    assert V2.validate_counts(bad_max) is None
    assert V2.build_card_v2("HOU", "IND", 2026, 4, bad_max)["available"] is False

    bad_count = {**base, "n_team_games": len(base["team_games"]) + 1}
    assert V2.validate_counts(bad_count) is None
    assert V2.build_card_v2("HOU", "IND", 2026, 4, bad_count)["available"] is False

    extra_week_row = json.loads(json.dumps(base))
    extra_week_row["team_games"].append(_row(4, "IND", "HOU"))
    extra_week_row["n_team_games"] = len(extra_week_row["team_games"])
    assert V2.validate_counts(extra_week_row) is None

    declared_extra_week = {**base, "weeks": [1, 2, 3, 4], "max_week_included": 4}
    assert V2.validate_counts(declared_extra_week) is None


def test_duplicate_season_week_team_is_rejected():
    base = _counts([1, 2])
    dup = json.loads(json.dumps(base))
    dup["team_games"].append(_row(2, "IND", "HOU", n_sacks=9))
    dup["n_team_games"] = len(dup["team_games"])
    assert V2.validate_counts(dup) is None
    assert V2.build_card_v2("HOU", "IND", 2026, 3, dup)["available"] is False


def test_future_week_beyond_counts_omits_card():
    doc = V2.load_counts(COUNTS)
    assert doc is not None
    assert doc["max_week_included"] == 15
    w16 = V2.build_card_v2("HOU", "IND", 2026, 16, doc)
    assert w16["available"] is True
    assert w16["target_through_week"] == 15
    assert w16["actual_through_week"] == 15
    assert w16["coverage_complete"] is True
    w17 = V2.build_card_v2("HOU", "IND", 2026, 17, doc)
    assert w17["available"] is False
    assert w17["target_through_week"] == 16
    assert w17["actual_through_week"] == 15
    assert w17["coverage_complete"] is False


def _minimal_doc(week: int = 12) -> dict:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "test_explain", Path(__file__).resolve().parent / "test_explain.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    doc = mod._minimal_v1_doc(with_explanation=False)
    g = doc["games"][0]
    g["kickoff_utc"] = "2099-11-29T18:00:00Z"
    g["game_id"] = f"2026_{week:02d}_IND_HOU"
    doc["week"] = week
    return doc


def _build(tmp_path: Path, week: int = 12):
    root = tmp_path / "repo"
    (root / f"predictions/2026/week{week:02d}").mkdir(parents=True)
    (root / f"predictions/2026/week{week:02d}/20261124T180000Z.json").write_text(
        json.dumps(_minimal_doc(week))
    )
    out = root / "site/_build"
    build_site(root=root, out=out)
    return out


def _pages(out: Path, week: int = 12) -> dict[str, str]:
    gid = f"2026_{week:02d}_IND_HOU.html"
    return {
        "es": (out / "partido" / gid).read_text(encoding="utf-8"),
        "en": (out / "en/game" / gid).read_text(encoding="utf-8"),
    }


def test_committed_counts_cover_published_weeks():
    doc = V2.load_counts(COUNTS)
    assert doc is not None
    assert doc["season"] == 2026
    assert doc["weeks"] == list(range(1, 16))
    assert doc["max_week_included"] == 15
    assert doc["n_team_games"] == 448
    assert len(doc["team_games"]) == 448
    weeks_rendered = []
    for week in range(11, 17):
        card = V2.build_card_v2("HOU", "IND", 2026, week, doc)
        if card["available"]:
            weeks_rendered.append(week)
    assert weeks_rendered == [11, 12, 13, 14, 15, 16]


def test_card_renders_in_both_languages_with_credit_and_disclaimer(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "ensemblitz.site.build.MU2.load_counts",
        lambda path=None: _counts([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]),
    )
    pages = _pages(_build(tmp_path, week=12))
    es, en = pages["es"], pages["en"]
    assert STRINGS["es"]["mu2.h"] in es and STRINGS["en"]["mu2.h"] in en
    assert "6,7" in es and "6.7" in en
    assert STRINGS["es"]["mu2.disclaimer"] in es
    assert STRINGS["en"]["mu2.disclaimer"] in en
    assert (
        "<strong>No entran en la probabilidad de victoria ni en el margen del modelo.</strong>"
        in es
    )
    assert "<strong>They do not enter the model's win probability or margin.</strong>" in en
    assert 'class="tape-list"' in es and 'class="tape-list"' in en
    assert 'class="tape-tick"' in es and 'class="tape-tick"' in en
    assert 'class="tm-mark"' in es and 'class="tm-mark"' in en
    assert STRINGS["es"]["mu2.league_avg"] in es
    assert STRINGS["en"]["mu2.league_avg"] in en
    assert STRINGS["es"]["mu2.scale_note"] in es
    assert STRINGS["en"]["mu2.scale_note"] in en
    assert "mu2-table" not in es and "mu2-table" not in en
    # CC BY 4.0 attribution and transformation notice in both languages.
    assert 'href="https://github.com/nflverse"' in es and 'href="https://github.com/nflverse"' in en
    assert 'href="https://creativecommons.org/licenses/by/4.0/"' in es
    assert 'href="https://creativecommons.org/licenses/by/4.0/"' in en
    assert "CC BY 4.0" in es and "CC BY 4.0" in en
    assert "agregados por equipo y jornada para calcular tasas históricas descriptivas" in es
    assert "aggregated by team and week to compute descriptive historical rates" in en
    # Corrected explosive-play polarity and Spanish lede.
    assert "produjo o sufrió" in es
    assert "jugada explosiva permitida, un valor más bajo" not in es
    assert "explosive plays allowed, a lower offensive value" not in en
    for html in (es, en):
        low = re.sub(r"<[^>]+>", " ", html).lower()
        for banned in (
            r"true pressure",
            r"man/zone",
            r"coverage shell",
            r"\bblitz\b",
            r"\bman/zone\b",
            r"orthogonal",
            r"ortogonal",
        ):
            assert not re.search(banned, low), banned
        assert "\u2014" not in html
        section = html[html.index(STRINGS["es" if html is es else "en"]["mu2.h"]) :]
        mu2_section = section.split("<h2>", 1)[0]
        assert "\u2013" not in mu2_section
        assert "<script" not in mu2_section


def test_league_rates_are_pooled_and_strictly_lagged():
    # Two prior weeks with unequal dropbacks so pooled rate differs from mean-of-means.
    rows = [
        {
            "game_id": "2026_01_HOU_IND",
            "season": 2026,
            "week": 1,
            "team": "HOU",
            "opp": "IND",
            "n_dropbacks": 10,
            "n_sacks": 1,
            "n_qb_hits": 2,
            "n_scrim": 20,
            "n_explosive": 2,
            "n_third": 4,
            "n_third_conv": 1,
            "n_rz_trips": 2,
            "n_rz_td": 1,
            "n_plays": 60,
            "n_neutral": 30,
        },
        {
            "game_id": "2026_01_HOU_IND",
            "season": 2026,
            "week": 1,
            "team": "IND",
            "opp": "HOU",
            "n_dropbacks": 40,
            "n_sacks": 8,
            "n_qb_hits": 10,
            "n_scrim": 60,
            "n_explosive": 10,
            "n_third": 12,
            "n_third_conv": 6,
            "n_rz_trips": 4,
            "n_rz_td": 3,
            "n_plays": 70,
            "n_neutral": 40,
        },
        # Week 2 must be excluded when predicting week 2.
        {
            "game_id": "2026_02_HOU_IND",
            "season": 2026,
            "week": 2,
            "team": "HOU",
            "opp": "IND",
            "n_dropbacks": 50,
            "n_sacks": 25,
            "n_qb_hits": 30,
            "n_scrim": 50,
            "n_explosive": 25,
            "n_third": 10,
            "n_third_conv": 10,
            "n_rz_trips": 5,
            "n_rz_td": 5,
            "n_plays": 100,
            "n_neutral": 80,
        },
    ]
    counts = {
        "season": 2026,
        "weeks": [1, 2],
        "max_week_included": 2,
        "n_team_games": len(rows),
        "team_games": rows,
    }
    card = V2.build_card_v2("IND", "HOU", 2026, 2, counts)
    assert card["available"] is True
    assert card["n_league_team_games"] == 2
    assert card["league"]["sack"] == (1 + 8) / (10 + 40)
    assert card["league"]["qb_hit"] == (2 + 10) / (10 + 40)
    assert card["league"]["explosive"] == (2 + 10) / (20 + 60)
    assert card["league"]["third"] == (1 + 6) / (4 + 12)
    assert card["league"]["rz_td"] == (1 + 3) / (2 + 4)
    assert card["league"]["pace"] == (60 + 70) / 2
    assert card["league"]["neutral_pace"] == (30 + 40) / 2

    unavailable = V2.build_card_v2("IND", "HOU", 2026, 1, counts)
    assert unavailable["available"] is False
    assert unavailable["league"] is None
    assert unavailable["n_league_team_games"] is None


def test_card_omitted_when_counts_are_absent(tmp_path, monkeypatch):
    monkeypatch.setattr("ensemblitz.site.build.MU2.load_counts", lambda path=None: None)
    pages = _pages(_build(tmp_path, week=12))
    assert STRINGS["es"]["mu2.h"] not in pages["es"]
    assert STRINGS["en"]["mu2.h"] not in pages["en"]
    assert "tape-list" not in pages["es"]
    assert "mu2-table" not in pages["es"]


def test_week_one_page_omits_the_card(tmp_path, monkeypatch):
    monkeypatch.setattr("ensemblitz.site.build.MU2.load_counts", lambda path=None: _counts([1]))
    pages = _pages(_build(tmp_path, week=1), week=1)
    assert STRINGS["es"]["mu2.h"] not in pages["es"]
    assert "tape-list" not in pages["en"]
    assert "mu2-table" not in pages["en"]


def test_mu2_strings_share_keys():
    assert {k for k in STRINGS["es"] if k.startswith("mu2.")} == {
        k for k in STRINGS["en"] if k.startswith("mu2.")
    }
