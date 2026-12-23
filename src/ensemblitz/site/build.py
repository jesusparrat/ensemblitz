"""Render predictions/, results/ and reports/ into a static, bilingual site.

Spanish pages live at the site root, English pages under ``en/``. The data layer
(``_game``, ``_history``) is language independent; text is produced per language through
``i18n.Lang`` and the string tables in ``strings.py``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from ensemblitz import config as C
from ensemblitz import contract_io
from ensemblitz import ledger as L
from ensemblitz import news as N
from ensemblitz import outcome_bands as OB
from ensemblitz import playoffs as PO
from ensemblitz.data.stadiums import HOME_STADIUMS, haversine_km
from ensemblitz.explain import DISCREPANCY_10PP_HISTORY as DISC
from ensemblitz.site import charts, og
from ensemblitz.site import matchup_v2 as MU2
from ensemblitz.site import pit_timeline as PIT
from ensemblitz.site.i18n import LANGS, Lang
from ensemblitz.site.matchup import build_card
from ensemblitz.site.names import TEAMS, full
from ensemblitz.site.strings import STRINGS

HERE = Path(__file__).parent
REPO_URL = "https://github.com/jesusparrat/ensemblitz"
DEFAULT_BASE_URL = "https://jesusparrat.github.io/ensemblitz"
GOATCOUNTER_CODE_RE = re.compile(r"^[a-z0-9-]+$")
TEAM_OPTIONS = sorted(((abbr, full(abbr)) for abbr in TEAMS), key=lambda x: x[1])
FLAG_PP = 10  # fixed >= 10 printed percentage points gap that marks a reading disagreement
HFA = 1.8  # home-field advantage in points (Kalman hyper-parameter, see reports/backtest.json)
ROUTES = {
    "es": {
        "home": "index.html",
        "week": "jornada/{}.html",
        "game": "partido/{}.html",
        "history": "historial.html",
        "method": "metodo.html",
        "verify": "verificar.html",
        "playoffs": "playoffs.html",
    },
    "en": {
        "home": "en/index.html",
        "week": "en/week/{}.html",
        "game": "en/game/{}.html",
        "history": "en/history.html",
        "method": "en/method.html",
        "verify": "en/verify.html",
        "playoffs": "en/playoffs.html",
    },
}
MODEL_KEYS = ["market", "elo", "kf", "lgbm", "lgbm_mkt", "sim", "ens"]
# Official published record: only this season may enter the track record or proof strip.
OFFICIAL_RECORD_SEASON = 2026


# ---------------------------------------------------------------- number helpers
def shown_pct(x: float) -> int:
    """The whole percentage the page prints for a probability."""
    return int(f"{x * 100:.0f}")


LEVERAGE_TOP = 3
LEVERAGE_SECOND_SIDE_PTS = 10  # the other team of a game is named too when it swings this much


def _clamped_pct(p: float) -> int:
    """Printed whole percentage that never shows a false 0 or 100 (only exact 0 and 1 do)."""
    if p <= 0.0 or p >= 1.0:
        return 100 if p >= 1.0 else 0
    return min(99, max(1, shown_pct(p)))


def prob_text(L: Lang, p: float) -> str:
    """Season-table probability: exact 0 and 1 print as such, near misses as <1 % and >99 %."""
    if 0.0 < p < 0.005:
        return L.text("po.lt1")
    if 0.995 <= p < 1.0:
        return L.text("po.gt99")
    return L.pct(p)


def _leverage_view(proj: PO.Projection, games: list[dict], limit: int = LEVERAGE_TOP) -> list[dict]:
    """Top games of the published week by playoff swing, in printed whole percentages."""
    kick = {g["id"]: g["kick_utc"] for g in games}
    out = []
    for lv in proj.leverage:
        if lv["id"] not in kick:
            continue
        sides = []
        for side in (lv["home_side"], lv["away_side"]):
            if side["if_win"] is None or side["if_loss"] is None:
                continue
            win, loss = _clamped_pct(side["if_win"]), _clamped_pct(side["if_loss"])
            sides.append({"team": side["team"], "win": win, "loss": loss, "swing": abs(win - loss)})
        sides.sort(key=lambda x: (-x["swing"], x["team"]))
        if not sides or sides[0]["swing"] == 0:
            continue
        shown = [sides[0]] + [x for x in sides[1:] if x["swing"] >= LEVERAGE_SECOND_SIDE_PTS]
        out.append({"id": lv["id"], "home": lv["home"], "away": lv["away"], "sides": shown})
    return out[:limit]


def _team_stakes(proj: PO.Projection, team: str) -> dict | None:
    """Display-only playoff contention context for one team from the current-cutoff projection."""
    if proj.cutoff_week is None:
        return None
    row = proj.teams.get(team)
    if not row or row.get("make_playoffs_prob") is None:
        return None
    p = float(row["make_playoffs_prob"])
    if p <= 0.05:
        bucket = "low"
    elif p >= 0.95:
        bucket = "high"
    else:
        bucket = "race"
    return {
        "team": team,
        "bucket": bucket,
        "prob": p,
        "division": row.get("win_division_prob"),
        "seed1": row.get("first_seed_prob"),
    }


def _projection_view(proj: PO.Projection, L: Lang) -> list[dict]:
    conferences = []
    for conf in ("AFC", "NFC"):
        rows = []
        for r in proj.conference(conf):
            _, div, _ = PO.DIVISIONS[r["division"]]
            rows.append(
                {
                    **r,
                    "name": full(r["team"]),
                    "division_label": f"{conf} {L.text('po.div_' + div)}",
                }
            )
        conferences.append({"code": conf, "rows": rows})
    return conferences


DISC_KEYS = frozenset({"method.market_4", "game.flag_text", "game.gap_body", "week.gap_warn"})


def disc_fields(L: Lang) -> dict[str, str]:
    """Display strings for the >= 10 point history, formatted only from ``DISCREPANCY_10PP_HISTORY``."""
    d = DISC
    count = (lambda v: f"{v:,}") if L.code == "en" else str
    lo = lambda ci: L.pct_int(ci[0] * 100, 1)  # noqa: E731
    hi = lambda ci: L.pct_int(ci[1] * 100, 1)  # noqa: E731
    return {
        "n": str(d["threshold_pp"]),
        "n_games": count(d["n_games"]),
        "n_total": count(d["n_total"]),
        "share": L.pct_int(d["share_pct"], 1),
        "model_acc": L.pct_int(d["model_only_acc"] * 100, 1),
        "model_lo": lo(d["model_only_acc_ci95"]),
        "model_hi": hi(d["model_only_acc_ci95"]),
        "market_acc": L.pct_int(d["market_acc"] * 100, 1),
        "market_lo": lo(d["market_acc_ci95"]),
        "market_hi": hi(d["market_acc_ci95"]),
        "model_ll": L.n(d["model_only_ll"], 3),
        "market_ll": L.n(d["market_ll"], 3),
        "gap": L.n(d["acc_diff_pp"], 1),
        "gap_lo": L.n(d["acc_diff_ci95_pp"][0], 1),
        "gap_hi": L.n(d["acc_diff_ci95_pp"][1], 1),
    }


def gap_pts(a: float | None, b: float | None) -> int | None:
    """Difference in whole points computed from the two numbers the reader sees.

    66 % and 67 % give +1, never a rounded raw difference that could disagree with them.
    """
    return None if a is None or b is None else shown_pct(a) - shown_pct(b)


# ---------------------------------------------------------------- data
def _read(path: Path) -> dict | list | None:
    return json.loads(path.read_text()) if path.exists() else None


def load_inputs(root: Path) -> dict:
    preds = {}
    pred_meta = {}
    for art in L.iter_latest(root):
        loaded = contract_io.load_week(art.path)
        key = (loaded.doc["season"], loaded.doc["week"])
        doc = dict(loaded.doc)
        doc["generated_at"] = doc["generated_at_utc"]  # alias for existing templates
        preds[key] = doc
        pred_meta[key] = {
            "headline_kind": loaded.headline_kind,
            "headline_kinds": loaded.headline_kinds,
            "version": loaded.version,
            "path": art.rel,
            "sha256": loaded.sha256,
        }
    odds = {}
    for p in sorted((root / "reports" / "odds").glob("*_week*.json")):
        d = json.loads(p.read_text())
        odds[(d["season"], d["week"])] = d
    graded = []
    for p in sorted((root / "results").glob("*/week*.json")):
        graded += json.loads(p.read_text())
    freeze_rows, week_rows = _publication_rows(root)
    week_freeze = {}
    for key, rows in week_rows.items():
        stamp = week_first_freeze(rows)
        if stamp:
            week_freeze[key] = stamp
    return {
        "preds": preds,
        "pred_meta": pred_meta,
        "odds": odds,
        "graded": graded,
        "backtest": _read(root / "reports" / "backtest.json"),
        "baseline": _read(root / "reports" / "baseline_2018_2025.json"),
        "manifest": _read(root / "predictions" / "MANIFEST.json"),
        "freeze": {
            "games": {
                gid: earliest_published_before_kickoff(rows) for gid, rows in freeze_rows.items()
            },
            "weeks": week_freeze,
        },
        "grading": _grading_index(root),
        "pit": PIT.load_index(root),
    }


def _why(g: dict, home: str, away: str, pick_home: bool, margin: float) -> dict:
    """The single biggest reason for the pick, chosen by rule from the game's inputs.

    This is a description of the inputs, not a decomposition of the model: the order is a
    quarterback change, a clear rest edge for the favourite, a long trip against a home favourite,
    wind, then home field for close games and team strength for the rest.
    """
    c = g["context"]
    fav, dog = (home, away) if pick_home else (away, home)
    changed = [t for t, k in ((home, "home_qb_change"), (away, "away_qb_change")) if c[k]]
    if changed:
        return {"key": "why_qb", "team": changed[0], "other": dog if changed[0] == fav else fav}
    fr, dr = (
        (c["home_rest_days"], c["away_rest_days"])
        if pick_home
        else (c["away_rest_days"], c["home_rest_days"])
    )
    if fr - dr >= 3:
        return {"key": "why_rest", "team": fav, "n": fr, "m": dr}
    km = haversine_km(*HOME_STADIUMS[away], *HOME_STADIUMS[home])
    if pick_home and km >= 3000:
        return {"key": "why_trip", "team": dog, "km": km, "home": home}
    wind = c.get("wind_mph", c.get("wind"))
    if not c["dome"] and c.get("weather_known") and (wind or 0) * 1.609 >= 30:
        return {"key": "why_wind", "wind": wind}
    if pick_home and margin <= 2 * HFA:
        return {"key": "why_home", "team": home}
    if not pick_home and margin < 3:
        return {"key": "why_away_close", "team": away}
    return {"key": "why_form", "team": fav, "other": dog}


def _facts(g: dict) -> list[dict]:
    """Structured context lines for the game page: rest, travel, quarterback, venue."""
    c = g["context"]
    home, away = g["home_team"], g["away_team"]
    km = haversine_km(*HOME_STADIUMS[away], *HOME_STADIUMS[home])
    chg = [t for t, k in ((home, "home_qb_change"), (away, "away_qb_change")) if c[k]]
    if c["dome"]:
        venue = {"v": "dome"}
    elif c.get("weather_known"):
        venue = {
            "v": "open",
            "temp": c.get("temp_f", c.get("temp")),
            "wind": c.get("wind_mph", c.get("wind")),
        }
    else:
        venue = {"v": "open_nowx"}
    return [
        {
            "k": "rest",
            "home": home,
            "away": away,
            "h": c.get("home_rest_days", c.get("home_rest")),
            "a": c.get("away_rest_days", c.get("away_rest")),
        },
        {"k": "trip", "away": away, "km": km},
        {"k": "qb", "teams": chg},
        {"k": "venue", **venue},
    ]


def _game(
    g: dict,
    odds_game: dict | None,
    result: dict | None,
    news_items: list[dict] | None = None,
    headline_kind: str = "model_only",
    odds_fetched_at: str | None = None,
) -> dict:
    """Language independent view of one game; the headline is the published number."""
    home, away = g["home_team"], g["away_team"]
    h = g["headline"]
    legacy = headline_kind == "ensemble"
    ph, hp, ap = h["home_win_prob"], h["home_points"], h["away_points"]
    hp, ap = round(hp, 1), round(ap, 1)
    margin_d, total_d = round(hp - ap, 1), round(hp + ap, 1)
    pick_home = ph >= 0.5
    fav = home if pick_home else away
    p_win = ph if pick_home else 1 - ph
    agree = (margin_d > 0) == pick_home and abs(margin_d) >= 0.05
    nfl = contract_io.market_quote(g, "nflverse_line") or {}
    cons = contract_io.market_quote(g, "odds_api_consensus")
    if odds_game:
        mkt_home = odds_game["consensus_home_prob_shin"]
        mkt_n = odds_game["n_books"]
        mkt_source = "odds_api_consensus"
        mkt_is_closing = False
        mkt_time = odds_fetched_at
        mkt_time_kind = "fetched" if odds_fetched_at else None
    elif cons and cons.get("home_win_prob") is not None:
        mkt_home = cons["home_win_prob"]
        mkt_n = cons.get("n_books") or 0
        mkt_source = "odds_api_consensus"
        mkt_is_closing = bool(cons.get("is_closing", False))
        mkt_time = cons.get("captured_at_utc")
        mkt_time_kind = "captured" if mkt_time else None
    elif nfl.get("home_win_prob") is not None:
        mkt_home = nfl.get("home_win_prob")
        mkt_n = 0
        mkt_source = "nflverse_line"
        mkt_is_closing = bool(nfl.get("is_closing", False))
        mkt_time = nfl.get("captured_at_utc")
        mkt_time_kind = "read" if mkt_time else None
    else:
        mkt_home, mkt_n = None, 0
        mkt_source, mkt_is_closing, mkt_time, mkt_time_kind = None, False, None, None
    mkt_win = None if mkt_home is None else (mkt_home if pick_home else 1 - mkt_home)
    diff = gap_pts(p_win, mkt_win)
    ens_p = g["ensemble"]["home_win_prob"]
    ens = ens_p if pick_home else 1 - ens_p
    dist = h.get("distribution") or {}
    rng = None
    # Legacy (pre-web-v2) picks never showed a range: they had no model_only.sim.
    if (not legacy) and dist.get("margin_home") and dist["margin_home"][0] is not None:
        rng = {
            "home": (dist["home_points"][0], dist["home_points"][1]),
            "away": (dist["away_points"][0], dist["away_points"][1]),
            "margin": (dist["margin_home"][0], dist["margin_home"][1]),
            "total": (dist["total"][0], dist["total"][1]),
        }
    final = None
    if result:
        tot, mar = result["total"], result["result"]
        final = {
            "home": int(round((tot + mar) / 2)),
            "away": int(round((tot - mar) / 2)),
            "ok": bool(result.get("headline_correct", result.get("ensemble_correct"))),
            "margin": int(round(mar)),
        }
    # Per docs/CONTRACT.md §3, market is not a model component and is shown once in its own block.
    comps = {k: g["components"].get(k) for k in ("elo", "kf", "lgbm", "lgbm_mkt")}
    comps["ensemble_model_only"] = h["home_win_prob"]
    comps["ensemble"] = ens_p

    def side(p: float | None) -> float | None:
        return None if p is None else (p if pick_home else 1 - p)

    expl = g.get("explanation")
    inj_ctx = (
        expl["injury_context"] if isinstance(expl, dict) and expl.get("injury_context") else None
    )
    ab = inj_ctx if inj_ctx is not None else (g.get("absences") or {"home": [], "away": []})
    market_view = {
        "spread_line": nfl.get("margin_home"),
        "total_line": nfl.get("total_line"),
        "home_moneyline": nfl.get("home_moneyline"),
        "away_moneyline": nfl.get("away_moneyline"),
        "captured_at_utc": nfl.get("captured_at_utc"),
        "is_closing": bool(nfl.get("is_closing", False)),
    }
    return {
        "id": g["game_id"],
        "home": home,
        "away": away,
        "home_name": full(home),
        "away_name": full(away),
        "kick_utc": g["kickoff_utc"],
        "legacy": legacy,
        "fav": fav,
        "pick_home": pick_home,
        "p_home": ph,
        "p_win": p_win,
        "pts_home": hp,
        "pts_away": ap,
        "margin": margin_d,
        "margin_ok": agree,
        "total": total_d,
        "range": rng,
        "mkt_home": mkt_home,
        "mkt_win": mkt_win,
        "mkt_n": mkt_n,
        "mkt_source": mkt_source,
        "mkt_is_closing": mkt_is_closing,
        "mkt_time": mkt_time,
        "mkt_time_kind": mkt_time_kind,
        "diff": diff,
        "flag": diff is not None and abs(diff) >= FLAG_PP,
        "ens_win": ens,
        "ens_margin": g["ensemble"].get("margin_home"),
        "comps": {k: side(v) for k, v in comps.items()},
        "market": market_view,
        "why": _why(g, home, away, pick_home, abs(margin_d)),
        "explanation": expl,
        "news_adjustment": g.get("news_adjustment"),
        "injury_cutoff_utc": inj_ctx["cutoff_utc"] if inj_ctx is not None else None,
        "facts": _facts(g),
        "absences": [
            {**a, "team": team}
            for team, key in ((home, "home"), (away, "away"))
            for a in ab.get(key, [])
        ],
        "example": h["example_score"],
        "final": final,
        "bands": _bands_view(g.get("outcome_bands"), home, away, final),
        "news": [x for x in (news_items or []) if x["team"] in (home, away)],
        "histogram": (dist.get("histogram") if dist else None),
    }


def _bands_view(outcome: dict | None, home: str, away: str, final: dict | None) -> dict | None:
    """Top 3 bands for the card. ``hit`` is set once the game has a final margin."""
    if not outcome or not outcome.get("top3"):
        return None
    stored = outcome.get("bands") or []
    by_id = {b["id"]: b["prob"] for b in stored}
    ids = list(by_id)
    actual = None
    if final is not None and OB.spec_for_ids(ids) is not None:
        actual = OB.band_for_margin(int(final["margin"]), ids)
    rows = []
    for rank, bid in enumerate(outcome["top3"], start=1):
        if bid not in by_id:
            return None
        team = away if bid.startswith("away") else home
        rows.append(
            {
                "rank": rank,
                "id": bid,
                "team": team,
                "prob": by_id[bid],
                "hit": actual == bid,
            }
        )
    return {"rows": rows, "outside": actual is not None and actual not in outcome["top3"]}


def game_charts(g: dict, L: Lang) -> dict[str, str]:
    """Margin and total distributions from the stored histogram. Never re-simulates."""
    hist = g.get("histogram")
    if not hist:
        return {"margin": "", "total": ""}
    side = "home" if g["pick_home"] else "away"
    spread, tl = g["market"]["spread_line"], g["market"]["total_line"]
    m_chart = charts.histogram_from_counts(
        hist["margin_home"],
        side,
        spread,
        L.text("chart.line", v=L.spread_line(g["home"], g["away"], spread))
        if spread is not None
        else "",
        L.text("chart.wins", team=g["away"]),
        L.text("chart.wins", team=g["home"]),
        L.text("chart.margin_aria"),
    )
    t_chart = charts.histogram_from_counts(
        hist["total"],
        None,
        tl,
        L.text("chart.line", v=L.n(tl)) if tl is not None else "",
        "",
        L.text("chart.points"),
        L.text("chart.total_aria"),
        split=None,
    )
    return {"margin": m_chart, "total": t_chart}


# ---------------------------------------------------------------- history
SOURCE_COMPONENT = {
    "model_only": "ensemble_model_only",
    "market": "market",
    "ensemble": "ensemble",
}
HEADLINE_LOGLOSS = {"model_only": "ensemble_model_only_logloss", "ensemble": "ensemble_logloss"}
CALIB_EDGES = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001)
CALIB_MIN_BIN = 10  # a bin with fewer graded games than this carries the small-sample caveat


def _band_rank(raw: object) -> int | str | None:
    """Rank the grader stored for the final-margin band: 1 to 3, ``"out"``, or ``None`` pre-bands."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return int(raw)
    text = str(raw)
    if text.isdigit():
        return int(text)
    return "out" if text == OB.OUTSIDE else None


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _ll_gap(model: float | None, market: float | None) -> float | None:
    """Model minus market log loss from the two values the page prints (3 decimals)."""
    return None if model is None or market is None else round(round(model, 3) - round(market, 3), 3)


