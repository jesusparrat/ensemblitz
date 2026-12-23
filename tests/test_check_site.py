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


def test_internal_copy_fails_a_public_page_and_skips_verify_on_purpose(tmp_path):
    _page(tmp_path, "index.html", "<p>See src/ensemblitz/predict.py</p>")
    _page(tmp_path, "verificar.html", "<p>See src/ensemblitz/predict.py and grade.py</p>")
    _page(tmp_path, "en/verify.html", "<p>nflverse_line and reports/BASELINE.md</p>", lang="en")
    errs = check_site.check_internal_copy(tmp_path)
    assert any(e.startswith("index.html:") for e in errs)
    assert not any("verificar.html" in e or e.startswith("en/verify.html") for e in errs)


def test_root_404_needs_both_languages_and_rejects_a_script(tmp_path):
    good = (
        '<html lang="es"><h1>Página no encontrada</h1><a href="/">Inicio</a>'
        '<section lang="en"><h1>Page not found</h1><a href="/en/">Home</a></section></html>'
    )
    (tmp_path / "404.html").write_text(good, encoding="utf-8")
    assert check_site.check_not_found(tmp_path) == []
    (tmp_path / "404.html").write_text(
        good.replace("</html>", "<script></script></html>"), encoding="utf-8"
    )
    assert any("script" in e for e in check_site.check_not_found(tmp_path))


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
    broken = css.replace("--warn: #8A4B08", "--warn: #F0C060", 1)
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
        "The net points step is replaced by a draw. Results are locked. "
        "Los resultados están fijados.</p></section>"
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


def test_record_and_week_pages_reject_internal_ids_and_the_mixed_log_loss_label(tmp_path):
    es = (
        "<h2>Resumen por jornada</h2><p>Log loss del modelo solo</p>"
        "<p>línea de nflverse guardada con el pick</p>"
    )
    en = (
        "<h2>Weekly summary</h2><p>Model-alone log loss</p><p>nflverse line saved with the pick</p>"
    )
    _page(tmp_path, "historial.html", es)
    _page(tmp_path, "en/history.html", en, lang="en")
    _page(tmp_path, "jornada/14.html", "<p>consenso previo al partido</p>")
    _page(tmp_path, "en/week/14.html", "<p>pre-game consensus</p>", lang="en")
    assert check_site.check_data_truth(tmp_path) == []
    _page(tmp_path, "historial.html", es + "<p>nflverse_line grade.py</p>")
    errs = " ".join(check_site.check_data_truth(tmp_path))
    assert "nflverse_line" in errs
    _page(
        tmp_path,
        "en/history.html",
        "<h2>Weekly summary</h2><p>2026 log loss, model and market</p>",
        lang="en",
    )
    errs = " ".join(check_site.check_data_truth(tmp_path))
    assert "log loss labeled as model and market" in errs
    _page(tmp_path, "jornada/14.html", "<p>nflverse_line</p>")
    errs = " ".join(check_site.check_data_truth(tmp_path))
    assert "jornada/14.html" in errs and "nflverse_line" in errs


def test_team_colors_live_css_passes():
    assert check_site.check_team_colors() == []
    assert check_site.check_css_rules() == []


def test_team_colors_rejects_missing_and_typo_codes():
    css = check_site.CSS.read_text(encoding="utf-8")
    missing = css.replace('[data-team="ARI"] { --tm: #97233F; --tm-ink: #FFFFFF; }', "", 1)
    assert any("missing" in e and "ARI" in e for e in check_site.check_team_colors(missing))

    typo = css.replace('[data-team="LA"] {', '[data-team="LAR"] {', 1)
    errs = " ".join(check_site.check_team_colors(typo))
    assert "missing" in errs and "LA" in errs and "unknown" in errs and "LAR" in errs


def test_team_colors_rejects_low_contrast_and_dark_mismatch():
    css = check_site.CSS.read_text(encoding="utf-8")
    low_ink = css.replace(
        '[data-team="ARI"] { --tm: #97233F; --tm-ink: #FFFFFF; }',
        '[data-team="ARI"] { --tm: #97233F; --tm-ink: #808080; }',
        1,
    )
    assert any(
        "ARI (light)" in e and "--tm-ink" in e for e in check_site.check_team_colors(low_ink)
    )

    low_bg = css.replace(
        '[data-team="ARI"] { --tm: #97233F; --tm-ink: #FFFFFF; }',
        '[data-team="ARI"] { --tm: #E8E8E8; --tm-ink: #0C1016; }',
        1,
    )
    errs_bg = check_site.check_team_colors(low_bg)
    assert any("ARI (light)" in e and "--paper" in e for e in errs_bg)
    assert any("ARI (light)" in e and "--surface" in e for e in errs_bg)

    mismatch = css.replace(
        ':root[data-theme="dark"] [data-team="ARI"] { --tm: #E05A78; --tm-ink: #0C1016; }',
        ':root[data-theme="dark"] [data-team="ARI"] { --tm: #E55A6B; --tm-ink: #0C1016; }',
        1,
    )
    assert any("ARI" in e and "!=" in e for e in check_site.check_team_colors(mismatch))


