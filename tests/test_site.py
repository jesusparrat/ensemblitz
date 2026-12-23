import json
import re
from pathlib import Path

import pytest

from ensemblitz.site.build import build_site
from ensemblitz.site.i18n import Lang
from ensemblitz.site.strings import STRINGS


def _model_only(home_prob: float = 0.64, margin: float = 6.0, total: float = 46.8) -> dict:
    hp, ap = (total + margin) / 2, (total - margin) / 2
    return {
        "home_win_prob": home_prob,
        "margin": margin,
        "total": total,
        "home_points": round(hp, 2),
        "away_points": round(ap, 2),
        "sim": {
            "p_home": home_prob,
            "home_q10": 17.0,
            "home_q90": 33.0,
            "away_q10": 13.0,
            "away_q90": 28.0,
            "margin_q10": -9.0,
            "margin_q90": 20.0,
            "total_q10": 32.0,
            "total_q90": 61.0,
        },
        "example_score": {"home": 27, "away": 21, "prob": 0.01},
    }


def _game(gid: str, home: str, away: str, kick: str, legacy: bool = False) -> dict:
    g = _game_base(gid, home, away, kick)
    if not legacy:
        g.update(
            {
                "headline": "model_only",
                "ensemble_pick": home,
                "model_only": _model_only(),
                "absences": {"home": [], "away": []},
            }
        )
    return g


def _game_base(gid: str, home: str, away: str, kick: str) -> dict:
    return {
        "game_id": gid,
        "season": 2026,
        "week": 11,
        "home_team": home,
        "away_team": away,
        "kickoff_utc": kick,
        "generated_at": "2026-11-17T20:00:00Z",
        "model_version": "0.1.0",
        "home_win_prob": {
            "market": 0.7,
            "elo": 0.65,
            "kf": 0.66,
            "lgbm": 0.68,
            "lgbm_mkt": 0.7,
            "ensemble": 0.7,
            "ensemble_model_only": 0.67,
        },
        "pick": home,
        "predicted_margin": 5.5,
        "predicted_total": 45.0,
        "model_only_margin": 4.0,
        "most_likely_score": {"home": 24, "away": 17, "prob": 0.01},
        "sim": {
            "p_home": 0.69,
            "margin_q10": -8,
            "margin_q90": 19,
            "total_q10": 30,
            "total_q90": 60,
        },
        "market": {
            "spread_line": 5.5,
            "total_line": 44.5,
            "home_moneyline": -230,
            "away_moneyline": 190,
        },
        "context": {
            "home_qb_change": 0,
            "away_qb_change": 1,
            "home_rest": 7,
            "away_rest": 7,
            "dome": 0,
            "temp": 50,
            "wind": 6,
            "weather_known": 1,
            "home_out_lag": 2,
            "away_out_lag": 3,
        },
    }


def _repo(tmp: Path, with_odds: bool, with_backtest: bool) -> Path:
    (tmp / "predictions" / "2026").mkdir(parents=True)
    games = [
        _game("2026_11_IND_HOU", "HOU", "IND", "2099-11-20T01:15:00Z"),
        _game("2026_11_ARI_KC", "KC", "ARI", "2099-11-22T18:00:00Z", legacy=True),
    ]
    (tmp / "predictions/2026/week11.json").write_text(
        json.dumps(
            {"season": 2026, "week": 11, "generated_at": "2026-11-17T20:00:00Z", "games": games}
        )
    )
    if with_odds:
        (tmp / "reports/odds").mkdir(parents=True)
        og = {
            "game_id": "2026_11_IND_HOU",
            "home": "HOU",
            "away": "IND",
            "our_home_prob": 0.7,
            "consensus_home_prob_shin": 0.62,
            "edge": 0.08,
            "n_books": 1,
            "best_home_price": {"book": "bk", "price": 1.6},
            "best_away_price": {"book": "bk", "price": 2.5},
            "ev_per_unit_best": {"home": 0.12, "away": -0.2},
            "best_side": "home",
            "flag_large_disagreement": True,
            "likely_reasons": ["cambio de QB"],
            "books": {
                "betfair_ex_eu": {
                    "p_home_shin": 0.6,
                    "p_home_mult": 0.6,
                    "home_price": 1.7,
                    "away_price": 2.3,
                    "edge_vs_ours": 0.1,
                },
                "matchbook": {
                    "p_home_shin": 0.6,
                    "p_home_mult": 0.6,
                    "home_price": 1.7,
                    "away_price": 2.3,
                    "edge_vs_ours": 0.1,
                },
                "bk": {
                    "p_home_shin": 0.62,
                    "p_home_mult": 0.61,
                    "home_price": 1.6,
                    "away_price": 2.5,
                    "edge_vs_ours": 0.08,
                },
            },
            "book_spread_home": -5.5,
            "book_total": 44.5,
        }
        (tmp / "reports/odds/2026_week11.json").write_text(
            json.dumps(
                {
                    "season": 2026,
                    "week": 11,
                    "odds_fetched_at": "2026-11-17T21:00:00Z",
                    "predictions_generated_at": "x",
                    "games": [og],
                }
            )
        )
    if with_backtest:
        (tmp / "reports").mkdir(exist_ok=True)
        src = Path(__file__).resolve().parents[1] / "reports" / "backtest.json"
        (tmp / "reports/backtest.json").write_text(src.read_text())
    return tmp


def _build(tmp_path, odds=True, backtest=True):
    root = _repo(tmp_path, odds, backtest)
    return root, build_site(root=root, out=root / "site" / "_build")


def _text(out, page):
    return (out / page).read_text()


def test_formatters():
    es, en = Lang("es"), Lang("en")
    assert es.n(-12.5) == "\u221212,5" and es.signed(3.0) == "+3,0"
    assert es.pct(0.853) == "85\u202f%" and en.pct(0.853) == "85%" and en.n(-12.5) == "\u221212.5"
    assert es.fav("HOU", "IND", 12.5) == "HOU +12,5" and en.fav("HOU", "IND", -3) == "IND +3.0"
    assert (
        es.spread_line("HOU", "IND", 12.5) == "HOU \u221212,5"
        and en.spread_line("HOU", "IND", -3) == "IND \u22123.0"
    )
    assert es.fav("HOU", "IND", 0.0) == "igualado" and en.fav("HOU", "IND", 0.0) == "even"
    # margin_range preserves away -> home histogram axis order in every sign regime
    assert es.margin_range("HOU", "IND", -10, 27) == "IND +10 a HOU +27"
    assert en.margin_range("HOU", "IND", -10, 27) == "IND +10 to HOU +27"
    assert es.margin_range("HOU", "IND", 2, 27) == "HOU +2 a HOU +27"
    assert es.margin_range("HOU", "IND", -27, -2) == "IND +27 a IND +2"
    assert en.margin_range("HOU", "IND", -27, -2) == "IND +27 to IND +2"
    assert es.margin_range("HOU", "IND", 0, 18) == "empate a HOU +18"
    assert en.margin_range("HOU", "IND", -14, 0) == "IND +14 to tie"


PAGES = {
    "es": [
        "index.html",
        "historial.html",
        "metodo.html",
        "verificar.html",
        "jornada/11.html",
        "partido/2026_11_IND_HOU.html",
    ],
    "en": [
        "en/index.html",
        "en/history.html",
        "en/method.html",
        "en/verify.html",
        "en/week/11.html",
        "en/game/2026_11_IND_HOU.html",
    ],
}


def test_site_builds_both_languages(tmp_path):
    _, out = _build(tmp_path)
    for lang, pages in PAGES.items():
        for page in [*pages, "assets/style.css"]:
            assert (out / page).exists(), page
        for page in pages:
            assert f'<html lang="{lang}">' in _text(out, page), page
    # every page links its twin for the switch and for search engines
    home = _text(out, "index.html")
    assert 'hreflang="en"' in home and 'class="lang"' in home and 'data-lang="en"' in home
    assert 'href="en/index.html"' in home
    game_en = _text(out, "en/game/2026_11_IND_HOU.html")
    assert 'href="../../partido/2026_11_IND_HOU.html"' in game_en
    assert (out / "assets/theme.js").exists()
    assert (out / "assets/app.js").exists()
    assert "IBM Plex Sans" in (out / "assets/style.css").read_text()
    assert "Paper Mono" in (out / "assets/style.css").read_text()


def test_headline_is_the_model_alone_not_the_ensemble(tmp_path):
    _, out = _build(tmp_path)
    es = _text(out, "index.html")
    # model-only 64 %; the blended ensemble in the fixture says 70 % and must not be the headline
    # first card is the model-only game; the second is a legacy pick that kept its old headline
    assert "Gana HOU" in es
    assert re.findall(r'class="board"[^>]*>(\d+)<', es) == ["64", "70"]
    assert "Mercado: 62" in es  # the market is a reference with our difference next to it
    game = _text(out, "partido/2026_11_IND_HOU.html")
    assert "Modelo mezclado con el mercado" in game  # kept for comparison, named plainly


def test_card_shows_points_with_one_decimal_range_margin_total(tmp_path):
    _, out = _build(tmp_path)
    es = _text(out, "index.html")
    assert "26,4" in es and "20,4" in es  # (46.8 + 6) / 2 and (46.8 - 6) / 2
    assert "(17\u201333)" in es and "(13\u201328)" in es
    assert "HOU +6,0" in es and "46,8" in es  # margin and total from the same shown points
    en = _text(out, "en/index.html")
    assert "26.4" in en and "HOU +6.0" in en


def test_margin_and_total_equal_the_shown_points(tmp_path):
    root = _repo(tmp_path, False, False)
    path = root / "predictions/2026/week11.json"
    d = json.loads(path.read_text())
    d["games"][0]["model_only"].update(
        {"margin": 5.84, "total": 47.33, "home_points": 26.59, "away_points": 20.75}
    )
    path.write_text(json.dumps(d))
    out = build_site(root=root, out=root / "site" / "_build")
    html = _text(out, "index.html")
    # 26,6 and 20,7 are shown: margin 5,9 and total 47,3 must follow from them
    assert "26,6" in html and "20,7" in html and "HOU +5,9" in html and "47,3" in html