def _ll_summary(rows: list[dict]) -> dict:
    """Log loss of the headline and of the market over the games that have both numbers."""
    both = [r for r in rows if r["ll"] is not None and r["mkt_ll"] is not None]
    model = _mean([r["ll"] for r in both])
    market = _mean([r["mkt_ll"] for r in both])
    return {"n": len(both), "model": model, "market": market, "gap": _ll_gap(model, market)}


def _calibration(rows: list[dict]) -> list[dict]:
    """Reliability bins of the headline pick probability against how often that pick won.

    Every graded game falls in exactly one bin, so the bin counts add up to the graded total.
    """
    bins = []
    for lo, hi in zip(CALIB_EDGES, CALIB_EDGES[1:], strict=False):
        sel = [r for r in rows if lo <= r["p"] < hi]
        bins.append(
            {
                "lo": int(round(lo * 100)),
                "hi": min(int(round(hi * 100)) - 1, 100) if hi <= 1 else 100,
                "n": len(sel),
                "ok": sum(int(r["ok"]) for r in sel),
                "pred": _mean([r["p"] for r in sel]),
                "obs": (sum(int(r["ok"]) for r in sel) / len(sel)) if sel else None,
                "small": 0 < len(sel) < CALIB_MIN_BIN,
            }
        )
    if bins and bins[0]["n"] == 0:
        bins = bins[1:]
    return bins