def test_base_palette_keeps_beige_purple_guard_while_team_accents_allow_bal_min():
    css = check_site.CSS.read_text(encoding="utf-8")
    # Live BAL and MIN purples inside [data-team] pass check_css_rules.
    assert check_site.check_css_rules(css) == []
    # Purple/beige on base :root still fails.
    bad_purple = css.replace("--model: #0B3D91;", "--model: #6A3D9A;", 1)
    assert any("purple" in e for e in check_site.check_css_rules(bad_purple))
    bad_beige = css.replace("--paper: #F4F6F8;", "--paper: #F2E8D5;", 1)
    assert any("beige" in e for e in check_site.check_css_rules(bad_beige))


def test_pill_border_radius_allowed_only_on_allowlisted_chart_dots():
    css = check_site.CSS.read_text(encoding="utf-8")
    ok_dot = css + "\n.radar-dot { border-radius: 50%; }\n"
    assert check_site.check_css_rules(ok_dot) == []

    bad_chip = css + "\n.chip { border-radius: 999px; }\n"
    assert any(
        "pill border-radius forbidden" in e and ".chip" in e
        for e in check_site.check_css_rules(bad_chip)
    )
    bad_tag = css + "\n.tag { border-radius: 50%; }\n"
    assert any(
        "pill border-radius forbidden" in e and ".tag" in e
        for e in check_site.check_css_rules(bad_tag)
    )


def test_tape_tick_halo_contrast_all_32_teams():
    import re

    from ensemblitz.site.names import TEAMS

    css = check_site.CSS.read_text(encoding="utf-8")
    m = re.search(r"(?m)^\.tape-tick\s*\{([^}]*)\}", css)
    assert m is not None, ".tape-tick rule missing"
    body = m.group(1)
    assert "z-index: 1" in body
    halo_m = re.search(r"box-shadow:\s*0\s+0\s+0\s+1px\s+var\((--[a-z-]+)\)", body)
    assert halo_m is not None, ".tape-tick must carry a 1px contrasting box-shadow halo"
    halo_var = halo_m.group(1)

    base = check_site.themes(css)
    media_pat = re.compile(
        r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
        re.S,
    )
    media_body = "\n".join(mm.group(1) for mm in media_pat.finditer(css))
    css_no_media = media_pat.sub("", css)

    groups = (
        (
            "light",
            base["light"],
            check_site._parse_team_rules(
                css_no_media, r'(?m)^\s*\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}'
            ),
        ),
        (
            "dark_explicit",
            base["dark"],
            check_site._parse_team_rules(
                css_no_media,
                r'(?m)^\s*:root\[data-theme="dark"\]\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
            ),
        ),
        (
            "dark_system",
            base["dark"],
            check_site._parse_team_rules(
                media_body,
                r':root:not\(\[data-theme="light"\]\)\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
            ),
        ),
    )

    for mode, theme, teams in groups:
        ink = theme["ink"]
        halo = theme[halo_var.lstrip("-")]
        cell_off = theme["cell-off"]
        assert check_site.ratio(ink, halo) >= 3.0, f"{mode}: --ink vs {halo_var}"
        assert max(check_site.ratio(ink, cell_off), check_site.ratio(halo, cell_off)) >= 3.0
        assert set(teams) == set(TEAMS)
        for code in TEAMS:
            tm = teams[code]["tm"]
            best = max(check_site.ratio(ink, tm), check_site.ratio(halo, tm))
            assert best >= 3.0, f"{mode} {code}: {best:.2f}:1"


def test_lev_pt_markers_contrast_all_32_teams():
    import re

    from ensemblitz.site.names import TEAMS

    css = check_site.CSS.read_text(encoding="utf-8")
    assert re.search(
        r"(?m)^\.lev-pt-win\s*\{[^}]*box-shadow:\s*0\s+0\s+0\s+1px\s+var\(--paper\)", css
    )
    assert re.search(
        r"(?m)^\.lev-pt-loss\s*\{[^}]*background:\s*var\(--paper\)[^}]*border:\s*2px\s+solid\s+var\(--ink\)",
        css,
    )

    base = check_site.themes(css)
    media_pat = re.compile(
        r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
        re.S,
    )
    media_body = "\n".join(mm.group(1) for mm in media_pat.finditer(css))
    css_no_media = media_pat.sub("", css)

    groups = (
        (
            "light",
            base["light"],
            check_site._parse_team_rules(
                css_no_media, r'(?m)^\s*\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}'
            ),
        ),
        (
            "dark_explicit",
            base["dark"],
            check_site._parse_team_rules(
                css_no_media,
                r'(?m)^\s*:root\[data-theme="dark"\]\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
            ),
        ),
        (
            "dark_system",
            base["dark"],
            check_site._parse_team_rules(
                media_body,
                r':root:not\(\[data-theme="light"\]\)\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
            ),
        ),
    )

    for mode, theme, teams in groups:
        ink = theme["ink"]
        paper = theme["paper"]
        cell_off = theme["cell-off"]
        assert check_site.ratio(ink, paper) >= 3.0, f"{mode}: --ink vs --paper"
        assert max(check_site.ratio(ink, cell_off), check_site.ratio(paper, cell_off)) >= 3.0
        assert set(teams) == set(TEAMS)
        for code in TEAMS:
            tm = teams[code]["tm"]
            best = max(check_site.ratio(ink, tm), check_site.ratio(paper, tm))
            assert best >= 3.0, f"{mode} {code}: {best:.2f}:1"
