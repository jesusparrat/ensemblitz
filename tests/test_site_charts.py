"""Week radar and LightGBM / stack chart views built from stored snapshot fields."""

from __future__ import annotations

import json
import math

from ensemblitz.site.build import build_site
from ensemblitz.site.charts import SHAP_ROUNDING_TOL, shap_waterfall, stack_blend, week_radar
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


def test_week_radar_sorts_by_abs_home_gap_and_aligns_home_win_axis():
    games = [
        _row(id="small", away="GB", home="CHI", p_home=0.67, mkt_home=0.65, diff=2, flag=False),
        _row(),
        # Favourite-side diff is 20, but home_gap is 55 - 40 = 15 (smaller than 17).
        _row(id="mid", away="CAR", home="PIT", p_home=0.55, mkt_home=0.40, diff=20, flag=True),
        # Half-point rounding case: 50.6% -> 51, 49.4% -> 49, home_gap = +2.
        _row(id="half", away="TEN", home="LV", p_home=0.506, mkt_home=0.494, diff=1, flag=False),
        _row(id="nomkt", away="HOU", home="PHI", p_home=0.33, mkt_home=None, diff=None, flag=False),
        _row(id="nan", away="ARI", home="NO", p_home=float("nan"), mkt_home=0.5, diff=0),
    ]
    rows = week_radar(games)
    assert rows is not None
    assert [r["id"] for r in rows] == ["2026_16_NE_NYJ", "mid", "half", "small"]
    top = rows[0]
    # Favourite-side card values would flip; the radar stays on the home-win axis.
    assert top["model_pct"] == 37
    assert top["mkt_pct"] == 54
    assert top["home_gap"] == 37 - 54
    assert top["model_x"] == 37.0
    assert top["mkt_x"] == 54.0
    assert top["link_x"] == 37.0
    assert top["link_w"] == 17.0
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
    assert abs(view["residue"]) <= SHAP_ROUNDING_TOL
    assert view["steps"][-1]["delta"] == -5.702
    assert view["steps"][-1]["start"] == 0.0


def test_shap_waterfall_allows_within_tolerance_rounding_and_omits_over_tolerance():
    within = shap_waterfall(
        {
            "base_margin": 1.87,
            "pred_margin": 1.892,
            "groups": {"qb": 0.02},
        }
    )
    assert within is not None
    assert any(s["kind"] == "round" for s in within["steps"])
    assert abs(within["residue"] - 0.002) < 1e-9

    # Over SHAP_ROUNDING_TOL (0.03 > 0.005): do not draw as rounding.
    over = shap_waterfall(
        {
            "base_margin": 1.0,
            "pred_margin": 1.05,
            "groups": {"qb": 0.02},
        }
    )
    assert over is None


def test_shap_and_stack_reject_non_finite_and_empty_blocks():
    assert shap_waterfall(None) is None
    assert shap_waterfall({}) is None
    assert shap_waterfall({"base_margin": 1.0, "pred_margin": 1.0, "groups": {}}) is None
    assert (
        shap_waterfall({"base_margin": float("nan"), "pred_margin": 1.0, "groups": {"qb": 0.0}})
        is None
    )
    assert (
        shap_waterfall({"base_margin": 1.0, "pred_margin": float("inf"), "groups": {"qb": 0.0}})
        is None
    )
    assert (
        shap_waterfall({"base_margin": 1.0, "pred_margin": 1.0, "groups": {"qb": float("-inf")}})
        is None
    )

    assert stack_blend(None) is None
    assert stack_blend({"components": ["elo"]}) is None
    assert (
        stack_blend(
            {
                "components": ["elo"],
                "margin_weights": [float("nan")],
                "margin_contributions": {"elo": 0.5},
            }
        )
        is None
    )
    assert (
        stack_blend(
            {
                "components": ["elo"],
                "margin_weights": [0.5],
                "margin_contributions": {"elo": float("inf")},
            }
        )
        is None
    )
    assert (
        stack_blend(
            {
                "components": ["elo"],
                "margin_weights": [0.5],
                "margin_contributions": {"elo": 0.2},
            },
            headline_margin=float("nan"),
        )
        is None
    )


