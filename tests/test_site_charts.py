"""Week radar and LightGBM / stack chart views built from stored snapshot fields."""

from __future__ import annotations

from ensemblitz.site.build import build_site
from ensemblitz.site.charts import shap_waterfall, stack_blend, week_radar
from ensemblitz.site.i18n import Lang


def _row(**kw: object) -> dict:
    base = {
        "id": "2026_16_NE_NYJ",
        "home": "NYJ",
        "away": "NE",
        "p_home": 0.37,
        "mkt_home": 0.54,
        "diff": 17,
        "flag": True,
        "kick": {"day": "Sun Dec 27", "time": "1:00 PM"},
        "final": None,
    }
    base.update(kw)
    return base


def test_week_radar_sorts_by_abs_diff_and_aligns_home_win_axis():
    games = [
        _row(id="small", away="GB", home="CHI", p_home=0.67, mkt_home=0.65, diff=2, flag=False),
        _row(),
        _row(id="mid", away="CAR", home="PIT", p_home=0.55, mkt_home=0.40, diff=15, flag=True),
        _row(id="nomkt", away="HOU", home="PHI", p_home=0.33, mkt_home=None, diff=None, flag=False),
    ]
    rows = week_radar(games)
    assert rows is not None
    assert [r["id"] for r in rows] == ["2026_16_NE_NYJ", "mid", "small"]
    top = rows[0]
    # Favourite-side card values would flip; the radar stays on the home-win axis.
    assert top["model_pct"] == 37
    assert top["mkt_pct"] == 54
    assert top["home_gap"] == 37 - 54
    assert top["model_x"] == 37.0
    assert top["mkt_x"] == 54.0
    assert top["flag"] is True


def test_week_radar_omitted_when_no_game_has_market():
    assert week_radar([_row(mkt_home=None, diff=None)]) is None
    assert week_radar([]) is None


def test_shap_waterfall_orders_groups_and_keeps_exact_steps():
    shap = {
        "base_margin": 1.87,
        "pred_margin": -5.702,
        "groups": {
            "pass_game": 0.067,
            "rush_game": -0.162,
            "efficiency": 0.102,
            "qb": -1.897,
            "team_strength": -6.154,
            "situational": 0.473,
            "weather_extra": 0.001,
        },
    }
    view = shap_waterfall(shap)
    assert view is not None
    kinds = [s["kind"] for s in view["steps"]]
    assert kinds[0] == "base" and kinds[-1] == "pred"
    groups = [s["key"] for s in view["steps"] if s["kind"] == "group"]
    assert groups[0] == "team_strength"
    assert groups[-1] == "weather_extra"
    assert view["steps"][0]["start"] == 0.0
    assert view["steps"][0]["end"] == 1.87
    running = 1.87
    for step in view["steps"][1:-1]:
        assert step["start"] == running
        running = step["end"]
    assert abs(view["residue"]) < 0.01
    assert view["steps"][-1]["delta"] == -5.702
    assert view["steps"][-1]["start"] == 0.0


def test_shap_waterfall_shows_rounding_when_residue_exceeds_one_hundredth():
    view = shap_waterfall(
        {
            "base_margin": 1.0,
            "pred_margin": 1.05,
            "groups": {"qb": 0.02},
        }
    )
    assert view is not None
    assert any(s["kind"] == "round" for s in view["steps"])
    assert abs(view["residue"] - 0.03) < 1e-9


def test_shap_and_stack_absent_on_legacy_payload():
    assert shap_waterfall(None) is None
    assert shap_waterfall({}) is None
    assert stack_blend(None) is None
    assert stack_blend({"components": ["elo"]}) is None


def test_stack_blend_keeps_weights_contributions_and_printed_gap():
    view = stack_blend(
        {
            "components": ["elo", "kf", "lgbm"],
            "margin_weights": [0.2748, 0.3129, 0.4399],
            "margin_contributions": {"elo": -1.021, "kf": -1.811, "lgbm": -2.508},
            "prob_bias": -0.0582,
        },
        headline_margin=-5.3,
    )
    assert view is not None
    assert [r["key"] for r in view["rows"]] == ["elo", "kf", "lgbm"]
    assert view["rows"][2]["weight"] == 0.4399
    assert view["rows"][2]["contrib"] == -2.508
    assert abs(view["sum"] - (-5.340)) < 1e-9
    assert view["headline_gap"] is not None
    assert abs(view["headline_gap"] - ((-5.3) - (-5.340))) < 1e-9


def test_week_and_game_pages_render_charts_in_both_languages(tmp_path):
    import json

    from test_explain import _minimal_v1_doc, _sample_explanation
    from test_site import _repo

    root = _repo(tmp_path, True, False)
    out = build_site(root=root, out=root / "site" / "_build")
    es = (out / "index.html").read_text(encoding="utf-8")
    en = (out / "en" / "index.html").read_text(encoding="utf-8")
    assert 'class="radar"' in es and 'class="radar"' in en
    assert "Modelo y mercado, partido a partido" in es
    assert "Model and market, game by game" in en
    assert 'href="partido/2026_11_IND_HOU.html"' in es
    assert "2026_11_IND_HOU.html" in en
    assert es.count('class="read-metrics"') == 1

    v1_root = tmp_path / "v1"
    (v1_root / "predictions/2026/week12").mkdir(parents=True)
    v1 = _minimal_v1_doc(with_explanation=True)
    v1["games"][0]["explanation"] = _sample_explanation()
    v1["games"][0]["kickoff_utc"] = "2099-11-29T18:00:00Z"
    (v1_root / "predictions/2026/week12/20261124T180000Z.json").write_text(json.dumps(v1))
    v1_out = v1_root / "site" / "_build"
    build_site(root=v1_root, out=v1_out)
    html = (v1_out / "partido/2026_12_IND_HOU.html").read_text(encoding="utf-8")
    html_en = (v1_out / "en/game/2026_12_IND_HOU.html").read_text(encoding="utf-8")
    assert "De dónde sale el margen de LightGBM" in html
    assert "Fuerza global previa" in html
    assert 'class="shap-list"' in html
    assert 'class="blend-list"' in html
    assert "Where the LightGBM margin comes from" in html_en
    assert "Prior team strength" in html_en
    week = (v1_out / "index.html").read_text(encoding="utf-8")
    assert 'class="radar"' in week
    assert week.count('class="read-metrics"') == 1

    # Legacy card without explanation keeps the page and skips the new charts.
    legacy = (out / "partido/2026_11_ARI_KC.html").read_text(encoding="utf-8")
    assert 'class="shap-list"' not in legacy
    assert "Detalle técnico" in legacy


def test_chart_copy_has_no_em_dash():
    for code in ("es", "en"):
        table = Lang(code).table
        for key, value in table.items():
            if key.startswith(("radar.", "shap.", "blend.", "grp_desc_")):
                assert "\u2014" not in value