def test_front_page_has_no_jargon_and_no_old_widgets(tmp_path):
    _, out = _build(tmp_path)
    banned = [
        "ensemble",
        "20.000",
        "sin comisión",
        "marcador típico",
        "Marcador típico",
        "cells",
        "ensamble",
    ]
    for page in ("index.html", "jornada/11.html"):
        html = _text(out, page)
        for word in banned:
            assert word not in html, (page, word)
        assert not re.search(r"\d+\s?pp\b", html), page
    banned_en = ["ensemble", "20,000", "typical score", "cells"]
    for page in ("en/index.html", "en/week/11.html"):
        html = _text(out, page)
        for word in banned_en:
            assert word not in html, (page, word)


def test_jargon_lives_on_the_method_page(tmp_path):
    _, out = _build(tmp_path)
    es, en = _text(out, "metodo.html"), _text(out, "en/method.html")
    assert "ensemble" in es.lower() and "20.000" in es and "Calibración" in es
    assert "ensemble" in en.lower() and "20,000" in en and "Calibration" in en
    assert "modelo solo" in es.lower() and "model on its own" in en


def test_exact_score_only_as_a_labelled_example_on_the_game_page(tmp_path):
    _, out = _build(tmp_path)
    assert "27" not in re.findall(r"class=\"board\"[^>]*>(\d+)<", _text(out, "index.html"))
    game = _text(out, "partido/2026_11_IND_HOU.html")
    assert "marcador de ejemplo: IND 21, HOU 27" in game
    assert "example score: IND 21, HOU 27" in _text(out, "en/game/2026_11_IND_HOU.html")
    home = _text(out, "index.html")
    assert "IND 21" not in home and "21\u201327" not in home


def test_filter_group_is_never_empty(tmp_path):
    _, out = _build(tmp_path)
    for page in ("index.html", "en/index.html", "jornada/11.html"):
        html = _text(out, page)
        for m in re.finditer(r'<div class="chips"[^>]*>(.*?)</div>', html, re.S):
            assert "<button" in m.group(1), page
    # with nothing to filter there is no filter group at all
    root = _repo(tmp_path / "x", False, False)
    p = root / "predictions/2026/week11.json"
    d = json.loads(p.read_text())
    for g in d["games"]:
        g["home_win_prob"]["market"] = 0.66
        if "model_only" in g:
            g["model_only"]["home_win_prob"] = 0.66
        g["home_win_prob"]["ensemble"] = 0.66
    p.write_text(json.dumps(d))
    out2 = build_site(root=root, out=root / "site" / "_build")
    assert "Filtrar partidos" not in _text(out2, "index.html")
    assert "chips" not in _text(out2, "index.html").replace(".chips", "")


def test_no_raw_injury_counts_and_absences_are_context_in_points(tmp_path):
    root = _repo(tmp_path, False, False)
    path = root / "predictions/2026/week11.json"
    d = json.loads(path.read_text())
    d["games"][0]["context"].update({"home_out_lag": 1, "away_out_lag": 5})
    d["games"][0]["absences"] = {
        "home": [],
        "away": [{"player": "Pat Example", "position": "QB", "status": "out", "points": 4.3}],
    }
    path.write_text(json.dumps(d))
    out = build_site(root=root, out=root / "site" / "_build")
    for page in ("index.html", "jornada/11.html", "partido/2026_11_IND_HOU.html"):
        html = _text(out, page)
        assert "frente a" not in html and "5 frente" not in html, page
    home, game = _text(out, "index.html"), _text(out, "partido/2026_11_IND_HOU.html")
    assert (
        "Pat Example" in home
        and "4,3 pts" in home
        and "no est\u00e1 incluido en el n\u00famero" in home
    )
    assert "4,3 puntos de margen por partido" in game and "no entra en las cifras" in game
    # a game with no notable absence mentions none
    assert "Bajas notables" not in _text(out, "partido/2026_11_ARI_KC.html")


def test_no_bookmaker_prices_or_exchanges_anywhere(tmp_path):
    _, out = _build(tmp_path)
    for page in out.rglob("*.html"):
        html = page.read_text().lower()
        for word in (
            "betfair",
            "matchbook",
            "smarkets",
            "mejor cuota",
            "best price",
            "valor esperado:",
        ):
            assert word not in html, (page.name, word)
        assert "bk" not in re.sub(r"[^a-z]", " ", html).split(), page.name
    game = _text(out, "partido/2026_11_IND_HOU.html")
    assert "consenso de 1 operadores" in game and "No mostramos cuotas" not in game
    assert "No mostramos cuotas de casas" in _text(out, "metodo.html")


def test_team_names_are_official_english_in_both_languages(tmp_path):
    _, out = _build(tmp_path)
    for page in out.rglob("*.html"):
        html = page.read_text()
        for bad in (
            "Nueva York",
            "Los \u00c1ngeles",
            "Filadelfia",
            "Nueva Inglaterra",
            "Nueva Orleans",
        ):
            assert bad not in html, (page.name, bad)
    assert "Indianapolis Colts" in _text(out, "index.html")
    assert "Houston Texans" in _text(out, "en/index.html")


def test_every_template_and_code_key_exists_in_both_languages():
    assert set(STRINGS["es"]) == set(STRINGS["en"])
    here = Path(__file__).resolve().parents[1] / "src/ensemblitz/site"
    used: set[str] = set()
    for f in (here / "templates").glob("*.html"):
        used |= set(re.findall(r"\bt[x]?\('([A-Za-z0-9_.]+)'", f.read_text()))
    used |= set(
        re.findall(r"L\.t(?:ext)?\(\s*\"([A-Za-z0-9_.]+)\"", (here / "build.py").read_text())
    )
    dynamic = {
        "comp_",
        "comp_short_",
        "hist.kind_",
        "hist.src_",
        "status_",
        "fact.venue_",
        "grp_",
        "grp_desc_",
        "unit_",
        "band.",
        "po.conf_",
        "mu.m_",
        "mu.val_",
        "mu2.m_",
        "stakes.",
    }
    missing = {k for k in used if k not in STRINGS["es"] and k not in dynamic}
    assert not missing, missing
    for pre, keys in (
        ("comp_", ["ensemble_model_only", "elo", "kf", "lgbm", "market", "lgbm_mkt", "ensemble"]),
        ("hist.kind_", ["model_only", "ensemble"]),
        ("hist.src_", ["official", "model_only", "ensemble", "market"]),
        ("status_", ["out", "doubtful", "questionable", "returning", "other"]),
        ("fact.venue_", ["dome", "open", "open_nowx"]),
        (
            "grp_desc_",
            ["pass_game", "rush_game", "efficiency", "qb", "team_strength", "situational"],
        ),
        (
            "grp_",
            ["pass_game", "rush_game", "efficiency", "qb", "team_strength", "situational"],
        ),
        ("mu.m_", ["pass", "rush", "sr", "rating"]),
        ("mu.val_", ["games", "db"]),
        ("mu2.m_", ["sack", "qb_hit", "explosive", "third", "rz_td", "pace", "neutral"]),
        (
            "band.",
            [
                "away_22p",
                "away_15_21",
                "away_15",
                "away_8_14",
                "away_4_7",
                "away_1_7",
                "away_1_3",
                "tie",
                "home_1_3",
                "home_1_7",
                "home_4_7",
                "home_8_14",
                "home_15_21",
                "home_15",
                "home_22p",
            ],
        ),
    ):
        for k in keys:
            assert pre + k in STRINGS["es"], pre + k


def test_no_em_dash_in_any_string():
    for lang, table in STRINGS.items():
        for k, v in table.items():
            assert "\u2014" not in v, (lang, k)