def test_negative_zero_is_normalized_in_waterfall_and_blend():
    wf = shap_waterfall(
        {
            "base_margin": 1.0,
            "pred_margin": 1.0,
            "groups": {"pass_game": -0.0001, "qb": 0.0001},
        }
    )
    assert wf is not None
    pass_step = next(s for s in wf["steps"] if s["key"] == "pass_game")
    assert pass_step["delta"] == 0.0 and not math.copysign(1.0, pass_step["delta"]) < 0
    assert Lang("es").signed(pass_step["delta"], 3) == "0,000"
    assert Lang("en").signed(pass_step["delta"], 3) == "0.000"

    bl = stack_blend(
        {
            "components": ["elo", "kf", "lgbm"],
            "margin_weights": [0.3, 0.3, 0.4],
            "margin_contributions": {"elo": -0.0001, "kf": 0.0, "lgbm": 0.0001},
        }
    )
    assert bl is not None
    assert Lang("es").signed(bl["rows"][0]["contrib"], 3) == "0,000"
    assert Lang("en").signed(bl["sum"], 3) == "0.000"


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


def _build_v1_game(tmp_path, name: str, explanation: dict | None):
    from test_explain import _minimal_v1_doc

    v1_root = tmp_path / name
    (v1_root / "predictions/2026/week12").mkdir(parents=True)
    v1 = _minimal_v1_doc(with_explanation=explanation is not None)
    if explanation is None:
        v1["games"][0].pop("explanation", None)
    else:
        v1["games"][0]["explanation"] = explanation
    v1["games"][0]["kickoff_utc"] = "2099-11-29T18:00:00Z"
    (v1_root / "predictions/2026/week12/20261124T180000Z.json").write_text(json.dumps(v1))
    out = v1_root / "site" / "_build"
    build_site(root=v1_root, out=out)
    return (
        (out / "partido/2026_12_IND_HOU.html").read_text(encoding="utf-8"),
        (out / "en/game/2026_12_IND_HOU.html").read_text(encoding="utf-8"),
        (out / "index.html").read_text(encoding="utf-8"),
    )


def test_week_and_game_pages_render_charts_in_both_languages(tmp_path):
    from test_explain import _sample_explanation
    from test_site import _repo

    root = _repo(tmp_path, True, False)
    out = build_site(root=root, out=root / "site" / "_build")
    es = (out / "index.html").read_text(encoding="utf-8")
    en = (out / "en" / "index.html").read_text(encoding="utf-8")
    assert 'class="radar"' in es and 'class="radar"' in en
    assert 'class="radar-track"' in es and 'class="radar-scale-mid"' in es
    assert "Modelo y mercado, partido a partido" in es
    assert "Model and market, game by game" in en
    assert 'href="partido/2026_11_IND_HOU.html"' in es
    assert "2026_11_IND_HOU.html" in en
    assert 'data-game-id="2026_11_IND_HOU"' in es
    assert 'id="g-2026_11_IND_HOU"' in es
    assert 'data-flag="' in es and 'data-home="HOU"' in es and 'data-away="IND"' in es
    assert 'class="tm-mark" data-team="IND"' in es and 'class="tm-mark" data-team="HOU"' in es
    assert es.count('class="read-metrics"') == 1

    html, html_en, week = _build_v1_game(tmp_path, "v1_full", _sample_explanation())
    assert "De dónde sale el margen de LightGBM" in html
    assert "Valor base de LightGBM" in html
    assert "ventaja de campo" not in html
    assert "Fuerza global previa" in html
    assert 'class="shap-list"' in html and 'class="shap-track"' in html
    assert 'class="blend-head"' in html and 'class="blend-list"' in html
    assert "Peso" in html and "Aporte" in html
    assert "Where the LightGBM margin comes from" in html_en
    assert "LightGBM baseline" in html_en
    assert "home-field baseline" not in html_en
    assert "Prior team strength" in html_en
    assert "Weight" in html_en and "Contrib." in html_en
    assert 'class="radar"' in week
    assert week.count('class="read-metrics"') == 1

    # Legacy card without explanation keeps the page and skips the new charts.
    legacy = (out / "partido/2026_11_ARI_KC.html").read_text(encoding="utf-8")
    assert 'class="shap-list"' not in legacy
    assert 'class="blend-list"' not in legacy
    assert "Detalle técnico" in legacy