def _is_official_season(value: object) -> bool:
    """True when ``value`` is the official live season (2026)."""
    try:
        return int(value) == OFFICIAL_RECORD_SEASON
    except (TypeError, ValueError):
        return False


def _official_preds(inputs: dict) -> dict:
    """Prediction weeks whose document (or key) season is the official live season."""
    out = {}
    for key, doc in inputs["preds"].items():
        season = doc.get("season", key[0] if isinstance(key, tuple) else None)
        if _is_official_season(season):
            out[key] = doc
    return out


def earliest_published_before_kickoff(rows: list[tuple[str, str, str]]) -> str | None:
    """Earliest publication strictly before kickoff.

    Each row is ``(published_utc, generated_utc, kickoff_utc)``. ``generated_utc`` is
    ignored: a run time before kickoff does not admit a snapshot published at or after
    kickoff, and a run time after kickoff does not reject one published before it.
    """
    chosen = [pub for pub, _generated, kick in rows if L.parse_utc(pub) < L.parse_utc(kick)]
    return min(chosen, key=L.parse_utc) if chosen else None


def week_first_freeze(rows: list[tuple[str, str, str]]) -> str | None:
    """Earliest publication of a week that is strictly before its first kickoff."""
    kicks = [kick for _pub, _generated, kick in rows if kick]
    if not kicks:
        return None
    first = min(kicks, key=L.parse_utc)
    return earliest_published_before_kickoff([(pub, gen, first) for pub, gen, _kick in rows])