def test_site_builds_with_nothing(tmp_path):
    out = build_site(root=tmp_path, out=tmp_path / "site" / "_build")
    assert (out / "404.html").is_file() and not (out / "en" / "404.html").exists()
    assert "404.html" not in (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "Sin jornada" in _text(out, "index.html")
    assert "No week yet" in _text(out, "en/index.html")
    assert "Todav\u00eda no hay partidos terminados" in _text(out, "historial.html")


def test_legacy_pick_is_labelled_and_has_no_ranges(tmp_path):
    _, out = _build(tmp_path, False, False)
    game = _text(out, "partido/2026_11_ARI_KC.html")
    assert "antes del cambio de modelo" in game
    assert "antes del cambio de modelo" in _text(out, "index.html")
    assert "antes del cambio de modelo" not in _text(out, "partido/2026_11_IND_HOU.html")


def _graded(root, rows):
    (root / "results/2026").mkdir(parents=True)
    (root / "results/2026/week11.json").write_text(json.dumps(rows))


def test_history_grades_each_pick_against_its_own_headline(tmp_path):
    root = _repo(tmp_path, False, False)
    base = {"season": 2026, "week": 11, "total": 41.0}
    rows = [
        {
            **base,
            "game_id": "2026_11_IND_HOU",
            "home_team": "HOU",
            "away_team": "IND",
            "result": 7.0,
            "pick": "HOU",
            "headline": "model_only",
            "headline_correct": 1,
            "ensemble_model_only_correct": 1,
            "ensemble_correct": 1,
            "market_correct": 1,
        },
        {
            **base,
            "game_id": "2026_11_ARI_KC",
            "home_team": "KC",
            "away_team": "ARI",
            "result": -3.0,
            "total": 40.0,
            "pick": "KC",
            "ensemble_correct": 0,  # a pick saved before the change: no headline fields
            "ensemble_model_only_correct": 1,
            "market_correct": 0,
        },
    ]
    _graded(root, rows)
    out = build_site(root=root, out=root / "site" / "_build")
    hist = _text(out, "historial.html")
    assert "1/2" in hist  # official: model_only hit, legacy ensemble pick missed
    assert "modelo solo" in hist and "mezcla con el mercado (anterior)" in hist
    assert "<svg" in hist
    assert "Final: IND 17, HOU 24" in _text(out, "index.html")
    hist_en = _text(out, "en/history.html")
    assert "blend with the market (earlier)" in hist_en and "model alone" in hist_en


def test_build_output_has_no_em_dash(tmp_path):
    _, out = _build(tmp_path)
    for page in out.rglob("*.html"):
        assert "\u2014" not in page.read_text(), page.name


def test_weather_hidden_when_not_known(tmp_path):
    root = _repo(tmp_path, False, False)
    path = root / "predictions/2026/week11.json"
    d = json.loads(path.read_text())
    for g in d["games"]:
        g["context"].update({"weather_known": 0, "temp": None, "wind": None})
    path.write_text(json.dumps(d))
    out = build_site(root=root, out=root / "site" / "_build")
    game = _text(out, "partido/2026_11_IND_HOU.html")
    assert "\u00b0C" not in game and "km/h" not in game


def test_weather_shown_in_metric_units(tmp_path):
    _, out = _build(tmp_path, False, False)
    game = _text(out, "partido/2026_11_IND_HOU.html")
    assert (
        "10\u202f\u00b0C" in game and "km/h" in game and "\u00b0F" not in game and "mph" not in game
    )


def test_week_without_odds_or_news_shows_no_repo_paths(tmp_path):
    _, out = _build(tmp_path, False, False)
    for page in ("index.html", "jornada/11.html", "partido/2026_11_IND_HOU.html"):
        html = _text(out, page)
        assert "reports/odds" not in html and "predictions/" not in html, page
    home = _text(out, "index.html")
    assert "l\u00ednea previa al partido de nflverse" in home
    assert "consenso previo al partido" in home
    assert "nflverse_line" not in home


def test_en_pages_use_12h_eastern_time_and_group_snf_on_sunday(tmp_path):
    root = _repo(tmp_path, True, False)
    path = root / "predictions/2026/week11.json"
    d = json.loads(path.read_text())
    # SNF: Monday 01:20Z = Monday 02:20 Madrid (CET), Sunday 8:20 PM ET (EST)
    d["games"][0]["kickoff_utc"] = "2099-11-23T01:20:00Z"
    # Early September EDT game: 17:00Z = 19:00 Madrid (CEST), 1:00 PM ET (EDT)
    d["games"][1]["kickoff_utc"] = "2099-09-14T17:00:00Z"
    path.write_text(json.dumps(d))
    out = build_site(root=root, out=root / "site" / "_build")

    es_home = _text(out, "index.html")
    en_home = _text(out, "en/index.html")
    assert "02:20" in es_home and "Lunes 23" in es_home
    assert "8:20 PM" in en_home and "Sunday Nov 22" in en_home
    assert "1:00 PM" in en_home and "ET" in en_home
    assert "Madrid" not in en_home
    en_game = _text(out, "en/game/2026_11_IND_HOU.html")
    assert "Sunday Nov 22, 8:20 PM ET." in en_game and "Madrid" not in en_game


def test_game_page_has_single_market_prob_and_separates_nflverse_ref_line(tmp_path):
    root = _repo(tmp_path, True, False)
    pred_p = root / "predictions/2026/week11.json"
    d = json.loads(pred_p.read_text())
    d["games"][0]["home_win_prob"]["market"] = 0.77  # distinct from ensemble 0.70 and odds 0.62
    pred_p.write_text(json.dumps(d))
    out = build_site(root=root, out=root / "site" / "_build")
    game_es = _text(out, "partido/2026_11_IND_HOU.html")
    # Consensus from Odds API is 62%; nflverse 77% must not appear as a second market row
    assert "62 %" in game_es
    assert "Consenso The Odds API (1 operadores, sin margen)" in game_es
    assert "Descargado el" in game_es
    assert "Línea de referencia (nflverse)" in game_es
    assert "HOU −5,5" in game_es  # literal betting spread uses minus
    assert "HOU +6,0" in game_es  # model margin uses positive winning margin
    assert "IND +9 a HOU +20" in game_es  # away -> home range with team labels
    tech = game_es.split('<details class="tech">', 1)[1]
    assert "Mercado (cierre" not in tech and "77 %" not in tech


def test_market_timestamp_distinguishes_fetched_captured_and_read(tmp_path):
    # Case 1: Odds API report -> fetched ("Descargado" / "Fetched")
    _, out1 = _build(tmp_path / "c1", odds=True, backtest=False)
    assert "Fetched" in _text(out1, "en/game/2026_11_IND_HOU.html")

    # Case 2: nflverse fallback -> read ("Leído" / "Read")
    _, out2 = _build(tmp_path / "c2", odds=False, backtest=False)
    en2 = _text(out2, "en/game/2026_11_IND_HOU.html")
    assert "Pre-game nflverse line" in en2 and "Read " in en2

    # Case 3: v1 snapshot with odds_api_consensus.captured_at_utc and no reports/odds/ -> Captured
    root3 = tmp_path / "c3"
    (root3 / "predictions/2026/week11").mkdir(parents=True)
    v1 = {
        "schema_version": "1",
        "season": 2026,
        "week": 11,
        "generated_at_utc": "2026-11-18T21:41:36Z",
        "data_cutoff_utc": "2026-11-18T12:00:00Z",
        "model_version": "0.1.0",
        "git_sha": "abc1234",
        "reproducible": True,
        "data_snapshot": {},
        "games": [
            {
                "game_id": "2026_11_IND_HOU",
                "home_team": "HOU",
                "away_team": "IND",
                "kickoff_utc": "2099-11-20T01:15:00Z",
                "generated_at_utc": "2026-11-18T21:41:36Z",
                "headline": {
                    "home_win_prob": 0.64,
                    "home_points": 26.4,
                    "away_points": 20.4,
                    "distribution": {
                        "home_points": [17.0, 33.0],
                        "away_points": [13.0, 28.0],
                        "margin_home": [-9.0, 20.0],
                        "total": [32.0, 61.0],
                    },
                    "example_score": {"home": 27, "away": 21, "prob": 0.01},
                },
                "ensemble": {"home_win_prob": 0.70, "margin_home": 5.5, "total": 45.0},
                "components": {"elo": 0.65, "kf": 0.66, "lgbm": 0.68, "lgbm_mkt": 0.70},
                "market": [
                    {
                        "source": "odds_api_consensus",
                        "captured_at_utc": "2026-11-18T20:00:00Z",
                        "is_closing": False,
                        "home_win_prob": 0.62,
                        "margin_home": None,
                        "total_line": None,
                        "n_books": 40,
                    }
                ],
                "context": {
                    "home_qb_change": False,
                    "away_qb_change": False,
                    "home_rest_days": 7,
                    "away_rest_days": 7,
                    "dome": False,
                    "weather_known": False,
                    "temp_f": None,
                    "wind_mph": None,
                },
                "absences": {"home": [], "away": []},
            }
        ],
    }
    (root3 / "predictions/2026/week11/20261118T214136Z.json").write_text(json.dumps(v1))
    out3 = build_site(root=root3, out=root3 / "site" / "_build")
    en3 = _text(out3, "en/game/2026_11_IND_HOU.html")
    assert "Captured Nov 18, 2026, 3:00 PM ET" in en3
    # C18 on v1: header uses data_cutoff_utc (7:00 AM ET), footer uses generated_at_utc (4:41 PM ET)
    assert "Data from Nov 18, 2026, 7:00 AM ET" in en3
    assert "Latest picks saved Nov 18, 2026, 4:41 PM ET" in en3


def test_flagged_card_does_not_duplicate_gap_number(tmp_path):
    root = _repo(tmp_path, True, False)
    odds_p = root / "reports/odds/2026_week11.json"
    od = json.loads(odds_p.read_text())
    # +9 pp is below the fixed >= 10 pp threshold, so it must NOT be flagged.
    od["games"][0]["consensus_home_prob_shin"] = 0.55  # 64% vs 55% -> +9
    odds_p.write_text(json.dumps(od))
    out_unflagged = build_site(root=root, out=root / "site" / "_build_9")
    assert "is-flagged" not in _text(out_unflagged, "index.html")

    # +11 pp meets the fixed >= 10 pp threshold and must be flagged without duplicating the gap.
    od["games"][0]["consensus_home_prob_shin"] = 0.53  # 64% vs 53% -> +11
    odds_p.write_text(json.dumps(od))
    out = build_site(root=root, out=root / "site" / "_build")
    es = _text(out, "index.html")
    en = _text(out, "en/index.html")
    assert "is-flagged" in es and "+11" in es and "(nosotros +11)" not in es
    assert "is-flagged" in en and "+11" in en and "(us +11)" not in en


def _gap_build(tmp_path, market: float, name: str):
    root = _repo(tmp_path, True, False)
    odds_p = root / "reports/odds/2026_week11.json"
    od = json.loads(odds_p.read_text())
    od["games"][0]["consensus_home_prob_shin"] = market
    odds_p.write_text(json.dumps(od))
    before = {p: p.read_bytes() for p in (root / "predictions").rglob("*") if p.is_file()}
    out = build_site(root=root, out=root / "site" / name)
    assert before == {p: p.read_bytes() for p in (root / "predictions").rglob("*") if p.is_file()}
    return root, out


def _game_page(out, prefix):
    return (out / prefix / "2026_11_IND_HOU.html").read_text(encoding="utf-8")


def test_gap_warning_two_levels_only_at_or_above_threshold(tmp_path):
    from ensemblitz.explain import DISCREPANCY_10PP_HISTORY as DISC

    warn = {"es": STRINGS["es"]["week.gap_warn"], "en": STRINGS["en"]["week.gap_warn"]}
    warn = {k: v.format(n=DISC["threshold_pp"]) for k, v in warn.items()}
    assert warn["es"] == "Discrepancia fuerte con el mercado: 10 puntos o más"
    assert warn["en"] == "Strong disagreement with the market: 10 points or more"

    _, below = _gap_build(tmp_path / "a", 0.55, "b9")  # 64% vs 55%: +9, not flagged
    for page in ("index.html", "en/index.html"):
        assert "gap-warn" not in _text(below, page)
    assert "gap-alert" not in _game_page(below, "partido")
    assert "gap-alert" not in _game_page(below, "en/game")

    _, out = _gap_build(tmp_path / "b", 0.53, "b11")  # 64% vs 53%: +11, flagged
    assert warn["es"] in _text(out, "index.html")
    assert warn["en"] in _text(out, "en/index.html")
    assert not re.search(r"\bpp\b", _text(out, "index.html") + _text(out, "en/index.html"))
    es_game, en_game = _game_page(out, "partido"), _game_page(out, "en/game")
    for page in (es_game, en_game):
        assert 'class="gap-alert"' in page and 'class="gap-warn"' not in page
    assert "No es una señal de valor ni una recomendación de apuesta" in es_game
    assert "not a value signal and not a betting recommendation" in en_game


def test_gap_numbers_come_from_the_history_constant_everywhere(tmp_path):
    from ensemblitz.explain import DISCREPANCY_10PP_HISTORY as DISC
    from ensemblitz.site.build import disc_fields
    from ensemblitz.site.i18n import Lang

    _, out = _gap_build(tmp_path, 0.53, "b")
    for code, prefix, method in (
        ("es", "partido", "metodo.html"),
        ("en", "en/game", "en/method.html"),
    ):
        f = disc_fields(Lang(code))
        assert f["n_games"].replace(",", "") == str(DISC["n_games"])
        assert f["n_total"].replace(",", "") == str(DISC["n_total"])
        game = _game_page(out, prefix)
        meth = (out / method).read_text(encoding="utf-8")
        for key in ("model_acc", "market_acc", "model_lo", "model_hi", "market_lo", "market_hi"):
            assert f[key] in game and f[key] in meth, (code, key)
        for key in ("gap", "gap_lo", "gap_hi"):
            assert f[key] in game and f[key] in meth, (code, key)
        assert f["share"] in game and f["share"] in meth
    assert Lang("en").pct_int(DISC["market_acc"] * 100, 1) == "65.8%"
    assert Lang("en").pct_int(DISC["model_only_acc"] * 100, 1) == "59.9%"
    assert Lang("en").n(DISC["acc_diff_pp"], 1) == "\u22125.9"


def test_gap_marking_does_not_change_model_figures(tmp_path):
    _, below = _gap_build(tmp_path / "a", 0.55, "b9")
    _, above = _gap_build(tmp_path / "b", 0.53, "b11")
    board = r'<b class="board"[^>]*>[^<]*</b>'
    pts = r'<b class="num">[^<]*</b>'
    for page in ("index.html", "en/index.html"):
        a, b = _text(below, page), _text(above, page)
        assert re.findall(board, a) == re.findall(board, b)
        assert re.findall(pts, a) == re.findall(pts, b)


def test_data_stamp_v0_fallback_and_wall_clock_invariance(tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from ensemblitz.site import build as B

    # v0 fixture has no data_cutoff_utc -> falls back legitimately to generated_at_utc
    root = _repo(tmp_path, False, False)

    class _Clock1(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 18, 10, 0, 0, tzinfo=UTC)

    class _Clock2(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 19, 22, 30, 0, tzinfo=UTC)

    monkeypatch.setattr(B, "datetime", _Clock1)
    out1 = B.build_site(root=root, out=tmp_path / "out1")
    monkeypatch.setattr(B, "datetime", _Clock2)
    out2 = B.build_site(root=root, out=tmp_path / "out2")

    assert _text(out1, "index.html") == _text(out2, "index.html")
    assert _text(out1, "en/index.html") == _text(out2, "en/index.html")
    assert "Datos del 17 nov 2026, 21:00 (Madrid)" in _text(out1, "index.html")
    assert "Data from Nov 17, 2026, 3:00 PM ET" in _text(out1, "en/index.html")


def test_method_page_reconciles_2133_scored_and_keeps_all_season_metrics(tmp_path):
    root = _repo(tmp_path, False, True)
    repo_root = Path(__file__).resolve().parents[1]
    bl_src = repo_root / "reports" / "baseline_2018_2025.json"
    (root / "reports" / "baseline_2018_2025.json").write_text(bl_src.read_text())
    out = build_site(root=root, out=root / "site" / "_build")
    es = _text(out, "metodo.html")
    en = _text(out, "en/method.html")
    assert "2133 partidos decididos" in es and "2141" in es and "8 empates" in es
    assert "2133 decided" in en and "2141" in en and "8 ties" in en
    assert "Solo modelo (acierto / LL)" in es and "Model only (acc / LL)" in en
    assert "reports/" not in es and "docs/" not in es
    assert "reports/" not in en and "docs/" not in en
    assert "En 2026 las columnas de clima usan valores por defecto." in es
    assert "In 2026 the weather columns use default values." in en


def test_check_site_guards_catch_c6_c7_c15_c2_and_ignore_comments(tmp_path):
    import importlib.util

    repo_root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "check_site", repo_root / "scripts" / "check_site.py"
    )
    cs = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(cs)

    root = _repo(tmp_path, True, True)
    (root / "reports" / "baseline_2018_2025.json").write_text(
        (repo_root / "reports" / "baseline_2018_2025.json").read_text()
    )
    out = build_site(root=root, out=root / "site" / "_build")
    assert cs.check_output(out) == []

    # HTML comment mentioning "closing" must NOT trigger C7 visible-text guard
    game_en = out / "en/game/2026_11_IND_HOU.html"
    orig_game = game_en.read_text()
    game_en.write_text(orig_game.replace("</body>", "<!-- closing comment --></body>"))
    assert cs.check_output(out) == []

    # Visible "closing" on game page MUST fail C7
    game_en.write_text(orig_game.replace("</body>", "<p>closing line</p></body>"))
    assert any("closing-line wording" in e for e in cs.check_output(out))

    # Visible "Madrid" on English page MUST fail C6
    game_en.write_text(orig_game.replace("</body>", "<p>Madrid time</p></body>"))
    assert any("Madrid timezone text" in e for e in cs.check_output(out))
    game_en.write_text(orig_game)

    # Duplicate gap inside flagged .mkt MUST fail C15
    es_home = out / "index.html"
    orig_home = es_home.read_text()
    es_home.write_text(
        orig_home.replace(
            "</body>",
            '<div class="mkt"><span class="sig">+11</span> Mercado: 56% (nosotros +11)</div></body>',
        )
    )
    assert any("duplicate market gap" in e for e in cs.check_output(out))
    es_home.write_text(orig_home)

    # Unreconciled 2141 without 2133 on metodo.html MUST fail C2
    meth = out / "metodo.html"
    orig_meth = meth.read_text()
    meth.write_text(orig_meth.replace("2133", "XXXX"))
    assert any("2141 without reconciling 2133" in e for e in cs.check_output(out))
    meth.write_text(orig_meth)


def test_method_fallback_without_baseline_never_prints_na_model_only(tmp_path):
    # Only backtest.json present, no baseline_2018_2025.json
    _, out = _build(tmp_path, odds=False, backtest=True)
    es = _text(out, "metodo.html")
    en = _text(out, "en/method.html")
    assert "log loss n/d" not in es and "log loss of n/a" not in en
    assert "reports/" not in es and "reports/" not in en
    assert "docs/" not in es and "docs/" not in en


def test_pr4_visual_identity_no_doto_no_kickers_full_bleed_hero_and_signal_bar(tmp_path):
    _, out = _build(tmp_path, odds=True, backtest=True)
    css = (out / "assets/style.css").read_text()
    assert "Doto" not in css and "doto" not in css
    assert not (out / "assets/fonts/doto-latin-wght-normal.woff2").exists()
    assert "--paper: #F4F6F8" in css
    assert "--model: #0B3D91" in css
    assert "--mkt: #4A5568" in css
    assert ".chipf" not in css
    for page in (
        "index.html",
        "en/index.html",
        "partido/2026_11_IND_HOU.html",
        "historial.html",
        "metodo.html",
    ):
        html = _text(out, page)
        assert 'class="hero-band"' in html, page
        assert not any(
            "<small" in hm.group(1).lower()
            for hm in re.finditer(r"<h1\b[^>]*>(.*?)</h1>", html, re.S | re.I)
        ), page
        assert 'class="chipf"' not in html, page
    # Season/week context preserved naturally below H1 without eyebrow kickers
    assert "Temporada NFL 2026" in _text(out, "index.html")
    assert "2026 NFL season" in _text(out, "en/index.html")
    assert "Jornada 11, temporada 2026." in _text(out, "partido/2026_11_IND_HOU.html")
    assert "Week 11, 2026 season." in _text(out, "en/game/2026_11_IND_HOU.html")


def test_pr4_check_site_guards_fail_when_broken_on_purpose(tmp_path):
    import importlib.util

    repo_root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "check_site", repo_root / "scripts" / "check_site.py"
    )
    cs = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(cs)

    base_css = (repo_root / "src/ensemblitz/site/static/style.css").read_text()
    assert cs.check_css_rules(base_css) == []

    # Break 1: reintroduce Doto / 3rd font family
    bad_font = base_css + '\n.x { font-family: "Doto", monospace; }\n'
    assert any(
        "forbidden font family" in e or "more than 2 font" in e
        for e in cs.check_css_rules(bad_font)
    )

    # Break 2: font-size below 13px
    bad_size = base_css + "\n.tiny { font-size: 11px; }\n"
    assert any("below 13px" in e for e in cs.check_css_rules(bad_size))

    # Break 3: pill border-radius
    bad_pill = base_css + "\n.badge { border-radius: 999px; }\n"
    assert any("pill border-radius" in e for e in cs.check_css_rules(bad_pill))

    # Break 4: beige token & purple token
    bad_beige = base_css.replace("--paper: #F4F6F8;", "--paper: #F4ECE1;")
    assert any("beige" in e for e in cs.check_css_rules(bad_beige))
    bad_purple = base_css.replace("--ink-2: #3A4452;", "--ink-2: #6D28D9;")
    assert any("purple" in e for e in cs.check_css_rules(bad_purple))

    # Break 5: eyebrow kicker inside <h1> in built HTML
    _, out = _build(tmp_path, odds=True, backtest=False)
    home = out / "index.html"
    orig = home.read_text()
    home.write_text(orig.replace('<h1 id="h">', '<h1 id="h"><small>NFL</small>', 1))
    assert any("eyebrow kicker" in e for e in cs.check_output(out))
    home.write_text(orig)


