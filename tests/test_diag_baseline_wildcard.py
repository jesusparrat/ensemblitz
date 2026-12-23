"""Offline tests for the baseline wild-card audit (synthetic data, no nflverse download)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "diag_baseline_wildcard_audit", ROOT / "scripts/diag_baseline_wildcard_audit.py"
)
DIAG = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(DIAG)


def _row(game_id: str, season: int, week: int, result: float = 3.0) -> dict:
    return {
        "game_id": game_id,
        "season": season,
        "week": week,
        "played": True,
        "result": result,
    }


def test_scoring_proxy_admits_2018_week_18_and_drops_2021_week_19():
    df = pd.DataFrame(
        [
            _row("2018_17_PHI_CHI", 2018, 17),
            _row("2018_18_PHI_CHI", 2018, 18),
            _row("2021_18_PHI_CHI", 2021, 18),
            _row("2021_19_PHI_CHI", 2021, 19),
            _row("2018_18_TIE_XXX", 2018, 18, result=0.0),
        ]
    )
    kept = set(df.loc[DIAG.scoring_proxy_mask(df), "game_id"])
    assert kept == {"2018_17_PHI_CHI", "2018_18_PHI_CHI", "2021_18_PHI_CHI"}


def test_p_label_zero_exceedances_is_not_zero():
    assert DIAG.p_label(0) == "<0.0001"
    assert DIAG.p_label(1, n_boot=10_000) == "0.0002"
    draws = DIAG.two_sided_from_draws(pd.Series([0.01, 0.02, 0.03]).to_numpy())
    assert draws["n_exceedances"] == 0
    assert draws["p_label"] == "<0.0001"


def test_classify_filter_marks_week_proxy_as_evaluation():
    assert (
        DIAG.classify_filter(
            "src/ensemblitz/baseline.py",
            'd = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(REG_ID)]',
        )
        == "evaluation"
    )
    assert DIAG.classify_filter("src/ensemblitz/baseline.py", 'REG_ID = r"^\\d{4}_\\d{2}_"') == (
        "labeling"
    )
    assert (
        DIAG.classify_filter(
            "src/ensemblitz/baseline.py",
            'target = target[target["week"].le(18) & target["game_id"].str.contains(REG_ID)].copy()',
        )
        == "evaluation"
    )
    assert (
        DIAG.classify_filter("src/ensemblitz/margin.py", 'd = d[d["game_type"] == "REG"]')
        == "harmless"
    )


def test_committed_audit_artifacts_reconcile_the_14_rows():
    json_path = ROOT / "reports" / "baseline_wildcard_14_audit.json"
    md_path = ROOT / "docs" / "audit" / "baseline-wildcard-14-audit.md"
    assert json_path.is_file()
    assert md_path.is_file()
    raw = json_path.read_text(encoding="utf-8")
    assert "NaN" not in raw and "Infinity" not in raw
    doc = json.loads(raw)
    rec = doc["reconciliation"]
    assert rec["n_full"] == 2133
    assert rec["n_regular_season_only"] == 2119
    assert rec["n_wildcard"] == 14
    assert rec["wildcard_counts_by_season"] == {"2018": 4, "2019": 4, "2020": 6}
    assert rec["all_14_are_genuine_wc_week_18"] is True
    assert rec["other_non_reg_in_scoring_frame"] == []
    assert rec["n_ties_in_scoring_window"] == 8
    assert len(doc["wildcard_rows"]) == 14
    assert all(row["game_type"] == "WC" and row["week"] == 18 for row in doc["wildcard_rows"])
    assert doc["odds_api_calls"] == 0
    assert doc["protected_untouched"] is True
    assert doc["provenance"]["baseline_components_sha256"] == DIAG.EXPECTED_CACHE_SHA256
    assert doc["training_consumption"]["stacker_consumes_the_14"] is True
    assert doc["recommendation"]["decision"] == "keep_frozen_baseline_untouched"
    md = md_path.read_text(encoding="utf-8")
    assert "\u2014" not in md
    assert "Keep the frozen baseline untouched" in md
    assert "2,119" in md
    assert "README.md" in md
    assert "reports/BASELINE.md" in md


def test_audit_script_does_not_list_protected_writes():
    assert DIAG.JSON_OUT.name == "baseline_wildcard_14_audit.json"
    assert DIAG.MD_OUT.name == "baseline-wildcard-14-audit.md"
    protected = {path.name for path in DIAG.PROTECTED}
    assert "baseline_components.parquet" in protected
    assert DIAG.JSON_OUT not in DIAG.PROTECTED
    assert DIAG.MD_OUT not in DIAG.PROTECTED