def _publication_rows(
    root: Path,
) -> tuple[dict[str, list[tuple[str, str, str]]], dict[tuple, list[tuple[str, str, str]]]]:
    """Candidate snapshots keyed by game and by week.

    The publication time is ``ledger.publication_time_utc`` for that artifact. The
    generated timestamp is left blank on purpose so it cannot decide inclusion.
    """
    by_game: dict[str, list[tuple[str, str, str]]] = {}
    by_week: dict[tuple, list[tuple[str, str, str]]] = {}
    for art in L.iter_artifacts(root):
        published = L.publication_time_utc(art, root)
        if not published:
            continue
        loaded = contract_io.load_week(art.path)
        key = (art.season, art.week)
        for g in loaded.doc["games"]:
            kick = g.get("kickoff_utc")
            if not kick:
                continue
            row = (published, "", kick)
            by_game.setdefault(g["game_id"], []).append(row)
            by_week.setdefault(key, []).append(row)
    return by_game, by_week


def grading_provenance(row: dict, file_published: str | None) -> str | None:
    """When the graded row was written, from the row or from the results file.

    This is not a pick timestamp. A prediction ``generated_at`` is never read.
    """
    stamp = row.get("graded_at_utc")
    if isinstance(stamp, str) and stamp:
        return stamp
    return file_published


def _grading_index(root: Path) -> dict:
    """Per game and per week, the grading time stored with ``results/``."""
    games: dict[str, str] = {}
    weeks: dict[tuple, str] = {}
    results = root / "results"
    if not results.exists():
        return {"games": games, "weeks": weeks}
    for path in sorted(results.glob("*/week*.json")):
        file_published = L.first_publication_utc(path=path, root=root)
        rows = json.loads(path.read_text())
        stamps: list[str] = []
        season = week = None
        for row in rows:
            gid = row.get("game_id")
            stamp = grading_provenance(row, file_published)
            if gid and stamp:
                games[gid] = stamp
                stamps.append(stamp)
            if row.get("season") is not None and row.get("week") is not None:
                season, week = int(row["season"]), int(row["week"])
        if stamps and season is not None and week is not None:
            weeks[(season, week)] = max(stamps, key=L.parse_utc)
    return {"games": games, "weeks": weeks}


def result_coverage(cutoff_week: int | None, games: list[dict]) -> dict:
    """Locked-result coverage for the playoff page.

    ``cutoff_week`` is ``Projection.cutoff_week`` from the playoff engine (``None`` when
    every regular-season game already has a score). Played counts come from those same
    games. This does not recompute the cutoff.
    """
    by_week: dict[int, int] = {}
    for g in games:
        if g.get("home_score") is None or g.get("away_score") is None:
            continue
        week = int(g["week"])
        by_week[week] = by_week.get(week, 0) + 1
    played_n = sum(by_week.values())
    if cutoff_week is None:
        return {
            "kind": "complete",
            "played_n": played_n,
            "through": None,
            "partial_week": None,
            "partial_n": 0,
        }
    partial_n = by_week.get(int(cutoff_week), 0)
    through = int(cutoff_week) - 1
    return {
        "kind": "partial" if partial_n else "through",
        "played_n": played_n,
        "through": through if through > 0 else None,
        "partial_week": int(cutoff_week) if partial_n else None,
        "partial_n": partial_n,
    }