def test_footer_contains_nflverse_cc_by_attribution(tmp_path: Path) -> None:
    _, out = _build(tmp_path)
    es = (out / "index.html").read_text(encoding="utf-8")
    en = (out / "en" / "index.html").read_text(encoding="utf-8")
    assert "nflverse" in es and "CC-BY 4.0" in es
    assert "nflverse" in en and "CC-BY 4.0" in en


def test_pr5_matchups_placement_two_level_ux_and_check_site(tmp_path: Path) -> None:
    import importlib.util
    import subprocess
    import sys

    spec = importlib.util.spec_from_file_location(
        "test_explain", Path(__file__).resolve().parent / "test_explain.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    _minimal_v1_doc = mod._minimal_v1_doc
    _sample_explanation = mod._sample_explanation

    root = tmp_path / "repo"
    (root / "predictions/2026/week12").mkdir(parents=True)
    v1 = _minimal_v1_doc(with_explanation=True)
    v1["games"][0]["explanation"] = _sample_explanation(season_week=2)  # triggers early-season note
    v1["games"][0]["kickoff_utc"] = "2099-11-29T18:00:00Z"
    (root / "predictions/2026/week12/20261124T180000Z.json").write_text(json.dumps(v1))
    out = root / "site/_build"
    build_site(root=root, out=out)

    es_game = _text(out, "partido/2026_12_IND_HOU.html")
    en_game = _text(out, "en/game/2026_12_IND_HOU.html")
    es_week = _text(out, "index.html")
    en_week = _text(out, "en/index.html")

    # Placement: Matchups to watch immediately after Expected points and before Against the market.
    assert (
        es_game.index("Puntos esperados")
        < es_game.index("Duelos a vigilar")
        < es_game.index("Frente al mercado")
    )
    assert (
        en_game.index("Expected points")
        < en_game.index("Matchups to watch")
        < en_game.index("Against the market")
    )

    # Level 1 visible: plain-language v1 summary + matchups + early-season note + injury provenance cutoff.
    assert "Duelo más marcado" in es_week and "forma reciente" not in es_week
    assert "Biggest unit mismatch" in en_week and "recent form" not in en_week
    assert "Inicio de temporada" in es_game and "Early season" in en_game
    assert "Test Player" in es_game and "no entra en ninguna probabilidad" in es_game
    assert "Test Player" in en_game and "not included in any probability" in en_game

    # Level 2 inside <details class="tech">: separated Stack, LightGBM TreeSHAP, Kalman, and Elo.
    tech_es = es_game.split('<details class="tech">', 1)[1]
    tech_en = en_game.split('<details class="tech">', 1)[1]
    visible_es = es_game.split('<details class="tech">', 1)[0]
    assert "TreeSHAP" in tech_es and "TreeSHAP" not in visible_es
    assert "Agregación exacta del titular" in tech_es
    assert "Descomposición exacta de Kalman" in tech_es
    assert "Descomposición exacta de Elo" in tech_es
    assert "Exact headline stack aggregation" in tech_en
    assert "LightGBM TreeSHAP attributions (LightGBM component only)" in tech_en
    assert "Exact Kalman decomposition" in tech_en
    assert "Exact Elo decomposition" in tech_en

    # Site guard script passes cleanly on v1 rendered output with explanation.
    proc = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "scripts/check_site.py"),
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_verify_page_lists_manifest_and_discloses_browser_and_attestation_scope(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path, True, True)
    manifest = {
        "artifacts": {
            "predictions/2026/week11.json": "a" * 64,
            "predictions/2026/week11/20261118T214136Z.json": "b" * 64,
        }
    }
    (root / "predictions" / "MANIFEST.json").write_text(json.dumps(manifest))
    out = build_site(root=root, out=root / "site" / "_build")

    es_v = _text(out, "verificar.html")
    en_v = _text(out, "en/verify.html")

    # Language twins and manifest entries with SHA-256 and GitHub blob links.
    assert 'href="en/verify.html"' in es_v and 'href="../verificar.html"' in en_v
    for html in (es_v, en_v):
        assert "predictions/2026/week11.json" in html
        assert "predictions/2026/week11/20261118T214136Z.json" in html
        assert ("a" * 64) in html and ("b" * 64) in html
        assert "github.com/jesusparrat/ensemblitz/blob/main/predictions/2026/week11.json" in html
        assert (
            "gh attestation verify predictions/MANIFEST.json --repo jesusparrat/ensemblitz" in html
        )
        assert (
            "gh attestation verify predictions/2026/week11/20261118T214136Z.json"
            " --repo jesusparrat/ensemblitz" in html
        )
        assert 'id="verify-file"' in html
        assert 'id="verify-checker"' in html
        assert "sha256sum" in html
        assert "assets/app.js" in html

    # Explicit Safeguard D disclosures: browser does NOT verify Sigstore signatures;
    # attestations prove artifact integrity and provenance, NOT statistical correctness.
    assert "No verifica firmas Sigstore" in es_v
    assert "No demuestran corrección estadística" in es_v
    assert "does not verify Sigstore signatures" in en_v
    assert "do not prove statistical correctness" in en_v

    # Safeguard H privacy disclosure on both method and verify pages.
    for html in (es_v, en_v):
        assert "ens-theme" in html and "ens-lang" in html and "ens-team" in html
        assert "localStorage" in html
    assert "No usar cookies no equivale a carecer de obligaciones" in es_v
    assert "Using zero cookies does not mean zero privacy obligations" in en_v


