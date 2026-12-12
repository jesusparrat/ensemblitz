"""Season projection: determinism, conservation, tiebreakers, leverage and input coherence."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pytest

from ensemblitz import playoffs as PO

ROOT = Path(__file__).resolve().parents[1]
IX = PO.TEAM_IX


@pytest.fixture(scope="module")
def schedule() -> list[dict]:
    return PO.load_schedule()


def _fresh() -> None:
    PO._CACHE.clear()


def _projection(schedule, probs=None, n_sims=PO.N_SIMS, leverage_week=None):
    games = [dict(g) for g in schedule]
    todo = [g for g in games if g["home_score"] is None]
    probs = probs or {g["id"]: 0.55 for g in todo}
    cutoff = min((g["week"] for g in todo), default=None)
    return PO.simulate(games, probs, cutoff_week=cutoff, leverage_week=leverage_week, n_sims=n_sims)


# ---------------------------------------------------------------- schedule
def test_packaged_schedule_is_a_full_17_game_season(schedule):
    assert len(schedule) == 272
    counts = {t: 0 for t in PO.TEAMS}
    for g in schedule:
        counts[g["home"]] += 1
        counts[g["away"]] += 1
    assert set(counts.values()) == {17}
    assert {g["week"] for g in schedule} == set(range(1, 19))


def _has_scores(g: dict) -> bool:
    return g.get("home_score") is not None and g.get("away_score") is not None


def _check_record(g: dict, r: dict) -> str:
    """Compare one published result record with its fixture game.

    Returns "unplayed" for a record with neither result nor total and "matched" for a
    complete record equal to the fixture scores. A partial record (only one of result or
    total) is a data error and fails with the game id.
    """
    gid = r.get("game_id")
    result, total = r.get("result"), r.get("total")
    if result is None and total is None:
        return "unplayed"
    if result is None or total is None:
        raise AssertionError(
            f"{gid}: partial result record (result={result!r}, total={total!r}); "
            "both must be present or both absent"
        )
    if not _has_scores(g):
        return "overlay"  # newer than the packaged scores: apply_results supplies them
    assert g["home_score"] - g["away_score"] == result, f"{gid}: margin differs from result"
    assert g["home_score"] + g["away_score"] == total, f"{gid}: total differs from result"
    return "matched"


def _overlay_matches(schedule, results_dir) -> int:
    """Every complete record, packaged or not, must end up equal to the overlaid scores."""
    by_id = {g["id"]: g for g in PO.apply_results(schedule, results_dir)}
    n = 0
    for p in sorted(results_dir.glob("*/week*.json")):
        for r in json.loads(p.read_text(encoding="utf-8")):
            if r.get("result") is None or r.get("total") is None:
                continue
            g = by_id[r["game_id"]]
            assert _has_scores(g), r["game_id"]
            assert g["home_score"] - g["away_score"] == r["result"], r["game_id"]
            assert g["home_score"] + g["away_score"] == r["total"], r["game_id"]
            n += 1
    return n


def test_packaged_scores_match_published_results(schedule):
    by_id = {g["id"]: g for g in schedule}
    states = []
    for p in sorted((ROOT / "results" / "2026").glob("week*.json")):
        for r in json.loads(p.read_text(encoding="utf-8")):
            states.append(_check_record(by_id[r["game_id"]], r))
    assert "matched" in states
    complete = sum(x in ("matched", "overlay") for x in states)
    assert _overlay_matches(schedule, ROOT / "results") == complete


def test_partial_result_record_fails_with_the_game_id(schedule):
    g = next(x for x in schedule if _has_scores(x))
    for rec in (
        {"game_id": g["id"], "result": 3.0, "total": None},
        {"game_id": g["id"], "result": None, "total": 41.0},
        {"game_id": g["id"], "total": 41.0},
    ):
        with pytest.raises(AssertionError, match=f"{g['id']}: partial result record"):
            _check_record(g, rec)


def test_complete_record_matches_exactly_and_overlay_leaves_input_untouched(schedule, tmp_path):
    g = next(x for x in schedule if _has_scores(x))
    rec = {
        "game_id": g["id"],
        "result": float(g["home_score"] - g["away_score"]),
        "total": float(g["home_score"] + g["away_score"]),
    }
    assert _check_record(g, rec) == "matched"
    with pytest.raises(AssertionError, match="margin differs"):
        _check_record(g, dict(rec, result=rec["result"] + 1))
    pending = next(x for x in schedule if not _has_scores(x))
    (tmp_path / "2026").mkdir()
    (tmp_path / "2026" / "week99.json").write_text(
        json.dumps([{"game_id": pending["id"], "result": 7.0, "total": 41.0}])
    )
    before = [dict(x) for x in schedule]
    out = PO.apply_results(schedule, tmp_path)
    got = next(x for x in out if x["id"] == pending["id"])
    assert (got["home_score"], got["away_score"]) == (24, 17)
    assert schedule == before and not _has_scores(pending)
    assert all(a is not b for a, b in zip(out, schedule, strict=True))


def test_unplayed_record_does_not_overwrite_the_fixture_and_stays_unplayed(schedule, tmp_path):
    pending = next(x for x in schedule if not _has_scores(x))
    played = next(x for x in schedule if _has_scores(x))
    recs = [
        {"game_id": pending["id"], "result": None, "total": None},
        {"game_id": played["id"], "result": None, "total": None},
    ]
    assert [_check_record(pending, recs[0]), _check_record(played, recs[1])] == [
        "unplayed",
        "unplayed",
    ]
    (tmp_path / "2026").mkdir()
    (tmp_path / "2026" / "week99.json").write_text(json.dumps(recs))
    out = {x["id"]: x for x in PO.apply_results(schedule, tmp_path)}
    assert not _has_scores(out[pending["id"]])
    kept = out[played["id"]]
    assert (kept["home_score"], kept["away_score"]) == (played["home_score"], played["away_score"])
    probs, cutoff, _, _ = PO.game_probabilities(list(out.values()), {}, 2026)
    assert pending["id"] in probs and played["id"] not in probs
    assert cutoff <= pending["week"]


def test_results_override_the_packaged_scores(schedule, tmp_path):
    g = next(x for x in schedule if x["home_score"] is None)
    (tmp_path / "2026").mkdir()
    (tmp_path / "2026" / "week99.json").write_text(
        json.dumps([{"game_id": g["id"], "result": 7.0, "total": 41.0}])
    )
    out = PO.apply_results(schedule, tmp_path)
    got = next(x for x in out if x["id"] == g["id"])
    assert (got["home_score"], got["away_score"]) == (24, 17)
    assert g["home_score"] is None


# ---------------------------------------------------------------- determinism and speed
def test_same_seed_gives_identical_results_and_other_seed_differs(schedule):
    _fresh()
    a = _projection(schedule)
    _fresh()
    b = _projection(schedule)
    assert a.teams == b.teams
    c = PO.simulate(
        [dict(g) for g in schedule],
        {g["id"]: 0.55 for g in schedule if g["home_score"] is None},
        cutoff_week=13,
        seed=1,
    )
    assert c.teams != a.teams


def test_ten_thousand_trials_run_in_under_two_seconds(schedule):
    _fresh()
    t0 = time.perf_counter()
    proj = _projection(schedule)
    assert time.perf_counter() - t0 < 2.0
    assert proj.n_sims == 10_000 and proj.seed == 20260


# ---------------------------------------------------------------- invariants
def test_probabilities_are_conserved_per_conference_and_division(schedule):
    proj = _projection(schedule)
    for conf in ("AFC", "NFC"):
        rows = [r for r in proj.teams.values() if r["conference"] == conf]
        assert sum(r["make_playoffs_prob"] for r in rows) == pytest.approx(7.0, abs=1e-9)
        assert sum(r["win_division_prob"] for r in rows) == pytest.approx(4.0, abs=1e-9)
        assert sum(r["first_seed_prob"] for r in rows) == pytest.approx(1.0, abs=1e-9)
    for name, (_, _, teams) in PO.DIVISIONS.items():
        assert sum(proj.teams[t]["win_division_prob"] for t in teams) == pytest.approx(1.0), name


def test_seed_division_playoff_chain_is_monotonic(schedule):
    proj = _projection(schedule)
    for r in proj.teams.values():
        assert 0 <= r["first_seed_prob"] <= r["win_division_prob"] <= r["make_playoffs_prob"] <= 1
        assert 0 <= r["expected_wins"] <= 17


def test_expected_wins_are_current_wins_plus_what_is_left(schedule):
    proj = _projection(schedule)
    for r in proj.teams.values():
        left = 17 - r["wins"] - r["losses"] - r["ties"]
        assert (
            r["wins"] + 0.5 * r["ties"] <= r["expected_wins"] <= r["wins"] + 0.5 * r["ties"] + left
        )


def test_a_finished_season_gives_exact_zero_and_one(schedule):
    games = [dict(g) for g in schedule]
    for i, g in enumerate(games):
        if g["home_score"] is None:
            g["home_score"], g["away_score"] = (24, 17) if i % 3 else (13, 20)
    proj = PO.simulate(games, {}, cutoff_week=None)
    assert proj.remaining_games == 0
    for conf in ("AFC", "NFC"):
        rows = [r for r in proj.teams.values() if r["conference"] == conf]
        assert all(r["make_playoffs_prob"] in (0.0, 1.0) for r in rows)
        assert sum(r["make_playoffs_prob"] for r in rows) == 7.0
        assert sum(r["win_division_prob"] for r in rows) == 4.0
        assert sum(r["first_seed_prob"] for r in rows) == 1.0


def _play_through(games, last_played_week, *, winner=None, loser=None):
    """Copy of ``games`` with every unplayed game through ``last_played_week`` decided.

    ``winner`` always wins its remaining games in that window; ``loser`` always loses.
    Other games are awarded to the home team. Weeks after ``last_played_week`` stay open.
    """
    out = [dict(g) for g in games]
    for g in out:
        if g["home_score"] is not None or g["week"] > last_played_week:
            continue
        if winner in (g["home"], g["away"]):
            home_win = winner == g["home"]
        elif loser in (g["home"], g["away"]):
            home_win = loser == g["away"]
        else:
            home_win = True
        g["home_score"], g["away_score"] = (24, 17) if home_win else (17, 24)
    return out


def _afc_windows(proj):
    rows = {}
    for t, r in proj.teams.items():
        if r["conference"] != "AFC":
            continue
        left = 17 - r["wins"] - r["losses"] - r["ties"]
        rows[t] = (r, left, r["wins"], r["wins"] + left)
    return rows


def test_clinched_and_eliminated_teams_while_games_remain(schedule):
    # Two weeks left: a 14-1 club cannot be caught, a 1-14 club cannot reach the 7th seed.
    open_weeks = sorted({g["week"] for g in schedule if g["home_score"] is None})
    assert len(open_weeks) >= 3
    clinch, out = "BUF", "TEN"
    games = _play_through(schedule, open_weeks[-3], winner=clinch, loser=out)
    todo = [g for g in games if g["home_score"] is None]
    assert {g["week"] for g in todo} == set(open_weeks[-2:])
    assert any(clinch in (g["home"], g["away"]) for g in todo)
    assert any(out in (g["home"], g["away"]) for g in todo)
    probs = {g["id"]: 0.5 for g in todo}
    cutoff = min(g["week"] for g in todo)
    _fresh()
    proj = PO.simulate(games, probs, cutoff_week=cutoff, leverage_week=cutoff)
    assert proj.remaining_games == len(todo) > 0
    locked, dead = proj.teams[clinch], proj.teams[out]
    assert locked["record"] == "14-1" and dead["record"] == "1-14"
    windows = _afc_windows(proj)
    _, _, clinch_floor, _ = windows[clinch]
    _, _, _, out_ceil = windows[out]
    assert max(ceil for t, (_, _, _, ceil) in windows.items() if t != clinch) < clinch_floor
    floors = sorted((floor for t, (_, _, floor, _) in windows.items() if t != out), reverse=True)
    assert floors[6] > out_ceil
    assert locked["make_playoffs_prob"] == 1.0
    assert dead["make_playoffs_prob"] == 0.0
    for week in sorted({g["week"] for g in todo}):
        page = PO.simulate(games, probs, cutoff_week=cutoff, leverage_week=week)
        sides = [
            side
            for lv in page.leverage
            for side in (lv["home_side"], lv["away_side"])
            if side["team"] in {clinch, out}
        ]
        assert sides, f"{clinch}/{out} should still play in week {week}"
        for side in sides:
            assert side["swing"] == 0.0
            assert side["if_win"] == side["if_loss"]
            expected = 1.0 if side["team"] == clinch else 0.0
            assert side["if_win"] == expected


def test_a_finished_season_has_no_cutoff_and_no_leverage(schedule):
    games = [dict(g) for g in schedule]
    for i, g in enumerate(games):
        if g["home_score"] is None:
            g["home_score"], g["away_score"] = (24, 17) if i % 3 else (13, 20)
    probs, cutoff, n_frozen, n_rating = PO.game_probabilities(games, {}, 2026)
    assert (probs, cutoff, n_frozen, n_rating) == ({}, None, 0, 0)
    proj = PO.simulate(games, probs, cutoff_week=cutoff, leverage_week=cutoff)
    assert proj.remaining_games == 0
    assert proj.cutoff_week is None
    assert proj.leverage == []
    from ensemblitz.site.build import _leverage_view

    assert _leverage_view(proj, []) == []


def test_record_counts_locked_results_with_ties(schedule):
    games = [dict(g) for g in schedule]
    first = next(g for g in games if g["home_score"] is not None)
    first["away_score"] = first["home_score"]
    probs = {g["id"]: 0.5 for g in games if g["home_score"] is None}
    proj = PO.simulate(games, probs, cutoff_week=13)
    for team in (first["home"], first["away"]):
        r = proj.teams[team]
        assert r["ties"] == 1
        assert r["record"] == f"{r['wins']}-{r['losses']}-1"


# ---------------------------------------------------------------- tiebreakers
def _div_world(edits: dict[tuple[str, str], float], extra_games: dict[tuple[str, str], float]):
    """Wins matrix with two games per divisional pair, plus chosen non-division games.

    ``edits[(a, b)]`` is the wins of ``a`` over ``b`` (of 2 games); the rest of the pair goes to ``b``.
    ``extra_games[(a, b)]`` is a single game that ``a`` wins when 1.0 and loses when 0.0.
    """
    n = len(PO.TEAMS)
    G = np.zeros((n, n), dtype=np.float32)
    W = np.zeros((1, n, n), dtype=np.float32)
    for _, _, teams in PO.DIVISIONS.values():
        for i, a in enumerate(teams):
            for b in teams[i + 1 :]:
                G[IX[a], IX[b]] = G[IX[b], IX[a]] = 2
                wa = edits.get((a, b), 1.0)
                W[0, IX[a], IX[b]], W[0, IX[b], IX[a]] = wa, 2 - wa
    for (a, b), win in extra_games.items():
        G[IX[a], IX[b]] += 1
        G[IX[b], IX[a]] += 1
        W[0, IX[a], IX[b]] += win
        W[0, IX[b], IX[a]] += 1 - win
    return W, G


def _season(W, G):
    s = PO._Season(W, G, np.zeros((1, len(PO.TEAMS)), dtype=np.float32))
    return s


def _div_order(W, G, teams):
    s = _season(W, G)
    idx = np.array([IX[t] for t in teams])
    order = PO._rank(s, idx, np.ones((1, len(idx)), dtype=bool), "div")[0]
    return [teams[i] for i in order]


EAST = ("BUF", "MIA", "NE", "NYJ")


def test_division_head_to_head_beats_a_better_division_record():
    # BUF and MIA both finish on 4 wins; BUF swept MIA but MIA has the better division record.
    edits = {
        ("BUF", "MIA"): 2,
        ("BUF", "NE"): 1,
        ("BUF", "NYJ"): 0,
        ("MIA", "NE"): 2,
        ("MIA", "NYJ"): 2,
        ("NE", "NYJ"): 1,
    }
    W, G = _div_world(edits, {("BUF", "HOU"): 1.0})
    s = _season(W, G)
    assert s.wins[0, IX["BUF"]] == s.wins[0, IX["MIA"]] == 4
    assert s.div_pct[0, IX["MIA"]] > s.div_pct[0, IX["BUF"]]
    assert _div_order(W, G, EAST)[:2] == ["BUF", "MIA"]


def test_division_record_decides_when_the_head_to_head_is_split():
    edits = {
        ("BUF", "MIA"): 1,
        ("BUF", "NE"): 2,
        ("BUF", "NYJ"): 0,
        ("MIA", "NE"): 1,
        ("MIA", "NYJ"): 2,
        ("NE", "NYJ"): 1,
    }
    W, G = _div_world(edits, {("BUF", "HOU"): 1.0})
    s = _season(W, G)
    assert s.wins[0, IX["BUF"]] == s.wins[0, IX["MIA"]] == 4
    assert _div_order(W, G, EAST)[:2] == ["MIA", "BUF"]


def _conf_order(W, G, teams):
    s = _season(W, G)
    afc = PO._CONF_IDX["AFC"]
    pos = {int(i): k for k, i in enumerate(afc)}
    elig = np.zeros((1, len(afc)), dtype=bool)
    for t in teams:
        elig[0, pos[IX[t]]] = True
    order = PO._rank(s, afc, elig, "conf")[0]
    return [PO.TEAMS[afc[i]] for i in order][: len(teams)]


@pytest.mark.parametrize("a,b", [("BUF", "HOU"), ("HOU", "BUF")])
def test_conference_record_breaks_a_cross_division_tie_without_a_common_game(a, b):
    # a beats a conference opponent, b beats an NFC team: same wins, a has the better conference record.
    W, G = _div_world({}, {(a, "DEN"): 1.0, (b, "SF"): 1.0})
    s = _season(W, G)
    assert s.wins[0, IX[a]] == s.wins[0, IX[b]] == 4
    assert s.conf_pct[0, IX[a]] > s.conf_pct[0, IX[b]]
    assert _conf_order(W, G, (a, b)) == [a, b]
    assert _conf_order(W, G, (b, a)) == [a, b]


def test_cross_division_head_to_head_beats_conference_record():
    # BUF beat HOU, but HOU has the better conference record. Both finish on equal wins.
    extra = {("BUF", "HOU"): 1.0, ("HOU", "DEN"): 1.0, ("LV", "BUF"): 1.0, ("LAC", "BUF"): 1.0}
    W, G = _div_world({}, extra)
    s = _season(W, G)
    buf, hou = IX["BUF"], IX["HOU"]
    assert s.wins[0, buf] == s.wins[0, hou]
    assert s.conf_pct[0, hou] > s.conf_pct[0, buf]
    assert _conf_order(W, G, ("BUF", "HOU")) == ["BUF", "HOU"]
    assert _conf_order(W, G, ("HOU", "BUF")) == ["BUF", "HOU"]


def test_same_division_teams_in_a_wild_card_tie_follow_their_division_order():
    # BUF swept MIA, so MIA must not be placed ahead of BUF even with the best conference record.
    edits = {
        ("BUF", "MIA"): 2,
        ("BUF", "NE"): 0,
        ("BUF", "NYJ"): 1,
        ("MIA", "NE"): 2,
        ("MIA", "NYJ"): 2,
    }
    W, G = _div_world(edits, {("BUF", "SF"): 1.0, ("HOU", "LA"): 1.0})
    s = _season(W, G)
    buf, mia, hou = IX["BUF"], IX["MIA"], IX["HOU"]
    assert s.wins[0, buf] == s.wins[0, mia] == s.wins[0, hou]
    assert s.conf_pct[0, mia] > s.conf_pct[0, buf]
    s.divrank[0, buf], s.divrank[0, mia] = 0, 1
    afc = PO._CONF_IDX["AFC"]
    pos = {int(i): k for k, i in enumerate(afc)}
    elig = np.zeros((1, len(afc)), dtype=bool)
    for t in (buf, mia, hou):
        elig[0, pos[t]] = True
    order = [int(afc[i]) for i in PO._rank(s, afc, elig, "conf")[0][:3]]
    assert order.index(buf) < order.index(mia)
    assert order[-1] == mia


def test_division_order_is_resolved_before_the_wild_card_among_mates():
    n = len(PO.TEAMS)
    G = np.zeros((n, n), dtype=np.float32)
    W = np.zeros((1, n, n), dtype=np.float32)
    for _, _, teams in PO.DIVISIONS.values():
        for i, a in enumerate(teams):
            for b in teams[i + 1 :]:
                G[IX[a], IX[b]] = G[IX[b], IX[a]] = 2
                W[0, IX[a], IX[b]] = W[0, IX[b], IX[a]] = 1
    res = PO.standings(W, G, np.arange(n, dtype=np.float32)[None] / n)
    assert res["make_playoffs"][0].sum() == 14
    assert res["win_division"][0].sum() == 8
    assert res["first_seed"][0].sum() == 2


# ---------------------------------------------------------------- leverage
def test_leverage_is_the_conditional_swing_from_the_same_trials(schedule):
    proj = _projection(schedule, leverage_week=13)
    assert {x["week"] for x in proj.leverage} == {13}
    for lv in proj.leverage:
        for side in (lv["home_side"], lv["away_side"]):
            assert 0 <= side["swing"] <= 1
            assert side["swing"] == pytest.approx(abs(side["if_win"] - side["if_loss"]))
        assert lv["max_swing"] == max(lv["home_side"]["swing"], lv["away_side"]["swing"])
        assert lv["combined_swing"] == pytest.approx(
            lv["home_side"]["swing"] + lv["away_side"]["swing"]
        )
    swings = [x["combined_swing"] for x in proj.leverage]
    assert swings == sorted(swings, reverse=True)


def test_leverage_obeys_the_law_of_total_probability_on_the_same_trials(schedule):
    games = [dict(g) for g in schedule]
    todo = [g for g in games if g["home_score"] is None]
    probs = {g["id"]: 0.55 for g in todo}
    proj = PO.simulate(games, probs, cutoff_week=13, leverage_week=13, n_sims=2000, seed=5)
    rng = np.random.default_rng(5)
    home_win = rng.random((2000, len(todo))) < np.array([probs[g["id"]] for g in todo])
    for lv in proj.leverage:
        k = next(i for i, g in enumerate(todo) if g["id"] == lv["id"])
        w = home_win[:, k].mean()
        side = lv["home_side"]
        mix = w * side["if_win"] + (1 - w) * side["if_loss"]
        assert mix == pytest.approx(proj.teams[lv["home"]]["make_playoffs_prob"], abs=1e-9)


def test_decided_matchups_have_zero_leverage(schedule):
    games = [dict(g) for g in schedule]
    for g in games:
        if g["home_score"] is None and g["week"] < 18:
            g["home_score"], g["away_score"] = (30, 10) if g["home"] < g["away"] else (10, 30)
    todo = [g for g in games if g["home_score"] is None]
    proj = PO.simulate(games, {g["id"]: 0.5 for g in todo}, cutoff_week=18, leverage_week=18)
    fixed = {t for t, r in proj.teams.items() if r["make_playoffs_prob"] in (0.0, 1.0)}
    decided = [x for x in proj.leverage if x["home"] in fixed and x["away"] in fixed]
    assert decided, "week 18 should contain a matchup between two decided teams"
    for lv in decided:
        assert lv["combined_swing"] == 0.0 and lv["max_swing"] == 0.0
    assert any(x["combined_swing"] > 0 for x in proj.leverage)


# ---------------------------------------------------------------- input coherence
def _doc(games: list[tuple[str, float]]) -> dict:
    return {"games": [{"game_id": gid, "headline": {"home_win_prob": p}} for gid, p in games]}


def test_first_unplayed_week_uses_the_frozen_headline_probability(schedule):
    wk13 = [g for g in schedule if g["week"] == 13]
    preds = {(2026, 13): _doc([(g["id"], 0.123) for g in wk13])}
    probs, cutoff, n_frozen, n_rating = PO.game_probabilities(
        PO.apply_results(schedule, None), preds, 2026
    )
    assert cutoff == 13
    assert n_frozen == len(wk13)
    assert all(probs[g["id"]] == 0.123 for g in wk13)
    assert n_rating == len([g for g in schedule if g["home_score"] is None]) - len(wk13)
    assert all(probs[g["id"]] != 0.123 for g in schedule if g["week"] > 13)


def test_later_weeks_come_from_ratings_not_from_snapshots(schedule):
    wk14 = [g for g in schedule if g["week"] == 14]
    preds = {(2026, 14): _doc([(g["id"], 0.01) for g in wk14])}
    probs, cutoff, n_frozen, _ = PO.game_probabilities(schedule, preds, 2026)
    assert cutoff == 13 and n_frozen == 0
    assert all(probs[g["id"]] != 0.01 for g in wk14)


def test_playing_the_cutoff_week_advances_the_snapshot_and_rolls_elo(schedule, tmp_path):
    """Cutoff, frozen probabilities and Elo follow the first unplayed week, not a fixed week number."""
    games = [dict(g) for g in schedule]
    open_weeks = sorted({g["week"] for g in games if g["home_score"] is None})
    assert len(open_weeks) >= 2
    first, second = open_weeks[0], open_weeks[1]
    wk_first = [g for g in games if g["week"] == first]
    wk_second = [g for g in games if g["week"] == second]
    later = [g for g in games if g["week"] > second and g["home_score"] is None]
    preds = {
        (2026, first): {
            "games": [
                {
                    "game_id": g["id"],
                    "headline": {"home_win_prob": 0.111},
                    "explanation": {"elo": {"home_rating": 1600.0, "away_rating": 1400.0}},
                    "home_team": g["home"],
                    "away_team": g["away"],
                }
                for g in wk_first
            ]
        },
        (2026, second): _doc([(g["id"], 0.321) for g in wk_second]),
    }
    probs, cutoff, n_frozen, _ = PO.game_probabilities(games, preds, 2026)
    assert cutoff == first and n_frozen == len(wk_first)
    assert all(probs[g["id"]] == 0.111 for g in wk_first)
    before = PO.elo_ratings(preds, games, 2026)
    sample = wk_first[0]
    assert before[sample["home"]] == 1600.0
    assert before[sample["away"]] == 1400.0

    (tmp_path / "2026").mkdir()
    (tmp_path / "2026" / f"week{first}.json").write_text(
        json.dumps([{"game_id": g["id"], "result": 14.0, "total": 40.0} for g in wk_first])
    )
    played = PO.apply_results(games, tmp_path)
    assert all(
        g["home_score"] == 27 and g["away_score"] == 13 for g in played if g["week"] == first
    )
    after = PO.elo_ratings(preds, played, 2026)
    from ensemblitz.features.ratings import Elo

    elo = Elo(PO.ELO)
    elo.r[sample["home"]], elo.r[sample["away"]] = 1600.0, 1400.0
    elo.update(sample["home"], sample["away"], 14, sample["neutral"])
    assert after[sample["home"]] == pytest.approx(elo.r[sample["home"]])
    assert after[sample["away"]] == pytest.approx(elo.r[sample["away"]])
    assert after[sample["home"]] != before[sample["home"]]

    probs, cutoff, n_frozen, n_rating = PO.game_probabilities(played, preds, 2026)
    assert cutoff == second
    assert n_frozen == len(wk_second)
    assert all(probs[g["id"]] == 0.321 for g in wk_second)
    assert all(g["id"] not in probs for g in wk_first)
    assert n_rating == len(later)
    assert all(probs[g["id"]] != 0.321 for g in later)


def test_published_projection_uses_the_frozen_probabilities_of_the_pending_games():
    from ensemblitz.site.build import load_inputs

    inputs = load_inputs(ROOT)
    games = PO.apply_results(PO.load_schedule(), ROOT / "results")
    unplayed = [g for g in games if not _has_scores(g)]
    cutoff = min(g["week"] for g in unplayed)
    pending_week = {g["id"] for g in unplayed if g["week"] == cutoff}
    doc = inputs["preds"][(2026, cutoff)]
    snapshot = {
        g["game_id"]
        for g in doc["games"]
        if (g.get("headline") or {}).get("home_win_prob") is not None
    }
    frozen_ids = snapshot & pending_week
    played_ids = {g["id"] for g in games if g["week"] == cutoff and _has_scores(g)}
    probs, cw, n_frozen, n_rating = PO.game_probabilities(games, inputs["preds"], 2026)
    proj = PO.build_projection(ROOT, inputs["preds"])
    assert cw == cutoff and proj.cutoff_week == cutoff
    assert frozen_ids and n_frozen == len(frozen_ids) and proj.frozen_games == len(frozen_ids)
    assert proj.rating_games == n_rating
    assert proj.remaining_games == proj.frozen_games + proj.rating_games == len(unplayed)
    leverage_ids = {x["id"] for x in proj.leverage}
    assert leverage_ids <= pending_week
    assert played_ids.isdisjoint(probs) and played_ids.isdisjoint(leverage_ids)


def _rated_doc(week: int, gid: str, home: str, away: str, rh: float, ra: float) -> dict:
    return {
        "games": [
            {
                "game_id": gid,
                "explanation": {"elo": {"home_rating": rh, "away_rating": ra}},
                "home_team": home,
                "away_team": away,
            }
        ]
    }


def test_elo_ratings_roll_forward_the_last_rated_game(schedule):
    g = next(x for x in schedule if x["week"] == 1)
    preds = {(2026, 1): _rated_doc(1, g["id"], g["home"], g["away"], 1600.0, 1500.0)}
    r = PO.elo_ratings(preds, schedule, 2026)
    from ensemblitz.features.ratings import Elo

    elo = Elo(PO.ELO)
    elo.r[g["home"]], elo.r[g["away"]] = 1600.0, 1500.0
    elo.update(g["home"], g["away"], g["home_score"] - g["away_score"], g["neutral"])
    assert r[g["home"]] == pytest.approx(elo.r[g["home"]])
    assert r[g["away"]] == pytest.approx(elo.r[g["away"]])
    untouched = next(t for t in PO.TEAMS if t not in (g["home"], g["away"]))
    assert r[untouched] == PO.ELO.base


def test_published_elo_ratings_reproduce_the_next_snapshot():
    from ensemblitz.site.build import load_inputs

    inputs = load_inputs(ROOT)
    games = PO.apply_results(PO.load_schedule(), ROOT / "results")
    wk12 = {(2026, 12): inputs["preds"][(2026, 12)]}
    rolled = PO.elo_ratings(wk12, games, 2026)
    rated12 = {
        t
        for pg in wk12[(2026, 12)]["games"]
        if (pg.get("explanation") or {}).get("elo")
        for t in (pg["home_team"], pg["away_team"])
    }
    checked = 0
    for pg in inputs["preds"][(2026, 13)]["games"]:
        e = pg["explanation"]["elo"]
        for team, key in ((pg["home_team"], "home_rating"), (pg["away_team"], "away_rating")):
            if team in rated12:
                assert rolled[team] == pytest.approx(e[key], abs=0.2), team
                checked += 1
    assert checked >= 10


def test_no_network_is_touched(monkeypatch, schedule):
    import socket

    def boom(*a, **k):
        raise AssertionError("network access")

    monkeypatch.setattr(socket, "socket", boom)
    _fresh()
    _projection(schedule, n_sims=200)