def test_partial_or_unreconciled_explanation_hides_only_affected_chart(tmp_path):
    from test_explain import _sample_explanation

    full = _sample_explanation()

    # stack only -> blend renders with h2=blend.h, no shap.h, no duplicate h3.
    stack_payload = {k: v for k, v in full.items() if k != "lgbm_shap"}
    stack_only, stack_only_en, _ = _build_v1_game(tmp_path, "stack_only", stack_payload)
    assert 'class="blend-list"' in stack_only
    assert 'class="shap-list"' not in stack_only
    assert "<h2>Cómo se mezclan Elo, Kalman y LightGBM</h2>" in stack_only
    assert "De dónde sale el margen de LightGBM" not in stack_only
    assert '<h3 class="sub-h">Cómo se mezclan Elo, Kalman y LightGBM</h3>' not in stack_only
    assert "<h2>How Elo, Kalman, and LightGBM combine</h2>" in stack_only_en
    assert "Where the LightGBM margin comes from" not in stack_only_en

    # lgbm_shap only -> waterfall renders with h2=shap.h, blend omitted.
    shap_payload = {k: v for k, v in full.items() if k != "stack"}
    shap_only, _, _ = _build_v1_game(tmp_path, "shap_only", shap_payload)
    assert 'class="shap-list"' in shap_only
    assert 'class="blend-list"' not in shap_only
    assert "<h2>De dónde sale el margen de LightGBM</h2>" in shap_only

    # Unreconciled lgbm_shap (residue > SHAP_ROUNDING_TOL) + valid stack -> only waterfall omitted,
    # and blend heading promotes to h2 with no duplicate h3.
    bad_shap = dict(full["lgbm_shap"], pred_margin=full["lgbm_shap"]["pred_margin"] + 0.5)
    mixed_payload = dict(full, lgbm_shap=bad_shap)
    mixed, _, _ = _build_v1_game(tmp_path, "bad_shap", mixed_payload)
    assert 'class="blend-list"' in mixed
    assert 'class="shap-list"' not in mixed
    assert "<h2>Cómo se mezclan Elo, Kalman y LightGBM</h2>" in mixed
    assert "De dónde sale el margen de LightGBM" not in mixed
    assert '<h3 class="sub-h">Cómo se mezclan Elo, Kalman y LightGBM</h3>' not in mixed

    # Both shap and blend -> h2=shap.h and h3=blend.h.
    both_es, both_en, _ = _build_v1_game(tmp_path, "both_ok", full)
    assert "<h2>De dónde sale el margen de LightGBM</h2>" in both_es
    assert '<h3 class="sub-h">Cómo se mezclan Elo, Kalman y LightGBM</h3>' in both_es
    assert "<h2>Where the LightGBM margin comes from</h2>" in both_en
    assert '<h3 class="sub-h">How Elo, Kalman, and LightGBM combine</h3>' in both_en


def test_chart_copy_has_no_em_dash():
    for code in ("es", "en"):
        table = Lang(code).table
        for key, value in table.items():
            if key.startswith(("radar.", "shap.", "blend.", "grp_desc_")):
                assert "\u2014" not in value
                assert "\u2013" not in value