def test_nav_excludes_code_link_and_footer_keeps_it(tmp_path: Path) -> None:
    _, out = _build(tmp_path)
    for page, labels, code_word in (
        ("index.html", ("Jornada", "Historial", "Método", "Verificar"), "Código"),
        ("verificar.html", ("Jornada", "Historial", "Método", "Verificar"), "Código"),
        ("en/index.html", ("Week", "Record", "Method", "Verify"), "Code"),
        ("en/verify.html", ("Week", "Record", "Method", "Verify"), "Code"),
    ):
        html = _text(out, page)
        nav_m = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', html, re.S)
        foot_m = re.search(r'<footer class="wrap foot"[^>]*>(.*?)</footer>', html, re.S)
        assert nav_m and foot_m, page
        nav_html, foot_html = nav_m.group(1), foot_m.group(1)
        for label in labels:
            assert label in nav_html, (page, label)
        assert "github.com" not in nav_html and code_word not in nav_html, page
        assert "github.com/jesusparrat/ensemblitz" in foot_html and code_word in foot_html, page


def test_favorite_team_select_copy_link_and_hero_lede(tmp_path: Path) -> None:
    _, out = _build(tmp_path)
    es_home = _text(out, "index.html")
    en_home = _text(out, "en/index.html")
    for html in (es_home, en_home):
        assert 'id="fav-team"' in html
        assert 'data-home="HOU"' in html and 'data-away="IND"' in html

    es_game = _text(out, "partido/2026_11_IND_HOU.html")
    en_game = _text(out, "en/game/2026_11_IND_HOU.html")
    assert "data-copy-url" in es_game and "Copiar enlace" in es_game
    assert "data-copy-url" in en_game and "Copy link" in en_game
    assert (out / "assets/app.js").exists()

    # Refined homepage hero lede is 2 clear sentences preserving season context.
    for html in (es_home, en_home):
        lede_m = re.search(r'<p class="lede">(.*?)</p>', html, re.S)
        assert lede_m is not None
        sentences = [s.strip() for s in lede_m.group(1).strip().split(".") if s.strip()]
        assert len(sentences) == 2, lede_m.group(1)


# ---------------------------------------------------------------- official record, proof strip
def _v1_game(gid: str, home: str, away: str, kick: str, saved: str, home_prob: float) -> dict:
    return {
        "game_id": gid,
        "home_team": home,
        "away_team": away,
        "kickoff_utc": kick,
        "generated_at_utc": saved,
        "headline": {
            "home_win_prob": home_prob,
            "home_points": 25.0,
            "away_points": 20.0,
            "distribution": {},
            "example_score": {"home": 24, "away": 20, "prob": 0.01},
        },
        "ensemble": {"home_win_prob": 0.5, "margin_home": 2.5, "total": 45.0},
        "components": {},
        "market": [
            {
                "source": "nflverse_line",
                "captured_at_utc": saved,
                "is_closing": False,
                "home_win_prob": 0.6,
                "margin_home": 2.5,
                "total_line": 44.5,
            }
        ],
        "context": {
            "home_qb_change": False,
            "away_qb_change": False,
            "home_rest_days": 7,
            "away_rest_days": 7,
            "dome": True,
            "weather_known": False,
        },
        "absences": {"home": [], "away": []},
    }


def _graded_row(gid: str, home: str, away: str, margin: float, **kw) -> dict:
    row = {
        "game_id": gid,
        "season": 2026,
        "week": 12,
        "home_team": home,
        "away_team": away,
        "result": margin,
        "total": 40.0,
        "headline": "model_only",
        "pick": home,
        "headline_correct": int(margin > 0),
        "ensemble_model_only_correct": int(margin > 0),
        "ensemble_model_only_logloss": 0.5,
        "ensemble_correct": int(margin > 0),
        "market_correct": int(margin > 0),
        "market_logloss": 0.4,
    }
    row.update(kw)
    return row


def _history_inputs(rows: list[dict]) -> dict:
    games = [
        _v1_game(
            f"2026_12_A{i}_H{i}",
            f"H{i}",
            f"A{i}",
            f"2026-11-2{i}T18:00:00Z",
            "2026-11-20T10:00:00Z",
            0.65,
        )
        for i in range(1, 4)
    ]
    return {
        "preds": {(2026, 12): {"games": games}},
        "pred_meta": {(2026, 12): {"headline_kinds": {}}},
        "graded": rows,
    }


def test_history_series_use_their_own_denominators_when_market_coverage_is_partial():
    from ensemblitz.site.build import _history

    rows = [
        _graded_row("2026_12_A1_H1", "H1", "A1", 7.0),
        _graded_row(
            "2026_12_A2_H2",
            "H2",
            "A2",
            -3.0,
            market_correct=None,
            market_logloss=None,
        ),
        _graded_row("2026_12_A3_H3", "H3", "A3", 3.0, market_correct=0, market_logloss=0.9),
    ]
    h = _history(_history_inputs(rows))
    assert h["coverage"] == {"official": 3, "market": 2, "model_only": 3, "ensemble": 3}
    assert h["sources"]["market"] == {"ok": 1, "n": 2}
    assert h["sources"]["official"] == {"ok": 2, "n": 3}
    # market hits over market-covered picks so far: 1/1, then unchanged, then 1/2 (never 1/3)
    assert h["series"]["market"] == [1.0, 1.0, 0.5]
    assert h["series"]["official"] == [1.0, 0.5, 2 / 3]
    assert h["series"]["model_only"] == [1.0, 0.5, 2 / 3]
    assert h["ll"]["n"] == 2 and h["ll"]["gap"] == round(0.5 - 0.65, 3)


def test_history_series_start_empty_for_a_source_that_has_not_covered_a_pick_yet():
    from ensemblitz.site.build import _history

    rows = [
        _graded_row("2026_12_A1_H1", "H1", "A1", 7.0, market_correct=None, market_logloss=None),
        _graded_row("2026_12_A2_H2", "H2", "A2", 4.0),
    ]
    h = _history(_history_inputs(rows))
    assert h["series"]["market"] == [None, 1.0]