def _history(inputs: dict) -> dict:
    """Official frozen record: graded 2026 picks, each against the number saved before kickoff.

    Only games with a frozen prediction and a graded result enter. Each source keeps its own
    denominator (``coverage``): a source that did not cover every pick is divided by the picks it
    covered, never by the number of official picks. Predictions and results are both filtered
    to ``season == 2026`` so a historical snapshot in ``predictions/`` cannot enter the record.
    """
    official = _official_preds(inputs)
    by_id = {g["game_id"]: g for d in official.values() for g in d["games"]}
    rows = sorted(
        (
            r
            for r in inputs["graded"]
            if r["game_id"] in by_id and r["result"] != 0 and _is_official_season(r.get("season"))
        ),
        key=lambda r: by_id[r["game_id"]]["kickoff_utc"],
    )
    out = []
    keys = ("official", "market", "model_only", "ensemble")
    series: dict[str, list[float | None]] = {k: [] for k in keys}
    sources = {k: [0, 0] for k in keys}
    kinds = {}
    for meta in inputs.get("pred_meta", {}).values():
        kinds.update(meta.get("headline_kinds") or {})
    for r in rows:
        p = by_id[r["game_id"]]
        headline = r.get("headline")
        if not headline or isinstance(headline, dict):
            headline = kinds.get(p["game_id"]) or "ensemble"
        ok = r.get("headline_correct", r.get("ensemble_correct"))
        if ok is None:
            continue
        if isinstance(p.get("headline"), dict):
            ph = (
                p["headline"]["home_win_prob"]
                if headline == "model_only"
                else p["ensemble"]["home_win_prob"]
            )
        else:
            mo = p.get("model_only")
            ph = (
                mo["home_win_prob"]
                if (headline == "model_only" and mo)
                else p["home_win_prob"]["ensemble"]
            )
        pick_home = r["pick"] == r["home_team"]
        mkt_home = (contract_io.market_quote(p, "nflverse_line") or {}).get("home_win_prob")
        mkt_covered = r.get("market_correct") is not None
        out.append(
            {
                **r,
                "headline": headline,
                "p": ph if pick_home else 1 - ph,
                "mkt_p": (
                    None
                    if mkt_home is None or not mkt_covered
                    else (mkt_home if pick_home else 1 - mkt_home)
                ),
                "ll": r.get(HEADLINE_LOGLOSS.get(headline, "")),
                "mkt_ll": r.get("market_logloss") if mkt_covered else None,
                "ok": bool(ok),
                "kick_utc": p["kickoff_utc"],
                "home_pts": int(round((r["total"] + r["result"]) / 2)),
                "away_pts": int(round((r["total"] - r["result"]) / 2)),
                "band_rank": _band_rank(r.get("outcome_band_rank")),
            }
        )
        sources["official"][0] += int(ok)
        sources["official"][1] += 1
        for key, comp in SOURCE_COMPONENT.items():
            v = r.get(f"{comp}_correct")
            if v is not None:
                sources[key][0] += int(v)
                sources[key][1] += 1
        for k in keys:
            ok_k, n_k = sources[k]
            series[k].append(ok_k / n_k if n_k else None)
    game_freeze = (inputs.get("freeze") or {}).get("games") or {}
    game_graded = (inputs.get("grading") or {}).get("games") or {}
    for row in out:
        row["saved_at"] = game_freeze.get(row["game_id"])
        row["graded_at"] = game_graded.get(row["game_id"])
    weeks: dict[tuple, dict] = {}
    by_week: dict[tuple, list[dict]] = {}
    for r in out:
        wk = (r["season"], r["week"])
        by_week.setdefault(wk, []).append(r)
        w = weeks.setdefault(wk, {"season": r["season"], "week": r["week"], "n": 0, "ok": 0})
        w["n"] += 1
        w["ok"] += int(r["ok"])
    for wk, w in weeks.items():
        wr = by_week[wk]
        ll = _ll_summary(wr)
        banded = [r for r in wr if r["band_rank"] is not None]
        w.update(
            {
                "mkt_n": sum(1 for r in wr if r["mkt_ll"] is not None),
                "ll": ll,
                "band_n": len(banded),
                "band_top3": sum(1 for r in banded if r["band_rank"] != "out"),
            }
        )
    banded_all = [r for r in out if r["band_rank"] is not None]
    week_freeze = (inputs.get("freeze") or {}).get("weeks") or {}
    week_graded = (inputs.get("grading") or {}).get("weeks") or {}
    saved = [
        {
            "season": k[0],
            "week": k[1],
            "saved_at": week_freeze.get(k),
            "graded_at": week_graded.get(k),
            "n": len(d["games"]),
            "first_kick": min(g["kickoff_utc"] for g in d["games"]),
            "headline": inputs["pred_meta"].get(k, {}).get("headline_kind")
            or (
                "model_only"
                if isinstance((d["games"] or [{}])[0].get("headline"), dict)
                else (d["games"] or [{}])[0].get("headline") or "ensemble"
            ),
        }
        for k, d in sorted(official.items(), reverse=True)
    ]
    return {
        "rows": out,
        "sources": {k: {"ok": v[0], "n": v[1]} for k, v in sources.items()},
        "coverage": {k: v[1] for k, v in sources.items()},
        "series": series,
        "weeks": list(weeks.values()),
        "ll": _ll_summary(out),
        "band_n": len(banded_all),
        "band_top3": sum(1 for r in banded_all if r["band_rank"] != "out"),
        "calibration": _calibration(out),
        "saved": saved,
    }


def _proof(inputs: dict, hist: dict) -> dict | None:
    """Homepage proof strip: official 2026 record and the latest snapshot, from ``hist`` only."""
    official = _official_preds(inputs)
    if not hist["rows"] or not official:
        return None
    latest_key = max(
        official,
        key=lambda k: official[k].get("generated_at_utc") or "",
    )
    doc = inputs["preds"][latest_key]
    meta = inputs["pred_meta"].get(latest_key, {})
    manifest = inputs.get("manifest")
    artifacts = manifest.get("artifacts") if isinstance(manifest, dict) else None
    path = meta.get("path")
    sha = artifacts.get(path) if isinstance(artifacts, dict) and path else None
    return {
        "ok": hist["sources"]["official"]["ok"],
        "n": hist["sources"]["official"]["n"],
        "market": hist["sources"]["market"],
        "ll": hist["ll"],
        "snapshot": {
            "week": latest_key[1],
            "season": latest_key[0],
            "utc": doc.get("generated_at_utc"),
            "sha256": sha,
            "n_games": len(doc["games"]),
        },
    }


def _history_chart(hist: dict, L: Lang) -> str:
    """Running accuracy lines. Rows before every plotted source has a pick are left out."""
    plotted = {
        L.text("hist.series_official"): hist["series"]["official"],
        L.text("hist.series_market"): hist["series"]["market"],
    }
    first = max(
        (
            next((i for i, v in enumerate(vals) if v is not None), len(vals))
            for vals in plotted.values()
        ),
        default=0,
    )
    trimmed = {name: vals[first:] for name, vals in plotted.items()}
    if min(len(v) for v in trimmed.values()) < 2:
        return ""
    return charts.running_lines(trimmed, L.text("hist.chart_aria"))


def utc_stamp(s: str | None) -> str:
    """Exact UTC instant as stored, the same in both languages: ``2026-12-02 03:43:49 UTC``."""
    return "" if not s else s.replace("T", " ").removesuffix("Z") + " UTC"


# ---------------------------------------------------------------- SEO & analytics helpers
def resolve_base_url(base_url: str | None = None) -> str:
    """Resolve and validate the public site base URL (no trailing slash)."""
    raw = os.environ.get("SITE_BASE_URL", "") if base_url is None else base_url
    cleaned = raw.strip().rstrip("/") or DEFAULT_BASE_URL
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"invalid SITE_BASE_URL: {raw!r} (expected http:// or https:// URL)")
    return cleaned


def resolve_goatcounter_code(code: str | None = None) -> str | None:
    """Resolve optional GoatCounter site code; returns None when disabled, raises if invalid."""
    raw = os.environ.get("ENSEMBLITZ_GOATCOUNTER_CODE", "") if code is None else code
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not GOATCOUNTER_CODE_RE.fullmatch(cleaned):
        raise ValueError(f"invalid ENSEMBLITZ_GOATCOUNTER_CODE: {raw!r} (must match ^[a-z0-9-]+$)")
    return cleaned


def build_csp(goatcounter_code: str | None) -> Markup:
    """Build the Content-Security-Policy header; zero external domains unless analytics is set."""
    script_src = "'self'"
    connect_src = "'none'"
    if goatcounter_code:
        if not GOATCOUNTER_CODE_RE.fullmatch(goatcounter_code):
            raise ValueError(
                f"invalid ENSEMBLITZ_GOATCOUNTER_CODE: {goatcounter_code!r} "
                "(must match ^[a-z0-9-]+$)"
            )
        script_src = "'self' https://gc.zgo.at"
        connect_src = f"https://{goatcounter_code}.goatcounter.com"
    return Markup(
        f"default-src 'none'; script-src {script_src}; style-src 'self' 'unsafe-inline'; "
        f"font-src 'self'; img-src 'self' data:; connect-src {connect_src}; "
        "object-src 'none'; base-uri 'none'; form-action 'none'"
    )


def abs_url(base_url: str, dest: str) -> str:
    """Convert a built relative path to its canonical absolute URL."""
    clean = dest.lstrip("/")
    if clean == "index.html":
        return f"{base_url}/"
    if clean.endswith("/index.html"):
        return f"{base_url}/{clean[: -len('index.html')]}"
    return f"{base_url}/{clean}"


