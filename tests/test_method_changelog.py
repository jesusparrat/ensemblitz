"""Tests for the /metodo changelog section and refreshed README figures."""

from __future__ import annotations

from pathlib import Path

from ensemblitz.site.build import build_site
from ensemblitz.site.strings import STRINGS

ROOT = Path(__file__).resolve().parents[1]
EM_DASH = "\u2014"
EN_DASH = "\u2013"


def test_changelog_strings_parity_and_no_dashes() -> None:
    es_keys = {k for k in STRINGS["es"] if k.startswith("method.cl_")}
    en_keys = {k for k in STRINGS["en"] if k.startswith("method.cl_")}
    assert es_keys == en_keys
    assert len(es_keys) >= 30
    for lang in ("es", "en"):
        for key in es_keys:
            val = STRINGS[lang][key]
            assert EM_DASH not in val, f"em dash in {lang}:{key}"
            assert EN_DASH not in val, f"en dash in {lang}:{key}"


def test_method_pages_render_changelog_and_nogo_rows(tmp_path: Path) -> None:
    out = build_site(ROOT, tmp_path / "site")
    es_html = (out / "metodo.html").read_text(encoding="utf-8")
    en_html = (out / "en" / "method.html").read_text(encoding="utf-8")

    for html, figures, sep in (
        (
            es_html,
            ("0,6337", "0,2213", "0,6111", "0,2116", "0,6097", "0,2111", "−0,0028", "+0,0130"),
            ",",
        ),
        (
            en_html,
            ("0.6337", "0.2213", "0.6111", "0.2116", "0.6097", "0.2111", "−0.0028", "+0.0130"),
            ".",
        ),
    ):
        assert 'id="changelog"' in html
        assert '<details class="method-note changelog-note">' in html
        assert '<table class="fit">' in html
        assert EM_DASH not in html
        assert EN_DASH not in html
        for fig in figures:
            assert fig in html, f"missing {fig} for decimal separator {sep!r}"
        for marker in ("mo_cap1", "E2", "P3.1", "P3.2", "P3.2b", "arm_a", "arm_b", "CC BY-SA"):
            assert marker in html, f"missing NO-GO marker {marker}"


def test_readme_has_adopted_vintage_and_no_typographic_dashes() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert EM_DASH not in readme
    assert EN_DASH not in readme
    assert "nflverse-pbp-2015-2025-2ba7582de4753104" in readme
    for fig in ("0.6337", "0.2213", "0.6111", "0.2116", "0.6097", "0.2111"):
        assert fig in readme
    for ref in ("#38", "#43", "#58", "#59", "#63", "#64", "PHASE1.md", "PBP_SIM.md"):
        assert ref in readme
    for doc in ("docs/ROADMAP.md", "docs/CONTRACT.md", "docs/LEDGER.md", "DESIGN.md"):
        assert doc in readme