def _record_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "predictions/2026").mkdir(parents=True)
    (root / "results/2026").mkdir(parents=True)
    (root / "reports").mkdir()
    src = Path(__file__).resolve().parents[1] / "reports" / "backtest.json"
    (root / "reports/backtest.json").write_text(src.read_text())
    games = [
        _v1_game(
            "2026_12_IND_HOU", "HOU", "IND", "2026-11-26T18:00:00Z", "2026-11-24T18:26:45Z", 0.75
        ),
        _v1_game(
            "2026_12_ARI_KC", "KC", "ARI", "2026-11-29T18:00:00Z", "2026-11-28T12:49:38Z", 0.55
        ),
        _v1_game(
            "2026_12_BUF_MIA", "MIA", "BUF", "2026-11-29T21:00:00Z", "2026-11-28T12:49:38Z", 0.68
        ),
        _v1_game(
            "2099_12_DEN_LV", "LV", "DEN", "2099-12-06T18:00:00Z", "2026-12-02T03:00:00Z", 0.6
        ),
    ]
    games[0]["ensemble"]["margin_home"] = 9.5
    games[1]["outcome_bands"] = {"top3": ["home_1_3"], "bands": [{"id": "home_1_3", "prob": 0.3}]}
    doc = {
        "schema_version": "1",
        "season": 2026,
        "week": 12,
        "generated_at_utc": "2026-12-02T03:00:00Z",
        "games": games,
    }
    (root / "predictions/2026/week12.json").write_text(json.dumps(doc))
    rows = [
        _graded_row("2026_12_IND_HOU", "HOU", "IND", 7.0),
        _graded_row(
            "2026_12_ARI_KC", "KC", "ARI", -3.0, outcome_band="home_1_3", outcome_band_rank=2
        ),
        _graded_row("2026_12_BUF_MIA", "MIA", "BUF", 3.0, market_correct=None, market_logloss=None),
        # a 2019 result mixed into a 2026 file, with no matching 2019 snapshot
        _graded_row("2019_05_AAA_BBB", "BBB", "AAA", 14.0, season=2019, week=5),
    ]
    (root / "results/2026/week12.json").write_text(json.dumps(rows))
    # Frozen 2019 snapshot + matching graded result (later timestamp than the 2026 week).
    # Must never enter the official record, weeks, sources, or the proof strip.
    (root / "predictions/2019").mkdir(parents=True)
    (root / "results/2019").mkdir(parents=True)
    hist_game = _v1_game(
        "2019_05_SEA_GB", "GB", "SEA", "2019-10-06T17:00:00Z", "2019-10-05T12:00:00Z", 0.91
    )
    hist_doc = {
        "schema_version": "1",
        "season": 2019,
        "week": 5,
        "generated_at_utc": "2026-12-03T23:00:00Z",
        "games": [hist_game],
    }
    (root / "predictions/2019/week05.json").write_text(json.dumps(hist_doc))
    (root / "results/2019/week05.json").write_text(
        json.dumps([_graded_row("2019_05_SEA_GB", "GB", "SEA", 42.0, season=2019, week=5)])
    )
    return root


def _section(page: str, cls: str) -> str:
    return page.split(f'<section class="{cls}"', 1)[1].split("</section>", 1)[0]


def test_proof_strip_and_track_record_use_only_the_official_graded_2026_picks(tmp_path):
    root = _record_repo(tmp_path)
    out = build_site(root=root, out=root / "site/_build")
    es, en = _text(out, "index.html"), _text(out, "en/index.html")
    for page in (es, en):
        assert 'class="proof"' in page
        strip = _section(page, "proof")
        assert "2026-12-02 03:00:00 UTC" in strip
    strip_es, strip_en = _section(es, "proof"), _section(en, "proof")
    assert "2-1" in strip_es and "en 2 partidos" in strip_es  # official 3 picks, market 2
    assert "2-1" in strip_en and "over 2 games" in strip_en
    assert "no una atestación" in strip_es and "not an attestation" in strip_en
    assert "Sigstore" not in strip_es and "Sigstore" not in strip_en
    assert 'href="historial.html"' in strip_es and 'href="verificar.html"' in strip_es
    assert 'href="../en/history.html"' in strip_en and 'href="../en/verify.html"' in strip_en
    for page, cov in (
        (_text(out, "historial.html"), "2 de 3"),
        (_text(out, "en/history.html"), "2 of 3"),
    ):
        assert "2019_05" not in page and "2133" not in page and "2,133" not in page
        assert "SEA" not in page and " at GB" not in page and " en GB" not in page
        assert "2026-12-03 23:00:00" not in page
        assert "nflverse_line" not in page and "grade.py" not in page
        assert cov in page
        assert "2/3" in page  # official 2 hits over 3 picks
        assert "1/2" in page  # market 1 hit over its own 2 covered picks, never 1/3
    es_h, en_h = _text(out, "historial.html"), _text(out, "en/history.html")
    assert "n = 1" in es_h and "n = 1" in en_h
    assert "n/d" not in en_h
    assert "n/a" in en_h
    assert "línea de nflverse guardada con el pick" in es_h
    assert "nflverse line saved with the pick" in en_h
    assert "Log loss del modelo solo" in es_h
    assert "Model-alone log loss" in en_h
    assert "modelo y mercado" not in es_h and "model and market" not in en_h
    # later-dated 2019 snapshot must not become the proof-strip headline
    for page in (es, en):
        strip = _section(page, "proof")
        assert "2019" not in strip and "SEA" not in strip and "GB" not in strip


def test_history_drops_a_frozen_historical_prediction_and_its_matching_result():
    from ensemblitz.site.build import _history, _proof

    hist_id = "2019_05_SEA_GB"
    rows = [
        _graded_row("2026_12_A1_H1", "H1", "A1", 7.0),
        _graded_row(hist_id, "GB", "SEA", 42.0, season=2019, week=5),
    ]
    inputs = _history_inputs(rows)
    inputs["preds"][(2019, 5)] = {
        "season": 2019,
        "week": 5,
        "generated_at_utc": "2026-12-03T23:00:00Z",
        "games": [
            _v1_game(hist_id, "GB", "SEA", "2019-10-06T17:00:00Z", "2019-10-05T12:00:00Z", 0.91)
        ],
    }
    h = _history(inputs)
    ids = [r["game_id"] for r in h["rows"]]
    assert ids == ["2026_12_A1_H1"]
    assert all(r["season"] == 2026 for r in h["rows"])
    assert h["sources"]["official"] == {"ok": 1, "n": 1}
    assert h["coverage"]["official"] == 1
    assert [w["season"] for w in h["weeks"]] == [2026]
    assert hist_id not in ids
    proof = _proof(inputs, h)
    assert proof is not None
    assert proof["n"] == 1 and proof["ok"] == 1
    assert proof["snapshot"]["season"] == 2026
    assert proof["snapshot"]["week"] == 12


# Real graded games that predate outcome bands (week 11, all 13; week 12 Thu/Fri, first 5).
WEEK11_PRE_BAND_IDS = (
    "2026_11_IND_HOU",
    "2026_11_ARI_KC",
    "2026_11_BAL_CAR",
    "2026_11_JAX_NYG",
    "2026_11_MIA_BUF",
    "2026_11_NO_CHI",
    "2026_11_TB_DET",
    "2026_11_TEN_DAL",
    "2026_11_NYJ_LAC",
    "2026_11_LV_DEN",
    "2026_11_PIT_PHI",
    "2026_11_MIN_SF",
    "2026_11_CIN_WAS",
)
WEEK12_THU_FRI_PRE_BAND_IDS = (
    "2026_12_GB_LA",
    "2026_12_CHI_DET",
    "2026_12_PHI_DAL",
    "2026_12_KC_BUF",
    "2026_12_DEN_PIT",
)


def test_real_pre_band_week11_and_week12_thu_fri_ids_have_no_invented_band():
    from ensemblitz.site.build import _history, load_inputs

    repo = Path(__file__).resolve().parents[1]
    week11 = json.loads((repo / "results/2026/week11.json").read_text())
    week12 = json.loads((repo / "results/2026/week12.json").read_text())
    assert [r["game_id"] for r in week11] == list(WEEK11_PRE_BAND_IDS)
    assert [r["game_id"] for r in week12[:5]] == list(WEEK12_THU_FRI_PRE_BAND_IDS)
    pre_ids = WEEK11_PRE_BAND_IDS + WEEK12_THU_FRI_PRE_BAND_IDS
    for row in list(week11) + week12[:5]:
        assert not row.get("outcome_band_rank")
    hist = _history(load_inputs(repo))
    by_id = {r["game_id"]: r for r in hist["rows"]}
    for gid in pre_ids:
        assert gid in by_id
        assert by_id[gid]["band_rank"] is None


def test_pre_band_games_render_n_d_without_inventing_band_metrics_or_em_dashes(tmp_path):
    root = _record_repo(tmp_path)
    out = build_site(root=root, out=root / "site/_build")
    es = _text(out, "historial.html")
    ledger = es.split('class="sortable stack ledger"', 1)[1].split("</table>", 1)[0]
    ledger = ledger.split("<tbody>", 1)[1]
    rows = re.findall(r"<tr>(.*?)</tr>", ledger, re.S)
    assert len(rows) == 3
    bands = [re.search(r'data-label="Banda de margen">(.*?)</td>', r, re.S).group(1) for r in rows]
    assert sorted(bands) == ["Puesto 2", "n/d", "n/d"]
    weekly = es.split("Resumen por jornada", 1)[1].split("</table>", 1)[0]
    assert "1/1 (100" in weekly  # one banded game, ranked 2: a top-3 hit
    for page in out.rglob("*.html"):
        assert "\u2014" not in page.read_text(), page.name


def test_reliability_diagram_is_static_and_bins_add_up_to_the_graded_games(tmp_path):
    root = _record_repo(tmp_path)
    out = build_site(root=root, out=root / "site/_build")
    for page, label in (("historial.html", "Partidos"), ("en/history.html", "Games")):
        sec = _section(_text(out, page), "reliability")
        assert "<script" not in sec and "<canvas" not in sec
        counts = [int(x) for x in re.findall(rf'data-label="{label}">(\d+)', sec)]
        assert sum(counts) == 3
        assert "calbar" in sec and "style=" in sec