def _domain_label(base_url: str) -> str:
    """Short human-readable host/path label for OG card footers."""
    parsed = urlsplit(base_url)
    return (parsed.netloc + parsed.path).rstrip("/")


# ---------------------------------------------------------------- build
class Site:
    """One build: renders every page in every language."""

    def __init__(
        self,
        root: Path,
        out: Path,
        *,
        base_url: str | None = None,
        goatcounter_code: str | None = None,
    ) -> None:
        self.root, self.out = root, out
        self.base_url = resolve_base_url(base_url)
        self.goatcounter_code = resolve_goatcounter_code(goatcounter_code)
        self.csp = build_csp(self.goatcounter_code)
        self.rendered_pages: list[dict[str, object]] = []
        self.inputs = load_inputs(root)
        self.env = Environment(
            loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"])
        )
        self.now = datetime.now(UTC)
        saved_stamps = [
            d.get("generated_at_utc") or d.get("generated_at")
            for d in self.inputs["preds"].values()
            if d.get("generated_at_utc") or d.get("generated_at")
        ]
        cutoff_stamps = [
            d["data_cutoff_utc"] for d in self.inputs["preds"].values() if d.get("data_cutoff_utc")
        ]
        self.saved_stamp = max(saved_stamps) if saved_stamps else "1970-01-01T00:00:00Z"
        # v1 snapshots carry data_cutoff_utc; legacy v0 snapshots fall back to generated_at_utc.
        self.data_stamp = max(cutoff_stamps) if cutoff_stamps else self.saved_stamp

    def render(
        self,
        L: Lang,
        tpl: str,
        kind: str,
        key: object = None,
        *,
        og_title: str | None = None,
        og_description: str | None = None,
        og_image_rel: str | None = None,
        og_image_alt: str | None = None,
        **ctx: object,
    ) -> None:
        dest = ROUTES[L.code][kind].format(key)
        rel = "../" * dest.count("/")

        def u(k: str, kk: object = None) -> str:
            return rel + ROUTES[L.code][k].format(kk)

        alt = {
            c: rel + ROUTES[c][kind].format(key)
            for c in LANGS  # relative twin path for the interactive language switch
        }
        alt_abs = {
            c: abs_url(self.base_url, ROUTES[c][kind].format(key))
            for c in LANGS  # absolute twin URLs for canonical/hreflang/sitemap
        }
        canonical_url = abs_url(self.base_url, dest)
        from ensemblitz.feed import feed_self_url

        image_rel = og_image_rel or og.home_card_rel(L.code)
        disc = disc_fields(L)

        def t_disc(key: str, **kw: object) -> Markup:
            return L.t(key, **({**disc, **kw} if key in DISC_KEYS else kw))

        text = self.env.get_template(tpl).render(
            L=L,
            lang=L.code,
            disc=disc,
            t=t_disc,
            tx=L.text,
            n=L.n,
            signed=L.signed,
            pct=L.pct,
            pct_int=L.pct_int,
            rng=L.rng,
            fav_txt=L.fav,
            spread_txt=L.spread_line,
            margin_rng=L.margin_range,
            stamp=L.stamp,
            temp_c=L.temp_c,
            kmh=L.kmh,
            utc=utc_stamp,
            full=full,
            shown=shown_pct,
            why_text=lambda g: why_text(L, g),
            absence_list=lambda g: absence_list(L, g),
            news_status=lambda s: L.text(f"status_{s}"),
            u=u,
            rel=rel,
            alt=alt,
            alt_abs=alt_abs,
            canonical_url=canonical_url,
            feed_url=feed_self_url(self.base_url, L.code),
            feed_title=L.text("feed.title"),
            og_title=og_title or f"{L.text('site.title')} | ensemblitz",
            og_description=og_description or L.text("site.description"),
            og_image_url=abs_url(self.base_url, image_rel),
            og_image_alt=og_image_alt or L.text("og.alt_home"),
            csp=self.csp,
            goatcounter_code=self.goatcounter_code,
            other=next(c for c in LANGS if c != L.code),
            page_kind=kind,
            data_at=L.stamp(self.data_stamp),
            generated_at=L.stamp(self.saved_stamp),
            repo=REPO_URL,
            flag_pts=FLAG_PP,
            weeks=sorted(self.inputs["preds"]),
            **ctx,
        )
        path = self.out / dest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.rendered_pages.append({"dest": dest, "url": canonical_url, "alt_abs": alt_abs})

    def build(self) -> Path:
        out, inputs = self.out, self.inputs
        self.rendered_pages = []
        if out.exists():
            shutil.rmtree(out)
        (out / "assets").mkdir(parents=True)
        shutil.copytree(HERE / "static", out / "assets", dirs_exist_ok=True)
        news_by_week = {k: N.load_news(N.news_path(*k, root=self.root)) for k in inputs["preds"]}
        pit_index = inputs.get("pit") or {}
        self.matchup_v2_counts = MU2.load_counts()
        week_pages: dict[tuple, list[dict]] = {}
        for key, d in inputs["preds"].items():
            odds_doc = inputs["odds"].get(key) or {}
            odds_games = {x["game_id"]: x for x in odds_doc.get("games", [])}
            odds_fetched_at = odds_doc.get("odds_fetched_at")
            graded = {r["game_id"]: r for r in inputs["graded"]}
            kinds = inputs["pred_meta"].get(key, {}).get("headline_kinds") or {}
            default_kind = inputs["pred_meta"].get(key, {}).get("headline_kind", "model_only")
            built = []
            for g in d["games"]:
                view = _game(
                    g,
                    odds_games.get(g["game_id"]),
                    graded.get(g["game_id"]),
                    news_by_week[key],
                    kinds.get(g["game_id"], default_kind),
                    odds_fetched_at=odds_fetched_at,
                )
                view["pit"] = PIT.game_timeline(
                    pit_index, key[0], key[1], g["game_id"], g["home_team"], g["away_team"]
                )
                built.append(view)
            week_pages[key] = sorted(built, key=lambda x: x["kick_utc"])
        current = _current_week(week_pages, self.now)
        hist = _history(inputs)
        self.projection = PO.build_projection(self.root, inputs["preds"])
        self.schedule = PO.apply_results(PO.load_schedule(), self.root / "results")
        domain_label = _domain_label(self.base_url)
        for code in LANGS:
            L = Lang(code)
            og.generate_og_cards(
                out,
                L,
                week_pages,
                current,
                flag_pp=FLAG_PP,
                domain_label=domain_label,
            )
            self._pages(L, week_pages, news_by_week, current, hist)
        self._write_404()
        self._write_sitemap()
        self._write_robots()
        from ensemblitz.feed import write_feeds

        write_feeds(self.root, out, self.base_url)
        (out / ".nojekyll").write_text("", encoding="utf-8")
        return out

    def _write_404(self) -> None:
        """One root 404 for GitHub Pages. Not registered, so it stays out of the sitemap."""
        prefix = urlsplit(self.base_url).path.rstrip("/")
        text = self.env.get_template("404.html").render(
            es=STRINGS["es"],
            en=STRINGS["en"],
            css_href=f"{prefix}/assets/style.css",
        )
        (self.out / "404.html").write_text(text, encoding="utf-8")

    def _write_sitemap(self) -> None:
        """Write deterministic XML sitemap covering all ES and EN rendered HTML pages."""
        lastmod = self.saved_stamp[:10] if self.saved_stamp[:4] != "1970" else None
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
        ]
        for entry in sorted(self.rendered_pages, key=lambda item: str(item["url"])):
            url = xml_escape(str(entry["url"]))
            alt_abs = entry["alt_abs"]
            assert isinstance(alt_abs, dict)
            lines.append("  <url>")
            lines.append(f"    <loc>{url}</loc>")
            if lastmod:
                lines.append(f"    <lastmod>{xml_escape(lastmod)}</lastmod>")
            lines.append(
                f'    <xhtml:link rel="alternate" hreflang="es" href="{xml_escape(alt_abs["es"])}"/>'
            )
            lines.append(
                f'    <xhtml:link rel="alternate" hreflang="en" href="{xml_escape(alt_abs["en"])}"/>'
            )
            lines.append(
                f'    <xhtml:link rel="alternate" hreflang="x-default" '
                f'href="{xml_escape(alt_abs["es"])}"/>'
            )
            lines.append("  </url>")
        lines.append("</urlset>\n")
        (self.out / "sitemap.xml").write_text("\n".join(lines), encoding="utf-8")

    def _write_robots(self) -> None:
        """Write robots.txt pointing crawlers to the absolute sitemap.xml URL."""
        body = f"User-agent: *\nAllow: /\n\nSitemap: {self.base_url}/sitemap.xml\n"
        (self.out / "robots.txt").write_text(body, encoding="utf-8")

    def _pages(
        self, L: Lang, week_pages: dict, news_by_week: dict, current: tuple | None, hist: dict
    ) -> None:
        inputs = self.inputs
        proof = _proof(inputs, hist)
        proj = self.projection
        for key, games in week_pages.items():
            for g in games:
                g["kick"] = L.kick(g["kick_utc"])
            pred = inputs["preds"][key]
            flagged = [g for g in games if g["flag"]]
            is_cutoff = proj.cutoff_week is not None and key == (proj.season, proj.cutoff_week)
            stakes_by_game = {}
            if is_cutoff:
                for g in games:
                    away_s = _team_stakes(proj, g["away"])
                    home_s = _team_stakes(proj, g["home"])
                    if away_s and home_s:
                        stakes_by_game[g["id"]] = {"away": away_s, "home": home_s}
            ctx = {
                "season": key[0],
                "week": key[1],
                "games": games,
                "meta": pred,
                "has_market_books": any(g["mkt_n"] for g in games),
                "flagged": flagged,
                "days": _days(games, L),
                "strip": news_by_week[key],
                "nxt": _next_game(games, self.now),
                "graded": [g for g in games if g["final"]],
                "is_current": key == current,
                "legacy": any(g["legacy"] for g in games),
                "radar": charts.week_radar(games),
                "team_options": TEAM_OPTIONS,
                "proof": proof,
                "first_published": (inputs.get("freeze") or {}).get("weeks", {}).get(key),
                "leverage": _leverage_view(proj, games) if is_cutoff else [],
                "stakes_by_game": stakes_by_game,
                "stakes_week": proj.cutoff_week if is_cutoff else None,
                "prob": lambda p: prob_text(L, p),
            }
            week_img = og.week_card_rel(key[0], key[1], L.code)
            self.render(
                L,
                "week.html",
                "week",
                key[1],
                og_title=f"{L.text('week.title', week=key[1])} | ensemblitz",
                og_description=L.text("og.desc_week", week=key[1], season=key[0]),
                og_image_rel=week_img,
                og_image_alt=L.text("og.alt_week", week=key[1], season=key[0]),
                **ctx,
            )
            if key == current:
                self.render(
                    L,
                    "week.html",
                    "home",
                    None,
                    og_title=f"{L.text('week.title', week=key[1])} | ensemblitz",
                    og_description=L.text("site.description"),
                    og_image_rel=og.home_card_rel(L.code),
                    og_image_alt=L.text("og.alt_home"),
                    **ctx,
                )
            for g in games:
                self.render(
                    L,
                    "game.html",
                    "game",
                    g["id"],
                    og_title=f"{g['away']} {L.text('card.at')} {g['home']} | ensemblitz",
                    og_description=L.text(
                        "game.description",
                        away=g["away_name"],
                        home=g["home_name"],
                        fav=g["fav"],
                        p=L.pct(g["p_win"]),
                    ),
                    og_image_rel=week_img,
                    og_image_alt=L.text(
                        "og.alt_game",
                        away=g["away"],
                        home=g["home"],
                        week=key[1],
                        season=key[0],
                    ),
                    g=g,
                    charts=game_charts(g, L),
                    shap=charts.shap_waterfall(
                        (g.get("explanation") or {}).get("lgbm_shap")
                        if isinstance(g.get("explanation"), dict)
                        else None
                    ),
                    blend=charts.stack_blend(
                        (g.get("explanation") or {}).get("stack")
                        if isinstance(g.get("explanation"), dict)
                        else None,
                        g.get("margin"),
                    ),
                    card=build_card(
                        g["explanation"], g["home"], g["away"], key[0], key[1], self.schedule
                    ),
                    card_v2=MU2.build_card_v2(
                        g["home"], g["away"], key[0], key[1], self.matchup_v2_counts
                    ),
                    stakes=stakes_by_game.get(g["id"]),
                    stakes_week=proj.cutoff_week if is_cutoff else None,
                    prob=lambda p: prob_text(L, p),
                    season=key[0],
                    week=key[1],
                    facts=[fact_text(L, f) for f in g["facts"]],
                )
        if current is None:
            self.render(
                L,
                "empty.html",
                "home",
                og_title=f"{L.text('empty.title')} | ensemblitz",
                og_description=L.text("site.description"),
                og_image_rel=og.home_card_rel(L.code),
                og_image_alt=L.text("og.alt_home"),
            )
        has_season = any(k[0] == proj.season for k in inputs["preds"])
        count = (lambda v: f"{v:,}") if L.code == "en" else (lambda v: f"{v:,}".replace(",", "."))
        coverage = (
            result_coverage(
                proj.cutoff_week, PO.apply_results(PO.load_schedule(), self.root / "results")
            )
            if has_season
            else None
        )
        self.render(
            L,
            "playoffs.html",
            "playoffs",
            og_title=f"{L.text('po.title')} | ensemblitz",
            og_description=L.text("po.desc"),
            proj=proj if has_season else None,
            conferences=_projection_view(proj, L) if has_season else [],
            leverage=(
                _leverage_view(proj, week_pages.get((proj.season, proj.cutoff_week), []), limit=8)
                if has_season and proj.cutoff_week is not None
                else []
            ),
            cutoff_week=proj.cutoff_week if has_season else None,
            prob=lambda p: prob_text(L, p),
            sims=count(proj.n_sims),
            games_left=proj.remaining_games,
            coverage=coverage,
            frozen_at=(inputs.get("freeze") or {})
            .get("weeks", {})
            .get((proj.season, proj.cutoff_week)),
        )
        hist_ctx = {
            "hist": hist,
            "chart": _history_chart(hist, L),
            "calib_min": CALIB_MIN_BIN,
            "kick": lambda s: L.kick(s),
        }
        self.render(
            L,
            "history.html",
            "history",
            og_title=f"{L.text('hist.title')} | ensemblitz",
            og_description=L.text("og.desc_history"),
            og_image_rel=og.home_card_rel(L.code),
            og_image_alt=L.text("og.alt_history"),
            **hist_ctx,
        )
        bt, bl = inputs["backtest"], inputs["baseline"]
        calib_pts = None
        if bl and (bl.get("deciles") or {}).get("model_only"):
            calib_pts = bl["deciles"]["model_only"]
        elif bt and (bt.get("calibration") or {}).get("ens"):
            calib_pts = bt["calibration"]["ens"]
        pop = (bl or {}).get("population") or {}
        scored_n = pop.get("n_scored") or (bl or {}).get("n_games")
        if scored_n is None and bt:
            scored_n = bt["overall"]["market"]["n"]
        played_n = pop.get("n_played") or (bt or {}).get("n_games") or scored_n
        ties_n = pop.get("n_ties")
        if ties_n is None and played_n is not None and scored_n is not None:
            ties_n = played_n - scored_n
        self.render(
            L,
            "method.html",
            "method",
            og_title=f"{L.text('method.title')} | ensemblitz",
            og_description=L.text("og.desc_method"),
            og_image_rel=og.home_card_rel(L.code),
            og_image_alt=L.text("og.alt_method"),
            bt=bt,
            bl=bl,
            pop_scored=scored_n,
            pop_played=played_n,
            pop_ties=ties_n,
            model_labels={k: L.text(f"model_{k}") for k in MODEL_KEYS},
            calib=charts.calibration(
                calib_pts,
                L.text("calib.x"),
                L.text("calib.y"),
                L.text("calib.aria"),
            )
            if calib_pts
            else "",
        )
        manifest_raw = inputs.get("manifest") or {}
        artifacts_map = (
            manifest_raw.get("artifacts")
            if isinstance(manifest_raw, dict) and isinstance(manifest_raw.get("artifacts"), dict)
            else {}
        )
        manifest_entries = [
            {"path": p, "sha256": str(h), "url": f"{REPO_URL}/blob/main/{p}"}
            for p, h in sorted(artifacts_map.items())
        ]
        sample_snapshot = next(
            (
                e["path"]
                for e in reversed(manifest_entries)
                if e["path"].count("/") >= 3 and e["path"].endswith(".json")
            ),
            "predictions/2026/week12/20261124T182645Z.json",
        )
        manifest_json = json.dumps(artifacts_map, sort_keys=True).replace("</", "<\\/")
        self.render(
            L,
            "verify.html",
            "verify",
            manifest_entries=manifest_entries,
            manifest_json=manifest_json,
            sample_snapshot=sample_snapshot,
            repo_slug=REPO_URL.removeprefix("https://github.com/"),
        )


