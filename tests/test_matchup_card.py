"""Matchup Card v1: shrinkage math, pre-game cutoff, graceful gaps and rendered pages."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ensemblitz.features.build import FeatureParams
from ensemblitz.features.ratings import DecayedMean
from ensemblitz.site import matchup as M
from ensemblitz.site.build import build_site
from ensemblitz.site.strings import STRINGS

_spec = importlib.util.spec_from_file_location(
    "test_explain", Path(__file__).resolve().parent / "test_explain.py"
)
_mod = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_mod)
_minimal_v1_doc = _mod._minimal_v1_doc
_sample_explanation = _mod._sample_explanation

ROOT = Path(__file__).resolve().parents[1]
GATED = [
    r"pressure",
    r"explosive",
    r"3rd[- ]down",
    r"tercer",
    r"red[- ]zone",
    r"zona roja",
    r"turnover",
    r"pace",
    r"ritmo",
    r"coverage",
    r"cobertura",
]


def _schedule(through: int = 12) -> list[dict]:
    games = []
    for w in range(1, 14):
        for a, h in (("IND", "HOU"), ("KC", "LA")):
            scored = w <= through
            games.append(
                {
                    "id": f"2026_{w:02d}_{a}_{h}",
                    "week": w,
                    "away": a,
                    "home": h,
                    "away_score": 20 if scored else None,
                    "home_score": 24 if scored else None,
                }
            )
    return games


# ----------------------------------------------------------------------------- shrinkage math
def test_shrink_with_no_sample_is_the_league_mean():
    assert M.shrink(0.9, 0, 150.0) == 0.0
    assert M.shrink(0.9, 0, 150.0, mean=0.04) == 0.04


def test_shrink_approaches_raw_monotonically_and_deterministically():
    raw, k = 0.12, 150.0
    vals = [M.shrink(raw, n, k) for n in (0, 10, 50, 150, 600, 6000, 600000)]
    assert vals == sorted(vals)
    assert vals[0] == 0.0 and 0.0 < vals[3] < raw and abs(vals[-1] - raw) < 1e-3
    assert M.shrink(raw, 150, k) == pytest.approx(raw / 2, abs=1e-6)
    assert vals == [M.shrink(raw, n, k) for n in (0, 10, 50, 150, 600, 6000, 600000)]
    assert M.shrink(-raw, 50, k) == -M.shrink(raw, 50, k)


def test_shrink_rejects_invalid_weights():
    with pytest.raises(ValueError):
        M.shrink(0.1, 0, 0)
    with pytest.raises(ValueError):
        M.shrink(0.1, -1, 5)


def test_constants_are_the_pipeline_priors_and_match_decayed_mean():
    fp = FeatureParams()
    assert (fp.prior_pass, fp.prior_rush) == (M.PRIOR_PASS_PLAYS, M.PRIOR_RUSH_PLAYS)
    assert (fp.prior_sr, fp.qb_prior) == (M.PRIOR_SR_PLAYS, M.PRIOR_QB_DROPBACKS)
    dm = DecayedMean(1.0, fp.qb_prior)
    dm.update("qb", 0.2, 300.0)
    assert dm.value("qb") == pytest.approx(M.shrink(0.2, dm.weight("qb"), fp.qb_prior), abs=1e-6)


def test_serialized_qb_rate_round_trips_through_the_documented_formula():
    qb = _sample_explanation()["qb_matchup"]
    for side in ("home", "away"):
        v, n = qb[f"{side}_epa_per_dropback"], qb[f"{side}_dropbacks"]
        raw = v * (n + M.PRIOR_QB_DROPBACKS) / n
        assert M.shrink(raw, n, M.PRIOR_QB_DROPBACKS) == pytest.approx(v, abs=1e-6)


# ----------------------------------------------------------------------------- card assembly
def test_games_before_counts_only_played_games_of_earlier_weeks():
    sch = _schedule()
    assert M.games_before(sch, "HOU", 2026, 1) == 0
    assert M.games_before(sch, "HOU", 2026, 13) == 12
    assert M.games_before(sch, "HOU", 2025, 13) is None
    assert M.games_before([], "HOU", 2026, 13) is None


def test_card_values_edges_and_n():
    card = M.build_card(_sample_explanation(12), "HOU", "IND", 2026, 12, _schedule())
    assert card["available"]
    away_blk, home_blk = card["blocks"]
    assert (away_blk["off_team"], away_blk["def_team"]) == ("IND", "HOU")
    by = {r["key"]: r for r in home_blk["rows"]}
    assert by["pass"]["off"] == 0.14 and by["pass"]["def"] == 0.08
    assert by["pass"]["edge"] == 0.22 and by["pass"]["to"] == "off"
    assert by["pass"]["off_n"] == 11 and by["pass"]["def_n"] == 11
    assert by["sr"]["off"] is None and by["sr"]["edge"] is None and by["sr"]["off_n"] is None
    assert by["rating"]["edge"] == 2.8
    away_by = {r["key"]: r for r in away_blk["rows"]}
    assert away_by["rush"]["edge"] == -0.14 and away_by["rush"]["to"] == "def"
    assert card["qb"]["edge"] == 0.13 and card["qb"]["to"] == "home"
    assert card["qb"]["home_n"] == 320.0


def test_edge_is_the_sum_of_the_printed_values():
    for blk in M.build_card(_sample_explanation(12), "HOU", "IND", 2026, 12, _schedule())["blocks"]:
        for r in blk["rows"]:
            if r["edge"] is not None:
                assert r["edge"] == round(
                    round(r["off"], r["nd"]) + round(r["def"], r["nd"]), r["nd"]
                )


def test_card_ignores_results_from_the_week_onward_and_a_stale_explanation():
    base = M.build_card(_sample_explanation(12), "HOU", "IND", 2026, 12, _schedule(through=11))
    later = copy.deepcopy(_schedule(through=13))
    assert M.build_card(_sample_explanation(12), "HOU", "IND", 2026, 12, later) == base
    stale = M.build_card(_sample_explanation(9), "HOU", "IND", 2026, 12, _schedule())
    assert stale["available"] is False
    assert all(r["off"] is None and r["edge"] is None for b in stale["blocks"] for r in b["rows"])
    assert stale["qb"]["home"] is None and stale["qb"]["edge"] is None


@pytest.mark.parametrize("expl", [None, {}, {"season_week": 12}])
def test_missing_or_partial_metrics_do_not_crash(expl):
    card = M.build_card(expl, "HOU", "IND", 2026, 12, _schedule())
    assert card["qb"]["home"] is None
    assert all(r["off"] is None for b in card["blocks"] for r in b["rows"])


def test_partial_explanation_keeps_the_available_metrics():
    ex = _sample_explanation(12)
    del ex["kalman"]
    ex["qb_matchup"]["home_epa_per_dropback"] = float("nan")
    card = M.build_card(ex, "HOU", "IND", 2026, 12, _schedule())
    rows = {r["key"]: r for r in card["blocks"][1]["rows"]}
    assert rows["pass"]["off"] == 0.14 and rows["rating"]["off"] is None
    assert card["qb"]["home"] is None and card["qb"]["away"] == -0.02 and card["qb"]["edge"] is None


# ----------------------------------------------------------------------------- rendered pages
def _build(tmp_path: Path, explanation: dict | None, market: float = 0.75, week: int = 12):
    root = tmp_path / "repo"
    (root / f"predictions/2026/week{week}").mkdir(parents=True)
    doc = _minimal_v1_doc(with_explanation=False)
    g = doc["games"][0]
    g["kickoff_utc"] = "2099-11-29T18:00:00Z"
    g["market"][0]["home_win_prob"] = market
    if explanation is not None:
        g["explanation"] = explanation
    doc["week"] = week
    g["game_id"] = f"2026_{week:02d}_IND_HOU"
    (root / f"predictions/2026/week{week}/20261124T180000Z.json").write_text(json.dumps(doc))
    manifest = root / "predictions"
    before = {p: p.read_bytes() for p in manifest.rglob("*") if p.is_file()}
    out = root / "site/_build"
    build_site(root=root, out=out)
    assert before == {p: p.read_bytes() for p in manifest.rglob("*") if p.is_file()}
    return out


def _pages(out: Path, week: int = 12) -> dict[str, str]:
    gid = f"2026_{week:02d}_IND_HOU.html"
    return {
        "es": (out / "partido" / gid).read_text(encoding="utf-8"),
        "en": (out / "en/game" / gid).read_text(encoding="utf-8"),
    }


def _visible(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def test_card_renders_in_both_languages_with_n_k_and_no_script(tmp_path):
    out = _build(tmp_path, _sample_explanation(12))
    pages = _pages(out)
    es, en = pages["es"], pages["en"]
    assert "Cara a cara" in es and "Head to head" in en
    assert "n=11 partidos" in es and "n=11 games" in en
    assert "n=11,0 partidos" not in es and "n=11.0 games" not in en
    assert "n=320,0 dropbacks" in es and "n=320.0 dropbacks" in en
    assert "+0,140" in es and "+0.140" in en
    assert "k = 150 jugadas de pase, 100 de carrera, 150 de tasa de éxito y 200 dropbacks" in es
    assert "k = 150 pass plays, 100 rush plays, 150 success-rate plays and 200 QB dropbacks" in en
    assert "jugadas/dropbacks, no partidos" in es and "plays/dropbacks, not games" in en
    assert "filtro Kalman, no de DecayedMean" in es
    assert "Kalman filter ratings, not DecayedMean" in en
    assert "nflverse" in es.split("Cara a cara", 1)[1] and "nflverse" in en
    assert 'class="epa-div"' in es and 'class="epa-div"' in en
    assert "0,00" in es and "0.00" in en
    assert "0.00" not in es
    assert "? Cómo leer estas métricas" in es and "? How to read these metrics" in en


def test_card_renders_fractional_qb_n_to_one_decimal(tmp_path):
    ex = _sample_explanation(12)
    ex["qb_matchup"]["home_dropbacks"] = 320.4
    ex["qb_matchup"]["away_dropbacks"] = 210.7
    out = _build(tmp_path, ex)
    es, en = _pages(out)["es"], _pages(out)["en"]
    assert "n=320,4 dropbacks" in es and "n=320.4 dropbacks" in en
    assert "n=210,7 dropbacks" in es and "n=210.7 dropbacks" in en
    assert "n=320 dropbacks" not in es and "n=320 dropbacks" not in en
    assert "n=11 partidos" in es and "n=11 games" in en
    assert "n=11,0 partidos" not in es and "n=11.0 games" not in en


def test_card_has_no_script_canvas_or_gated_metrics(tmp_path):
    out = _build(tmp_path, _sample_explanation(12))
    for lang, html in _pages(out).items():
        start = html.index("<h2>" + STRINGS[lang]["mu.h"] + "</h2>")
        end = html.index("<h2>", start + 10)
        section = html[start:end]
        assert "<script" not in section and "<canvas" not in section
        low = _visible(section).lower()
        for pat in GATED:
            assert not re.search(pat, low), (lang, pat)
        assert "\u2014" not in section and not re.search(r"\bpp\b", low)


def test_card_degrades_to_n_d_and_n_a_when_metrics_are_missing(tmp_path):
    ex = _sample_explanation(12)
    ex["kalman"].update(home_off=None, away_def_allowed=None, away_off=None, home_def_allowed=None)
    out = _build(tmp_path, ex)
    es, en = _pages(out)["es"], _pages(out)["en"]
    assert "n/d" in es.split("Cara a cara", 1)[1].split("Duelos a vigilar", 1)[0]
    assert "n/a" in en.split("Head to head", 1)[1].split("Matchups to watch", 1)[0]
    assert "no se guarda" in es and "not stored" in en


def test_card_without_explanation_or_with_a_stale_week_says_so(tmp_path):
    for i, ex in enumerate((None, _sample_explanation(9))):
        out = _build(tmp_path / str(i), ex)
        es, en = _pages(out)["es"], _pages(out)["en"]
        assert STRINGS["es"]["mu.unavailable"] in es
        assert STRINGS["en"]["mu.unavailable"] in en
        assert "mu-table" not in es.split('<details class="tech">', 1)[0]


def test_card_keeps_the_market_derived_label_and_the_gap_alert(tmp_path):
    out = _build(tmp_path, _sample_explanation(12), market=0.55)
    for lang, html in _pages(out).items():
        assert 'class="gap-alert"' in html
        assert STRINGS[lang]["game.ens_margin_label"] in html
        card = html[html.index(STRINGS[lang]["mu.h"]) : html.index('<details class="tech">')]
        assert "ensemble" not in card.lower()
        assert STRINGS[lang]["game.ens_margin_label"] not in card
        assert html.index("gap-alert") < html.index(STRINGS[lang]["mu.h"])


def test_success_rate_row_is_hidden_until_one_real_value_exists(tmp_path):
    label = STRINGS["es"]["mu.m_sr"]
    hidden = _build(tmp_path / "hidden", _sample_explanation(12))
    es_hidden = _pages(hidden)["es"]
    assert label not in es_hidden
    assert "fila no aparece (n/d)" in es_hidden
    shown = _sample_explanation(12)
    shown["success_rate"] = {"away": {"off": 0.041, "def": None}}
    out = _build(tmp_path / "shown", shown)
    es = _pages(out)["es"]
    assert label in es
    assert "fila no aparece" not in es
    assert "n/d" in es.split("Cara a cara", 1)[1]


def test_mu_strings_share_keys_and_the_sr_gap_names_n_na():
    assert {k for k in STRINGS["es"] if k.startswith("mu.")} == {
        k for k in STRINGS["en"] if k.startswith("mu.")
    }
    assert "n/d" in STRINGS["es"]["mu.sr_gap"] and "n/a" in STRINGS["en"]["mu.sr_gap"]


def test_check_site_passes_on_the_rendered_card(tmp_path):
    out = _build(tmp_path, _sample_explanation(12), market=0.55)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_site.py"), str(out)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