def test_ensemble_margin_is_market_derived_and_not_a_headline_figure(tmp_path):
    root = _record_repo(tmp_path)
    out = build_site(root=root, out=root / "site/_build")
    es_l, en_l = Lang("es"), Lang("en")
    for lang, home, game, wk, label in (
        (
            es_l,
            "index.html",
            "partido/2026_12_IND_HOU.html",
            "jornada/12.html",
            "Margen derivado del mercado (no es un margen independiente del modelo)",
        ),
        (
            en_l,
            "en/index.html",
            "en/game/2026_12_IND_HOU.html",
            "en/week/12.html",
            "Market-derived spread (not an independent model margin)",
        ),
    ):
        shown = lang.spread_line("HOU", "IND", 9.5)
        gp = _text(out, game)
        assert label in gp and shown in gp
        assert gp.index(label) > gp.index('<details class="tech">')
        for page in (home, wk):
            text = _text(out, page)
            assert label not in text and shown not in text
        hist = _text(out, "historial.html" if lang.code == "es" else "en/history.html")
        assert label not in hist and shown not in hist


def test_proof_strip_is_absent_without_graded_picks_and_site_guards_pass(tmp_path):
    import subprocess
    import sys

    _, out = _build(tmp_path)
    assert 'class="proof"' not in _text(out, "index.html")
    root = _record_repo(tmp_path)
    out = build_site(root=root, out=root / "site/_build")
    proc = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "scripts/check_site.py"),
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_season_projection_pages_render_in_both_languages(tmp_path):
    root, out = _build(tmp_path, odds=False, backtest=False)
    for page, lang in (("playoffs.html", "es"), ("en/playoffs.html", "en")):
        html = _text(out, page)
        assert f'<html lang="{lang}"' in html
        assert "\u2014" not in html
        assert "<canvas" not in html
        assert not re.search(r"<script\b(?![^>]*\bsrc=)", html)
        assert html.count('class="pbar-s"') == 32
        assert "20260" in html
        assert 'aria-current="page"' in html
    assert "10.000" in _text(out, "playoffs.html") and "10,000" in _text(out, "en/playoffs.html")
    for page, other in (
        ("playoffs.html", "en/playoffs.html"),
        ("en/playoffs.html", "playoffs.html"),
    ):
        assert 'href="' + ("../" if page.startswith("en/") else "") in _text(out, page)
        assert (out / other).exists()


def test_nav_links_to_the_projection_page_from_every_page(tmp_path):
    root, out = _build(tmp_path, odds=False, backtest=False)
    for page in out.rglob("*.html"):
        rel = page.relative_to(out).as_posix()
        if rel == "404.html":
            continue
        html = page.read_text()
        href = ("../" * rel.count("/")) + (
            "en/playoffs.html" if rel.startswith("en/") else "playoffs.html"
        )
        assert f'<a href="{href}"' in html, rel
        assert (page.parent / href).resolve().exists(), rel


def test_projection_page_states_method_and_tiebreaker_limits(tmp_path):
    root, out = _build(tmp_path, odds=False, backtest=False)
    es, en = _text(out, "playoffs.html"), _text(out, "en/playoffs.html")
    assert "puntos netos" in es and "net points" in en
    assert "pre-freeze" in en and "previas al guardado" in es
    assert not re.search(r"12[- ]level|official NFL tiebreakers", en, re.I)


def test_projection_page_without_season_picks_shows_only_an_empty_notice(tmp_path):
    out = build_site(root=tmp_path, out=tmp_path / "site" / "_build")
    assert "no hay picks publicados" in _text(out, "playoffs.html")
    assert "pbar-s" not in _text(out, "en/playoffs.html")


def test_week_page_leverage_strip_matches_the_projection_and_has_no_jargon(tmp_path):
    from ensemblitz import playoffs as PO
    from ensemblitz.site.build import load_inputs

    root = Path(__file__).resolve().parents[1]
    inputs = load_inputs(root)
    proj = PO.build_projection(root, inputs["preds"])
    cutoff = proj.cutoff_week
    if cutoff is None or not proj.leverage:
        pytest.skip("no open week with leverage games in this checkout")
    out = build_site(root=root, out=tmp_path / "_build")
    for page, week in ((f"jornada/{cutoff}.html", "es"), (f"en/week/{cutoff}.html", "en")):
        html = _text(out, page)
        assert 'class="lev"' in html
        assert html.count("<li><a href=") >= 1
        strip = html[html.index('class="lev"') : html.index('class="notes"')]
        visible = re.sub(r"<[^>]+>", " ", strip)
        assert not re.search(r"\bpp\b", visible, re.I), week
        assert len(re.findall(r'href="[^"]*(?:partido|game)/', strip)) <= 3
        top = proj.leverage[0]
        assert top["home"] in strip and top["away"] in strip
    assert 'class="lev"' not in _text(out, f"jornada/{cutoff - 1}.html")


def test_finished_season_omits_the_leverage_strip_and_renders_playoffs(tmp_path):
    """When every regular-season game is in, the week page must not show a broken leverage strip."""
    import shutil
    from collections import defaultdict

    from ensemblitz import playoffs as PO
    from ensemblitz.site.build import _leverage_view, load_inputs

    src = Path(__file__).resolve().parents[1]
    remaining = [g for g in PO.load_schedule() if g["home_score"] is None]
    work = tmp_path / "repo"
    work.mkdir()
    for name in ("predictions", "models", "reports"):
        if (src / name).exists():
            shutil.copytree(src / name, work / name)
    by_week = defaultdict(list)
    for i, g in enumerate(remaining):
        home, away = (24, 17) if i % 3 else (13, 20)
        by_week[g["week"]].append(
            {"game_id": g["id"], "result": float(home - away), "total": float(home + away)}
        )
    for week, rows in by_week.items():
        dest = work / "results" / "2026" / f"week{week}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(rows), encoding="utf-8")

    inputs = load_inputs(work)
    proj = PO.build_projection(work, inputs["preds"])
    assert proj.remaining_games == 0
    assert proj.cutoff_week is None
    assert proj.leverage == []
    assert _leverage_view(proj, []) == []

    out = build_site(root=work, out=tmp_path / "_build")
    for page in out.rglob("*.html"):
        rel = page.relative_to(out).as_posix()
        if (
            rel in {"index.html", "en/index.html"}
            or "/jornada/" in f"/{rel}"
            or "/week/" in f"/{rel}"
        ):
            assert 'class="lev"' not in page.read_text(), rel
    es, en = _text(out, "playoffs.html"), _text(out, "en/playoffs.html")
    assert 'class="stack proj"' in es and 'class="stack proj"' in en
    assert 'class="empty"' not in es
    assert not re.search(r"<script\b(?![^>]*\bsrc=)", es)
    assert "<canvas" not in es
    assert re.search(r">0</b>|<b>0</b>", es)


def test_partial_week_fixture_keeps_played_game_out_of_the_projection(tmp_path):
    """Self-contained mid-week state: one game of the open week played, the rest pending."""
    from ensemblitz import playoffs as PO
    from ensemblitz.site.build import load_inputs

    unplayed = [g for g in PO.load_schedule() if g["home_score"] is None]
    week = min(g["week"] for g in unplayed)
    open_week = [g for g in unplayed if g["week"] == week]
    assert len(open_week) >= 2
    played, rest = open_week[0], open_week[1:]
    pred_dir = tmp_path / "predictions" / "2026"
    pred_dir.mkdir(parents=True)
    games = [
        dict(_game(g["id"], g["home"], g["away"], "2099-12-01T18:00:00Z"), week=week)
        for g in open_week
    ]
    doc = {"season": 2026, "week": week, "generated_at": "2026-11-17T20:00:00Z", "games": games}
    (pred_dir / f"week{week}.json").write_text(json.dumps(doc), encoding="utf-8")
    res_dir = tmp_path / "results" / "2026"
    res_dir.mkdir(parents=True)
    (res_dir / f"week{week}.json").write_text(
        json.dumps([{"game_id": played["id"], "result": 7.0, "total": 41.0}]), encoding="utf-8"
    )

    inputs = load_inputs(tmp_path)
    proj = PO.build_projection(tmp_path, inputs["preds"])
    rest_ids = {g["id"] for g in rest}
    assert proj.cutoff_week == week
    assert proj.remaining_games == len(unplayed) - 1
    assert proj.frozen_games == len(rest) and proj.rating_games == len(unplayed) - 1 - len(rest)
    assert {x["id"] for x in proj.leverage} <= rest_ids
    assert played["id"] not in {x["id"] for x in proj.leverage}

    out = build_site(root=tmp_path, out=tmp_path / "_build")
    for page in (f"jornada/{week}.html", f"en/week/{week}.html"):
        html = _text(out, page)
        strip = (
            html[html.index('class="lev"') : html.index('class="tools"')]
            if 'class="lev"' in html
            else ""
        )
        assert played["id"] not in strip, page


def _scored(week: int, n: int, played: bool = True) -> list[dict]:
    return [
        {
            "week": week,
            "id": f"2026_{week}_{i}",
            "home_score": 20 if played else None,
            "away_score": 17 if played else None,
        }
        for i in range(n)
    ]


def test_result_coverage_complete_week_partial_week_and_full_season():
    """Coverage follows proj.cutoff_week. It does not invent a second cutoff."""
    from ensemblitz.site.build import result_coverage
    from ensemblitz.site.strings import STRINGS

    complete = result_coverage(13, _scored(12, 2) + _scored(13, 3, played=False))
    assert complete == {
        "kind": "through",
        "played_n": 2,
        "through": 12,
        "partial_week": None,
        "partial_n": 0,
    }
    partial = result_coverage(13, _scored(12, 2) + _scored(13, 1) + _scored(13, 2, played=False))
    assert partial["kind"] == "partial"
    assert partial["through"] == 12 and partial["partial_week"] == 13 and partial["partial_n"] == 1
    assert partial["played_n"] == 3
    done = result_coverage(None, _scored(18, 4))
    assert done["kind"] == "complete" and done["played_n"] == 4 and done["partial_n"] == 0
    assert done["through"] is None

    es_partial = STRINGS["es"]["po.cov_partial_one"].format(through=12, week=13, played=3)
    en_partial = STRINGS["en"]["po.cov_partial_one"].format(through=12, week=13, played=3)
    assert "jornada 12" in es_partial and "jornada 13" in es_partial and "1 partido" in es_partial
    assert "week 12" in en_partial and "week 13" in en_partial and "1 game" in en_partial
    assert "cierre" not in es_partial and "closing" not in en_partial
    es_done = STRINGS["es"]["po.cov_complete"].format(played=4)
    en_done = STRINGS["en"]["po.cov_complete"].format(played=4)
    assert "temporada regular está completa" in es_done
    assert "regular season is complete" in en_done
    es_through = STRINGS["es"]["po.cov_through"].format(through=12, played=2)
    assert "jornada 13" not in es_through and "jornada 12" in es_through


