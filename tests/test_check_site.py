import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "check_site", Path(__file__).resolve().parents[1] / "scripts" / "check_site.py"
)
check_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_site)


def test_contrast_tokens_pass():
    assert check_site.check_contrast() == []


def test_ratio_known_values():
    assert round(check_site.ratio("#000000", "#FFFFFF"), 1) == 21.0


def test_em_dash_is_caught(tmp_path):
    (tmp_path / "a.html").write_text("hello \u2014 bye", encoding="utf-8")
    assert any("em dash" in e for e in check_site.check_output(tmp_path))


def _page(tmp_path, name, body, lang="es"):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    alt = (
        '<link rel="alternate" hreflang="es" href="a"><link rel="alternate" hreflang="en" href="b">'
    )
    path.write_text(
        f'<html lang="{lang}"><head>{alt}</head><body><a class="lang" href="x">EN</a>{body}</body></html>',
        encoding="utf-8",
    )


def test_clean_page_passes(tmp_path):
    _page(tmp_path, "index.html", "<p>Gana KC</p>")
    assert check_site.check_output(tmp_path) == []


def test_wrong_language_marker_is_caught(tmp_path):
    _page(tmp_path, "en/index.html", "<p>Hi</p>", lang="es")
    assert any("lang" in e for e in check_site.check_output(tmp_path))


def test_jargon_on_week_page_is_caught_but_not_on_method(tmp_path):
    _page(tmp_path, "index.html", "<p>El ensemble dice 3 pp</p>")
    _page(tmp_path, "metodo.html", "<p>El ensemble dice 3 pp</p>")
    errs = check_site.check_output(tmp_path)
    assert any("index.html" in e and "jargon" in e for e in errs)
    assert not any("metodo.html" in e and "jargon" in e for e in errs)


def test_bookmakers_exchanges_and_spanish_team_names_are_caught(tmp_path):
    _page(tmp_path, "index.html", "<p>Betfair Exchange</p><p>Los Cardenales de Arizona</p>")
    errs = " ".join(check_site.check_output(tmp_path))
    assert "bookmaker" in errs and "Spanish team name" in errs


def test_empty_filter_group_and_injury_counts_are_caught(tmp_path):
    _page(tmp_path, "index.html", '<div class="chips" role="group"> </div><p>12 lesionados</p>')
    errs = " ".join(check_site.check_output(tmp_path))
    assert "empty filter group" in errs and "injury-count" in errs


def test_missing_twin_is_caught(tmp_path):
    _page(tmp_path, "metodo.html", "<p>x</p>")
    assert any("missing English twin" in e for e in check_site.check_parity(tmp_path))
    _page(tmp_path, "en/method.html", "<p>x</p>", lang="en")
    assert check_site.check_parity(tmp_path) == []


def test_semantic_state_tokens_are_registered_and_guarded(tmp_path):
    registered = {(fg, bg) for fg, bg, _ in check_site.PAIRS}
    for tok in ("hit", "miss", "warn", "mkt", "model"):
        for bg in ("paper", "surface"):
            assert (tok, bg) in registered
    css = check_site.CSS.read_text()
    broken = css.replace("--warn: #8A5200", "--warn: #F0C060", 1)
    assert broken != css
    errs = []
    orig = check_site.CSS
    bad = tmp_path / "style.css"
    bad.write_text(broken)
    check_site.CSS = bad
    try:
        errs = check_site.check_contrast()
    finally:
        check_site.CSS = orig
    assert any("warn on paper" in e for e in errs)


def _playoffs_body(extra="", method=True):
    rows = "".join(
        f'<tr><td><span class="pbar-s"><i></i></span>{i} 5%</td></tr>' for i in range(40)
    )
    note = (
        '<section class="proj-method"><p>10,000 simulations, seed 20260. '
        "The net points step is replaced by a draw.</p></section>"
        if method
        else ""
    )
    return f"<table>{rows}</table>{note}{extra}"


def _both_playoff_pages(tmp_path, extra="", method=True):
    _page(
        tmp_path,
        "playoffs.html",
        _playoffs_body(extra, method).replace("net points", "puntos netos"),
    )
    _page(tmp_path, "en/playoffs.html", _playoffs_body(extra, method), lang="en")


def test_playoff_pages_pass_and_missing_page_is_caught(tmp_path):
    _both_playoff_pages(tmp_path)
    assert check_site.check_playoffs(tmp_path) == []
    (tmp_path / "en/playoffs.html").unlink()
    assert any("missing" in e for e in check_site.check_playoffs(tmp_path))


def test_playoff_pages_reject_scripts_canvas_and_official_tiebreak_claims(tmp_path):
    _both_playoff_pages(tmp_path, extra="<script>x()</script><canvas></canvas>")
    assert any("inline script or canvas" in e for e in check_site.check_playoffs(tmp_path))
    _both_playoff_pages(tmp_path, extra="<p>Exact official NFL tiebreakers.</p>")
    assert any("official tiebreaker" in e for e in check_site.check_playoffs(tmp_path))
    _both_playoff_pages(tmp_path, extra='<script src="a.js"></script>')
    assert check_site.check_playoffs(tmp_path) == []


def test_playoff_pages_need_the_method_note(tmp_path):
    _both_playoff_pages(tmp_path, method=False)
    assert any("method note" in e for e in check_site.check_playoffs(tmp_path))