def build_site(
    root: Path | None = None,
    out: Path | None = None,
    *,
    base_url: str | None = None,
    goatcounter_code: str | None = None,
) -> Path:
    root = root or C.ROOT
    return Site(
        root,
        out or root / "site" / "_build",
        base_url=base_url,
        goatcounter_code=goatcounter_code,
    ).build()


def why_text(L: Lang, g: dict) -> Markup:
    """One plain sentence for the game summary, in the reader's language.

    For v1 snapshots with a pre-computed ``explanation`` block, formats the largest
    descriptive pre-game unit mismatch and the leading stack component (plus any QB
    change) without recomputing attributions in the site layer. Legacy v0 snapshots
    without ``explanation`` fall back to the earlier input rule.
    """
    expl = g.get("explanation")
    if isinstance(expl, dict) and expl.get("matchups") and expl.get("summary"):
        top = expl["matchups"][0]
        summ = expl["summary"]
        unit_label = L.text(f"unit_{top['unit']}")
        comp_label = L.text(f"comp_short_{summ['lead_component']}")
        qb_teams = summ.get("qb_change_teams") or []
        if qb_teams:
            return L.t(
                "why_v1_qb",
                qb_teams=" / ".join(qb_teams),
                unit=unit_label,
                off=top["off_team"],
                off_rank=top["off_rank"],
                dfn=top["def_team"],
                def_rank=top["def_rank"],
                comp=comp_label,
            )
        return L.t(
            "why_v1",
            unit=unit_label,
            off=top["off_team"],
            off_rank=top["off_rank"],
            dfn=top["def_team"],
            def_rank=top["def_rank"],
            comp=comp_label,
        )
    w = dict(g["why"])
    key = w.pop("key")
    if key == "why_trip":
        w["km"] = L.n(w["km"], 0)
    if key == "why_wind":
        w["wind"] = L.kmh(w["wind"])
    return L.t(key, **w)