def test_freeze_time_follows_published_and_ignores_generated():
    from ensemblitz.site.build import earliest_published_before_kickoff, grading_provenance

    kick = "2026-12-03T18:00:00Z"
    # generated before kickoff, published at kickoff: excluded.
    excluded = earliest_published_before_kickoff(
        [("2026-12-03T18:00:00Z", "2026-12-01T00:00:00Z", kick)]
    )
    assert excluded is None
    # generated after kickoff, published before kickoff: kept, and it is the published time.
    included = earliest_published_before_kickoff(
        [("2026-12-02T12:00:00Z", "2026-12-05T00:00:00Z", kick)]
    )
    assert included == "2026-12-02T12:00:00Z"
    both = earliest_published_before_kickoff(
        [
            ("2026-12-04T00:00:00Z", "2026-12-01T00:00:00Z", kick),
            ("2026-12-02T08:00:00Z", "2026-12-06T00:00:00Z", kick),
            ("2026-12-02T18:00:00Z", "2026-11-01T00:00:00Z", kick),
        ]
    )
    assert both == "2026-12-02T08:00:00Z"
    # Grading provenance never reads a prediction generated_at, even when the row carries one.
    row = {"graded_at_utc": "2026-12-05T10:00:00Z", "generated_at_utc": "2026-12-01T00:00:00Z"}
    assert grading_provenance(row, "2026-12-08T00:00:00Z") == "2026-12-05T10:00:00Z"
    assert grading_provenance(
        {"generated_at_utc": "2026-12-01T00:00:00Z"}, "2026-12-08T00:00:00Z"
    ) == ("2026-12-08T00:00:00Z")
    assert grading_provenance({}, None) is None


def test_live_record_separates_first_publication_from_grading(tmp_path):
    from ensemblitz import contract_io
    from ensemblitz import ledger as L
    from ensemblitz import playoffs as PO
    from ensemblitz.site.build import _history, load_inputs, result_coverage

    root = Path(__file__).resolve().parents[1]
    inputs = load_inputs(root)
    hist = _history(inputs)
    assert hist["rows"]
    for row in hist["rows"]:
        assert row["saved_at"] and row["saved_at"] < row["kick_utc"]
        assert row["graded_at"] and row["saved_at"] != row["graded_at"]
    week13 = next(r for r in hist["rows"] if r["week"] == 13)
    pubs = []
    for art in L.iter_artifacts(root):
        if (art.season, art.week) != (2026, 13):
            continue
        published = L.publication_time_utc(art, root)
        loaded = contract_io.load_week(art.path)
        game = next(g for g in loaded.doc["games"] if g["game_id"] == week13["game_id"])
        if published < game["kickoff_utc"]:
            pubs.append(published)
    assert week13["saved_at"] == min(pubs)
    graded_file = L.first_publication_utc(path=root / "results" / "2026" / "week13.json", root=root)
    assert week13["graded_at"] == graded_file
    assert week13["saved_at"] != week13["graded_at"]
    assert week13["saved_at"] < week13["kick_utc"]

    games = PO.apply_results(PO.load_schedule(), root / "results")
    proj = PO.build_projection(root, inputs["preds"])
    cov = result_coverage(proj.cutoff_week, games)
    played_results = 0
    partial_results = 0
    for path in (root / "results").glob("*/week*.json"):
        for rec in json.loads(path.read_text()):
            if rec.get("result") is None or rec.get("total") is None:
                continue
            played_results += 1
            if proj.cutoff_week is not None and rec.get("week") == proj.cutoff_week:
                partial_results += 1
    if proj.cutoff_week is None:
        assert cov["kind"] == "complete" and cov["played_n"] >= played_results
    else:
        assert cov["partial_n"] == partial_results
        assert cov["played_n"] == sum(
            1 for g in games if g.get("home_score") is not None and g.get("away_score") is not None
        )

    out = build_site(root=root, out=tmp_path / "_build")
    es, en = _text(out, "playoffs.html"), _text(out, "en/playoffs.html")
    if cov["kind"] == "partial":
        assert f"jornada {cov['through']}" in es and f"jornada {cov['partial_week']}" in es
        assert f"week {cov['through']}" in en and f"week {cov['partial_week']}" in en
        assert str(cov["partial_n"]) in es and str(cov["played_n"]) in es
    elif cov["kind"] == "complete":
        assert "temporada regular está completa" in es
        assert "regular season is complete" in en
    else:
        assert cov["kind"] == "through" and cov["partial_n"] == 0 and cov["through"] is not None
        locked = STRINGS["es"]["po.cov_through"].format(
            through=cov["through"], played=cov["played_n"]
        )
        assert locked in es
        assert f"week {cov['through']}" in en
    for page in (es, en, _text(out, "historial.html"), _text(out, "en/history.html")):
        assert "nflverse_line" not in page and "grade.py" not in page
        assert "línea de cierre" not in page and "closing line" not in page
    assert "consenso previo al partido" in _text(out, "index.html")
    assert "pre-game consensus" in _text(out, "en/index.html")


def test_direction_a_glossary_details_epa_bars_and_375px_css(tmp_path):
    _, out = _build(tmp_path, odds=True, backtest=True)
    css = (out / "assets/style.css").read_text()
    assert "@media (max-width: 375px)" in css
    assert "overflow-x: hidden" in css
    assert ".epa-div" in css and "left: 50%" in css
    es_m, en_m = _text(out, "metodo.html"), _text(out, "en/method.html")
    for html in (es_m, en_m):
        for gid in ("glossary", "spread", "epa", "log-loss", "brier", "consenso"):
            assert f'id="{gid}"' in html, gid
    assert "menor = mejor" in es_m and "lower = better" in en_m
    assert "? Cómo leer estas métricas" in _text(out, "index.html")
    assert "? How to read these metrics" in _text(out, "en/index.html")
    home = _text(out, "index.html")
    assert 'class="read-metrics"' in home
    assert home.count('class="read-metrics"') == 1
    es_game = _text(out, "partido/2026_11_IND_HOU.html")
    if 'class="mu-table"' in es_game:
        assert 'class="epa-div"' in es_game
        assert "0,00" in es_game
        assert "0.00" in _text(out, "en/game/2026_11_IND_HOU.html")
    assert (out / "assets/app.js").exists()
    assert (out / "assets/theme.js").exists()
    assert 'fill="var(--model)"' in home


def test_team_stakes_boundaries():
    from types import SimpleNamespace

    from ensemblitz.site.build import _team_stakes

    probs = {
        "T0": 0.0,
        "T1": 0.05,
        "T2": 0.051,
        "T3": 0.50,
        "T4": 0.949,
        "T5": 0.95,
        "T6": 1.0,
    }
    proj = SimpleNamespace(
        cutoff_week=16,
        teams={k: {"make_playoffs_prob": v} for k, v in probs.items()},
    )
    assert _team_stakes(proj, "T0")["bucket"] == "low"
    assert _team_stakes(proj, "T1")["bucket"] == "low"
    assert _team_stakes(proj, "T2")["bucket"] == "race"
    assert _team_stakes(proj, "T3")["bucket"] == "race"
    assert _team_stakes(proj, "T4")["bucket"] == "race"
    assert _team_stakes(proj, "T5")["bucket"] == "high"
    assert _team_stakes(proj, "T6")["bucket"] == "high"
    assert _team_stakes(SimpleNamespace(cutoff_week=None, teams=proj.teams), "T3") is None


def test_playoffs_leverage_chart_and_cutoff_stakes_zero_lookahead(tmp_path):
    from ensemblitz import playoffs as PO
    from ensemblitz.site.build import load_inputs

    root = Path(__file__).resolve().parents[1]
    inputs = load_inputs(root)
    proj = PO.build_projection(root, inputs["preds"])
    cutoff = proj.cutoff_week
    if cutoff is None or not proj.leverage:
        pytest.skip("no open week with leverage games in this checkout")
    out = build_site(root=root, out=tmp_path / "_build")
    po_es, po_en = _text(out, "playoffs.html"), _text(out, "en/playoffs.html")
    assert 'class="lev lev-chart"' in po_es and 'class="lev lev-chart"' in po_en
    assert 'class="lev-span"' in po_es and 'class="lev-pt lev-pt-loss"' in po_es
    assert 'class="lev-pt lev-pt-win"' in po_es
    assert "simulaciones condicionadas con desempates aproximados" in po_es
    assert "conditional simulations with approximate tiebreakers" in po_en

    es_w, en_w = _text(out, f"jornada/{cutoff}.html"), _text(out, f"en/week/{cutoff}.html")
    assert 'class="stakes-line"' in es_w and 'class="stakes-line"' in en_w
    assert 'class="stakes-line"' not in _text(out, f"jornada/{cutoff - 1}.html")
    assert 'class="stakes-line"' not in _text(out, f"en/week/{cutoff - 1}.html")

    top_id = proj.leverage[0]["id"]
    es_g = _text(out, f"partido/{top_id}.html")
    en_g = _text(out, f"en/game/{top_id}.html")
    assert 'class="stakes-strip"' in es_g and 'class="stakes-strip"' in en_g
    for page in (po_es, po_en, es_w, en_w, es_g, en_g):
        low = page.lower()
        for banned in (
            "rest risk",
            "resting starters",
            "riesgo de descanso",
            "descansará titulares",
        ):
            assert banned not in low, banned
        assert "\u2014" not in page
    for html, cls in (
        (po_es, 'class="lev lev-chart"'),
        (po_en, 'class="lev lev-chart"'),
        (es_g, 'class="stakes-strip"'),
        (en_g, 'class="stakes-strip"'),
    ):
        sec = html[html.index(cls) :].split("</section>", 1)[0]
        assert "\u2013" not in sec