def absence_list(L: Lang, g: dict) -> str:
    """'Danielle Hunter (HOU, out, 1.8 pts)' for each notable absence, as plain context."""
    return ", ".join(
        L.text(
            "card.absence_item",
            player=a["player"],
            team=a["team"],
            status=L.text(f"status_{a['status']}").lower(),
            pts=L.n(a["points"], 1),
        )
        for a in g["absences"]
    )


def fact_text(L: Lang, f: dict) -> tuple[str, str]:
    """(label, value) for one context line."""
    k = f["k"]
    if k == "rest":
        v = L.text("fact.rest_v", home=f["home"], h=f["h"], away=f["away"], a=f["a"])
        return L.text("fact.rest"), v
    if k == "trip":
        return L.text("fact.trip"), L.text("fact.trip_v", away=f["away"], km=L.n(f["km"], 0))
    if k == "qb":
        teams = " / ".join(f["teams"])
        v = L.text("fact.qb_change", teams=teams) if f["teams"] else L.text("fact.qb_same")
        return L.text("fact.qb"), v
    if f["v"] == "open":
        v = L.text("fact.venue_open", temp=L.temp_c(f["temp"]), wind=L.kmh(f["wind"]))
    else:
        v = L.text("fact.venue_" + f["v"])
    return L.text("fact.venue"), v


def _days(games: list[dict], L: Lang) -> list[dict]:
    """Group games by local calendar day (Madrid on /es/, US Eastern on /en/)."""
    days: dict[str, dict] = {}
    for g in games:
        d = days.setdefault(
            g["kick"]["date"],
            {"key": g["kick"]["date"], "label": g["kick"]["day_full"], "games": []},
        )
        d["games"].append(g)
    for d in days.values():
        n = len(d["games"])
        sub = L.text("day.games_one" if n == 1 else "day.games_n", n=n)
        night = d["games"][0]["kick"]["us_night"]
        if n == 1 and night:
            sub += ", " + L.text("day.night", night=night)
        d["sub"] = sub
        d["id"] = "d" + d["key"].replace("-", "")
    return list(days.values())


def _next_game(games: list[dict], now: datetime) -> dict | None:
    iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    up = [g for g in games if g["kick_utc"] > iso]
    return up[0] if up else None


def _current_week(week_pages: dict[tuple, list[dict]], now: datetime) -> tuple | None:
    if not week_pages:
        return None
    iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    upcoming = [k for k, gs in sorted(week_pages.items()) if any(g["kick_utc"] > iso for g in gs)]
    return upcoming[0] if upcoming else max(week_pages)
