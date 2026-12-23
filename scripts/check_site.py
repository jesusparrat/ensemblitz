"""Lightweight checks on the generated site (CI).

Checks: colour contrast of the design tokens, <=2 font families (no Doto/Arial), zero <13px
text in CSS/SVG, zero pills or eyebrow kickers, no beige/purple palette tokens, em dashes,
language markers on every page, jargon and old widgets on the week pages, bookmaker and exchange
names, half-translated team names, empty filter groups, ET on /en/ (no Madrid), no false closing
labels outside method pages, no duplicate gap text on flagged cards, reconciled population
counts on method pages, glossary anchors, metric details, diverging EPA bars, 375px CSS, and a
parseable RSS 2.0 feed with autodiscovery links.

Usage: python scripts/check_site.py [output_dir]   (default: site/_build)
Exits with code 1 if anything fails.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "src/ensemblitz/site/static/style.css"
EM_DASH = "\u2014"

# (foreground, background, minimum). 4.5 normal text, 3.0 non-text elements and large text.
PAIRS = [
    ("ink", "paper", 4.5),
    ("ink", "surface", 4.5),
    ("ink-2", "paper", 4.5),
    ("ink-2", "surface", 4.5),
    ("ink-3", "paper", 4.5),
    ("ink-3", "surface", 4.5),
    ("hit", "paper", 4.5),
    ("hit", "surface", 4.5),
    ("miss", "paper", 4.5),
    ("miss", "surface", 4.5),
    ("warn", "paper", 4.5),
    ("warn", "surface", 4.5),
    ("mkt", "paper", 4.5),
    ("mkt", "surface", 4.5),
    ("model", "paper", 4.5),
    ("model", "surface", 4.5),
    ("on-flag", "flag", 4.5),
    ("flag", "paper", 3.0),  # dark theme only, a mark without text
    ("cell-off", "paper", 1.0),  # decorative; the value is always in text
    ("model", "cell-off", 3.0),  # reliability observed bar (non-text)
    ("ink", "cell-off", 3.0),  # reliability predicted tick (non-text)
    ("bar-other", "paper", 3.0),  # non-picked histogram bars (non-text)
]

# Words that belong on the method page, never on a week page.
JARGON = {
    "es": [
        "ensemble",
        r"\bpp\b",
        "sin comisión",
        "20.000",
        "simulaciones",
        "marcador típico",
    ],
    "en": [
        "ensemble",
        r"\bpp\b",
        "no vig",
        "no-vig",
        "20,000",
        "simulations",
        "typical score",
    ],
}
# Raw injury-count sentences ("12 lesionados", "3 injuries") are banned everywhere.
INJURY_COUNT = re.compile(r"\b\d+\s+(lesionad|lesion|injur|baja)", re.I)
# Only the consensus line is shown, never a bookmaker or an exchange.
BOOKS = re.compile(
    r"betfair|matchbook|pinnacle|bet365|bwin|codere|william hill|unibet|draftkings|fanduel|"
    r"betmgm|betway|888sport|marathonbet|sportium|kirolbet|luckia|betsson|1xbet|bovada",
    re.I,
)
# Spanish team names that must never appear (official English names are used in both languages).
SPANISH_TEAMS = re.compile(
    r"cardenales|halcones|cuervos|\bosos\b|vaqueros|delfines|\bleones\b|potros|jaguares|jefes|"
    r"cargadores|carneros|vikingos|patriotas|\bsantos\b|gigantes|nueva york|nueva orleans|"
    r"los ángeles|filadelfia|nueva inglaterra|bahía de tampa|comandantes|\bacereros\b",
    re.I,
)
# Closing-line wording is only valid on historical method pages (2018-2025 closing backtest).
CLOSING_WORD = re.compile(r"\b(cierre|closing)\b", re.I)
METHOD_PAGES = frozenset({"metodo.html", "en/method.html"})
# Verify names MANIFEST.json on purpose. That naming is out of scope here, so the
# internal-copy scan skips these two pages by name, in the check and in the tests.
VERIFY_PAGES = frozenset({"verificar.html", "en/verify.html"})
NOT_FOUND_PAGE = "404.html"
# Repository paths and module names. Public words such as nflverse, Kalman or Elo do not match.
INTERNAL_COPY = re.compile(
    r"src/|(?<![\w.-])[\w.-]+\.py\b|\.parquet\b|nflverse_line|(?:reports|docs)/[A-Za-z0-9_./-]+"
)
# Season projection pages: pure HTML and CSS, with the method and tiebreaker caveats in view.
PLAYOFF_PAGES = {"playoffs.html": "es", "en/playoffs.html": "en"}
HISTORY_PAGES = {"historial.html": "es", "en/history.html": "en"}
# Internal identifiers and the record headline that used to say the log loss mixed both sources.
SOURCE_ID = re.compile(r"grade\.py|nflverse_line")
RECORD_LL_BAD = {"es": "modelo y mercado", "en": "model and market"}
RECORD_LL_NEED = {"es": "Log loss del modelo solo", "en": "Model-alone log loss"}
WEEK_MARKET_NEED = {"es": "consenso previo al partido", "en": "pre-game consensus"}
HISTORY_MARKET_NEED = {
    "es": "línea de nflverse guardada con el pick",
    "en": "nflverse line saved with the pick",
}
PLAYOFF_COVERAGE = {
    "es": ("están fijados", "temporada regular está completa"),
    "en": ("are locked", "regular season is complete"),
}
INLINE_SCRIPT = re.compile(r"<script\b(?![^>]*\bsrc=)", re.I)
GUID_KEY = re.compile(r"^.+:(\d+):week:(\d+)(?::.*)?$")
OFFICIAL_TIEBREAK_CLAIM = re.compile(
    r"\b(12|doce)[- ](level|step|niveles|pasos)|(exact|official|oficial)\w*\s+(NFL\s+)?tiebreak",
    re.I,
)


class _VisibleTextParser(HTMLParser):
    """Extract only visible user-facing text (skipping scripts, styles, comments, and attributes)."""

    SKIP_TAGS = frozenset({"script", "style", "noscript", "title"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self.SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        # Ignore HTML comments so metadata/comments never trigger visible-text guards.
        return


def _lum(hexcol: str) -> float:
    h = hexcol.lstrip("#")
    ch = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _tokens(block: str) -> dict[str, str]:
    return {k: v.upper() for k, v in re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", block)}


def themes(css: str) -> dict[str, dict[str, str]]:
    light = _tokens(re.search(r":root\s*\{(.*?)\}", css, re.S).group(1))
    dark_m = re.search(r':root\[data-theme="dark"\]\s*\{(.*?)\}', css, re.S)
    if dark_m is None:
        dark_m = re.search(
            r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root(?:\:not\(\[data-theme=\"light\"\]\))?\s*\{(.*?)\}",
            css,
            re.S,
        )
    if dark_m is None:
        raise ValueError("dark theme tokens missing")
    return {"light": light, "dark": {**light, **_tokens(dark_m.group(1))}}


def check_contrast() -> list[str]:
    errors = []
    for name, toks in themes(CSS.read_text()).items():
        for fg, bg, minimum in PAIRS:
            r = ratio(toks[fg], toks[bg])
            if r < minimum:
                errors.append(f"contrast {name}: {fg} on {bg} = {r:.2f} (minimum {minimum})")
    return errors


GENERIC_FONTS = frozenset(
    {
        "inherit",
        "sans-serif",
        "serif",
        "monospace",
        "system-ui",
        "-apple-system",
        "ui-monospace",
        "ui-sans-serif",
        "segoe ui",
        "segoe ui mono",
        "cascadia mono",
        "menlo",
    }
)


def _rgb(hexcol: str) -> tuple[int, int, int]:
    h = hexcol.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def check_css_rules(css_text: str | None = None) -> list[str]:
    """Enforce PR 4 hard rules on CSS: <=2 font families, >=13px, no pills, no beige/purple."""
    css = CSS.read_text() if css_text is None else css_text
    errors: list[str] = []

    # 1. Max 2 custom font families; ban Doto and Arial everywhere.
    custom_fonts: set[str] = set()
    for decl in re.findall(r"font-family\s*:\s*([^;}{]+)", css, re.I):
        for raw in decl.split(","):
            name = raw.strip().strip("\"'")
            if not name or name.startswith("var("):
                continue
            low = name.lower()
            if low in ("doto", "arial"):
                errors.append(f"css: forbidden font family {name!r}")
            if low not in GENERIC_FONTS:
                custom_fonts.add(name)
    if len(custom_fonts) > 2:
        errors.append(f"css: more than 2 font families ({sorted(custom_fonts)})")

    # 2. Zero font sizes below 13px in CSS.
    for m in re.finditer(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", css, re.I):
        sz = float(m.group(1))
        if sz < 13.0:
            errors.append(f"css: font-size below 13px ({m.group(0)})")
    for m in re.finditer(r"font\s*:[^;}{]*?\b(\d+(?:\.\d+)?)px", css, re.I):
        sz = float(m.group(1))
        if sz < 13.0:
            errors.append(f"css: font shorthand below 13px ({m.group(0).strip()})")

    # 3. No pills and no legacy .chipf badge boxes; circular radii allowed on chart marks only.
    if re.search(r"\.chipf\b", css):
        errors.append("css: legacy .chipf badge selector still present")
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel_clean = " ".join(sel.strip().split())
        if sel_clean in ALLOWED_CIRCLE_SELECTORS:
            continue
        for m in re.finditer(r"border-radius\s*:\s*(\d+(?:\.\d+)?)(px|%)", body, re.I):
            val, unit = float(m.group(1)), m.group(2)
            if (unit == "px" and val >= 20) or (unit == "%" and val >= 50):
                errors.append(f"css: pill border-radius forbidden on {sel_clean} ({m.group(0)})")

    # 4. No beige or purple tokens in base light/dark palettes.
    for mode, toks in themes(css).items():
        for name, hx in toks.items():
            if name == "flag":
                continue
            r, g, b = _rgb(hx)
            luma = _lum(hx)
            # Warm beige: light-to-mid neutral shifted clearly yellow/brown (R > B and G > B).
            if luma > 0.35 and (r - b) >= 6 and (g - b) >= 4:
                errors.append(f"palette {mode}: beige/warm token {name}={hx}")
            # Purple/violet: both red and blue clearly elevated above green.
            if (b - g) >= 10 and (r - g) >= 6:
                errors.append(f"palette {mode}: purple token {name}={hx}")
    return errors


ALLOWED_CIRCLE_SELECTORS = frozenset({".radar-dot"})


def _parse_team_rules(block: str, pattern: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for code, body in re.findall(pattern, block):
        out[code] = _tokens(body)
    return out


def check_team_colors(css_text: str | None = None) -> list[str]:
    """Validate all 32 curated franchise accents in light, explicit dark, and system dark modes."""
    from ensemblitz.site.names import TEAMS

    css = CSS.read_text(encoding="utf-8") if css_text is None else css_text
    base = themes(css)
    expected = set(TEAMS.keys())
    errors: list[str] = []

    media_pat = re.compile(
        r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
        re.S,
    )
    media_body = "\n".join(m.group(1) for m in media_pat.finditer(css))
    css_no_media = media_pat.sub("", css)

    light = _parse_team_rules(
        css_no_media,
        r'(?m)^\s*\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
    )
    dark_explicit = _parse_team_rules(
        css_no_media,
        r'(?m)^\s*:root\[data-theme="dark"\]\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
    )
    dark_system = _parse_team_rules(
        media_body,
        r':root:not\(\[data-theme="light"\]\)\s+\[data-team="([A-Z]+)"\]\s*\{([^}]*)\}',
    )

    for label, group in (
        ("light", light),
        ("dark explicit", dark_explicit),
        ("dark system", dark_system),
    ):
        missing = sorted(expected - set(group))
        extra = sorted(set(group) - expected)
        if missing:
            errors.append(f"team colors ({label}): missing {missing}")
        if extra:
            errors.append(f"team colors ({label}): unknown team codes {extra}")

    for code in sorted(expected):
        l_tok = light.get(code, {})
        d_tok = dark_explicit.get(code, {})
        s_tok = dark_system.get(code, {})
        if code in dark_explicit and code in dark_system and d_tok != s_tok:
            errors.append(f"team colors {code}: dark explicit {d_tok} != dark system {s_tok}")
        for mode, toks in (("light", l_tok), ("dark", d_tok)):
            if not toks:
                continue
            tm = toks.get("tm")
            tm_ink = toks.get("tm-ink")
            if not tm or not tm_ink:
                errors.append(f"team colors {code} ({mode}): missing --tm or --tm-ink")
                continue
            r_ink = ratio(tm_ink, tm)
            if r_ink < 4.5:
                errors.append(
                    f"team colors {code} ({mode}): --tm-ink {tm_ink} on --tm {tm} = {r_ink:.2f} (< 4.5)"
                )
            for bg_name in ("paper", "surface"):
                r_bg = ratio(tm, base[mode][bg_name])
                if r_bg < 3.0:
                    errors.append(
                        f"team colors {code} ({mode}): --tm {tm} on --{bg_name} = {r_bg:.2f} (< 3.0)"
                    )
    return errors


def _strip_tags(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    parser.close()
    return " ".join(parser.parts)


def _lang_of(rel: Path) -> str:
    return "en" if rel.parts[0] == "en" else "es"


def check_parity(out: Path) -> list[str]:
    """Every Spanish page has its English twin."""
    from ensemblitz.site.build import ROUTES

    errors = []
    pages = {p.relative_to(out).as_posix() for p in out.rglob("*.html")}
    for kind, es_tpl in ROUTES["es"].items():
        pat = re.compile("^" + re.escape(es_tpl).replace(r"\{\}", "(.+)") + "$")
        for rel in sorted(pages):
            m = pat.match(rel)
            if m:
                twin = ROUTES["en"][kind].format(*m.groups())
                if twin not in pages:
                    errors.append(f"{rel}: missing English twin {twin}")
    return errors


def check_output(out: Path) -> list[str]:
    errors = []
    pages = sorted(out.rglob("*.html"))
    if not pages:
        return [f"no HTML in {out}"]
    for page in pages:
        rel = page.relative_to(out)
        rel_posix = rel.as_posix()
        text = page.read_text(encoding="utf-8")
        lang = _lang_of(rel)
        if EM_DASH in text:
            errors.append(f"em dash in {rel}")
        m = re.search(r'<html[^>]*\blang="([a-z]{2})"', text)
        if not m or m.group(1) != lang:
            errors.append(f"{rel}: <html lang> should be {lang!r}")
        if rel_posix != NOT_FOUND_PAGE:
            alts = set(re.findall(r'rel="alternate" hreflang="([a-z-]+)"', text))
            if not {"es", "en"} <= alts:
                errors.append(f"{rel}: missing hreflang alternates for es and en")
            if 'class="lang"' not in text:
                errors.append(f"{rel}: missing language switch")
        visible = _strip_tags(text)
        if INJURY_COUNT.search(visible):
            errors.append(f"{rel}: raw injury-count sentence")
        if BOOKS.search(visible):
            errors.append(f"{rel}: bookmaker or exchange name ({BOOKS.search(visible).group(0)})")
        if SPANISH_TEAMS.search(visible):
            errors.append(f"{rel}: Spanish team name ({SPANISH_TEAMS.search(visible).group(0)})")
        # C6: English pages must use ET, never Madrid time.
        if lang == "en":
            if re.search(r"\bmadrid\b", visible, re.I):
                errors.append(f"{rel}: Madrid timezone text on English page")
            if re.search(r"\b\d{1,2}:\d{2}\b", visible) and not re.search(r"\bET\b", visible):
                errors.append(f"{rel}: time shown on English page without ET label")
        # C7: Closing-line wording is forbidden in visible text outside historical method pages.
        if rel_posix not in METHOD_PAGES and CLOSING_WORD.search(visible):
            hit = CLOSING_WORD.search(visible).group(0)
            errors.append(f"{rel}: closing-line wording outside method page ({hit})")
        # C2: Method pages mentioning 2141 must reconcile it with 2133 decided games.
        if rel_posix in METHOD_PAGES:
            has_2141 = bool(re.search(r"\b2[.,]?141\b", visible))
            has_2133 = bool(re.search(r"\b2[.,]?133\b", visible))
            if has_2141 and not has_2133:
                errors.append(f"{rel}: mentions 2141 without reconciling 2133 decided games")
        # PR 4: No eyebrow kickers (<small> inside <h1>), no legacy .chipf, no <13px inline SVG.
        if any(
            re.search(r"<small\b", hm.group(1), re.I)
            for hm in re.finditer(r"<h1\b[^>]*>(.*?)</h1>", text, re.S | re.I)
        ):
            errors.append(f"{rel}: eyebrow kicker (<small> inside <h1>) forbidden")
        if 'class="chipf"' in text:
            errors.append(f"{rel}: legacy .chipf badge class still present")
        for m_svg in re.finditer(r'font-size\s*=\s*"(\d+(?:\.\d+)?)"', text, re.I):
            if float(m_svg.group(1)) < 13.0:
                errors.append(f"{rel}: inline SVG font-size below 13px ({m_svg.group(0)})")
        # C15: Flagged cards must not repeat the difference in parentheses next to the signal bar.
        for mkt in re.finditer(r'<div class="mkt"[^>]*>(.*?)</div>', text, re.S):
            if 'class="sig"' in mkt.group(1):
                mkt_vis = _strip_tags(mkt.group(1))
                if re.search(r"\((nosotros|us)\s", mkt_vis, re.I):
                    errors.append(f"{rel}: duplicate market gap on flagged card")
        for grp in re.finditer(r'<div class="chips"[^>]*>(.*?)</div>', text, re.S):
            if "<button" not in grp.group(1):
                errors.append(f"{rel}: empty filter group")
        if "pbar" in text and re.search(r'class="(cells|cell)\b', text):
            errors.append(f"{rel}: segmented bar still present")
        is_week = rel.name == "index.html" or rel.parts[-2:-1] in (("jornada",), ("week",))
        if is_week:
            low = visible.lower()
            for pat in JARGON[lang]:
                if re.search(pat, low):
                    errors.append(f"{rel}: jargon on a week page ({pat})")
    for asset in (out / "assets").rglob("*.[jc]s*"):
        if EM_DASH in asset.read_text(encoding="utf-8", errors="ignore"):
            errors.append(f"em dash in {asset.relative_to(out)}")
    return errors


def check_playoffs(out: Path) -> list[str]:
    """Both season projection pages exist, carry no script or canvas of their own and say how
    the table was made (simulation count, seed, tiebreaker approximation)."""
    errors = []
    for rel, lang in PLAYOFF_PAGES.items():
        path = out / rel
        if not path.exists():
            errors.append(f"{rel}: season projection page missing")
            continue
        text = path.read_text(encoding="utf-8")
        visible = _strip_tags(text)
        if INLINE_SCRIPT.search(text) or re.search(r"<canvas\b", text, re.I):
            errors.append(f"{rel}: inline script or canvas on a pure HTML and CSS page")
        if 'class="proj-method"' not in text:
            if 'class="empty"' not in text:
                errors.append(f"{rel}: neither the method note nor the empty notice")
            continue
        if not re.search(r"\b10[.,]000\b", visible) or "20260" not in visible:
            errors.append(f"{rel}: simulation count or seed missing from the method note")
        need = "net points" if lang == "en" else "puntos netos"
        if need not in visible:
            errors.append(f"{rel}: tiebreaker approximation note missing ({need!r})")
        if OFFICIAL_TIEBREAK_CLAIM.search(visible):
            errors.append(f"{rel}: claims the full official tiebreaker procedure")
        if 'class="pbar-s"' not in text or visible.count("%") < 32:
            errors.append(f"{rel}: probability bars must sit next to printed percentages")
        if 'class="proj-method"' in text and not any(
            phrase in visible for phrase in PLAYOFF_COVERAGE[lang]
        ):
            errors.append(f"{rel}: locked-result coverage sentence missing")
    return errors


def _is_week_page(rel: Path) -> bool:
    if rel.name == "index.html":
        return True
    return len(rel.parts) >= 2 and rel.parts[-2] in {"jornada", "week"}


def check_data_truth(out: Path) -> list[str]:
    """Week and record pages name their market, and the record log loss names the model alone.

    The saved nflverse line is never called a closing line (that word is already rejected
    outside the method pages) and the page never prints ``grade.py`` or ``nflverse_line``.
    """
    errors = []
    for rel, lang in HISTORY_PAGES.items():
        path = out / rel
        if not path.exists():
            errors.append(f"{rel}: record page missing")
            continue
        visible = _strip_tags(path.read_text(encoding="utf-8"))
        if SOURCE_ID.search(visible):
            errors.append(
                f"{rel}: internal source id in visible text ({SOURCE_ID.search(visible).group(0)})"
            )
        has_record = "Resumen por jornada" in visible or "Weekly summary" in visible
        if has_record and RECORD_LL_BAD[lang] in visible.lower():
            errors.append(f"{rel}: log loss labeled as model and market")
        if has_record and RECORD_LL_NEED[lang] not in visible:
            errors.append(f"{rel}: model-alone log loss label missing")
        if has_record and HISTORY_MARKET_NEED[lang] not in visible:
            errors.append(f"{rel}: saved-line market note missing")
    for page in sorted(out.rglob("*.html")):
        rel = page.relative_to(out)
        if not _is_week_page(rel):
            continue
        visible = _strip_tags(page.read_text(encoding="utf-8"))
        lang = _lang_of(rel)
        if SOURCE_ID.search(visible):
            errors.append(
                f"{rel.as_posix()}: internal source id in visible text ({SOURCE_ID.search(visible).group(0)})"
            )
        if WEEK_MARKET_NEED[lang] not in visible:
            errors.append(f"{rel.as_posix()}: pre-game consensus note missing")
    return errors


def check_not_found(out: Path) -> list[str]:
    """Root bilingual 404: both languages, home links, no script, and no /en/404.html."""
    errors = []
    if (out / "en" / "404.html").exists():
        errors.append("en/404.html: English 404 must not be generated")
    path = out / NOT_FOUND_PAGE
    if not path.exists():
        return errors + ["404.html: root 404 missing"]
    text = path.read_text(encoding="utf-8")
    if re.search(r"<script\b|\.js\b", text, re.I):
        errors.append("404.html: script tag or script reference")
    if "Página no encontrada" not in text or "Page not found" not in text:
        errors.append("404.html: both languages must be on the page")
    if not re.search(r'href="/"(?=[>\s])', text) or 'href="/en/"' not in text:
        errors.append("404.html: links to / and /en/ are required")
    if EM_DASH in text:
        errors.append("404.html: em dash")
    visible = _strip_tags(text)
    if BOOKS.search(visible):
        errors.append("404.html: bookmaker or exchange name")
    if SPANISH_TEAMS.search(visible):
        errors.append("404.html: Spanish team name")
    return errors


GLOSSARY_IDS = ("glossary", "spread", "epa", "log-loss", "brier", "consenso")
GAME_PAGES = re.compile(r"(?:^|/)(?:partido|en/game)/.+\.html$")
FEED_FILES = {"feed.xml": "es", "en/feed.xml": "en"}
RSS_SELF = "{http://www.w3.org/2005/Atom}link"


def check_redesign(out: Path) -> list[str]:
    """Direction A guards: glossary anchors, metric details, EPA bars, 375px CSS."""
    errors = []
    css = CSS.read_text(encoding="utf-8")
    if "IBM Plex Sans" not in css or "Paper Mono" not in css:
        errors.append("css: IBM Plex Sans and Paper Mono are required")
    if "Archivo" in css or "IBM Plex Mono" in css:
        errors.append("css: legacy Archivo or IBM Plex Mono still present")
    if "@media (max-width: 375px)" not in css:
        errors.append("css: 375px mobile guard missing")
    if "overflow-x: hidden" not in css:
        errors.append("css: overflow-x hidden missing")
    if ".epa-div" not in css or "left: 50%" not in css:
        errors.append("css: diverging EPA bars centred at 0.00 missing")
    assets = out / "assets"
    if assets.exists():
        for name in ("app.js", "theme.js"):
            if not (assets / name).exists():
                errors.append(f"assets/{name}: progressive-enhancement script missing")
        for font in (
            "fonts/ibm-plex-sans-latin-400-normal.woff2",
            "fonts/paper-mono-latin-600-normal.woff2",
        ):
            if not (assets / font).exists():
                errors.append(f"assets/{font}: self-hosted font missing")
    for rel in METHOD_PAGES:
        path = out / rel
        if not path.exists():
            errors.append(f"{rel}: method page missing")
            continue
        text = path.read_text(encoding="utf-8")
        lang = "en" if rel.startswith("en/") else "es"
        for gid in GLOSSARY_IDS:
            if f'id="{gid}"' not in text:
                errors.append(f"{rel}: glossary anchor #{gid} missing")
        need = "menor = mejor" if lang == "es" else "lower = better"
        if need not in _strip_tags(text):
            errors.append(f"{rel}: inline lower-is-better cue missing")
        how = "? Cómo leer estas métricas" if lang == "es" else "? How to read these metrics"
        if how not in text or "<details" not in text:
            errors.append(f"{rel}: metric details card missing")
    for page in sorted(out.rglob("*.html")):
        rel = page.relative_to(out).as_posix()
        text = page.read_text(encoding="utf-8")
        if _is_week_page(page.relative_to(out)):
            lang = _lang_of(page.relative_to(out))
            how = "? Cómo leer estas métricas" if lang == "es" else "? How to read these metrics"
            if 'class="read-metrics"' not in text or how not in text:
                errors.append(f"{rel}: metric details card missing")
            if text.count('class="read-metrics"') != 1:
                errors.append(f"{rel}: metric details card must appear once")
        if GAME_PAGES.search(rel) and 'class="mu-table"' in text and 'class="epa-div"' not in text:
            errors.append(f"{rel}: matchup card missing diverging EPA bars")
    return errors


def check_feed(out: Path) -> list[str]:
    """RSS 2.0 files exist, parse, carry items, and keep the public-copy guards."""
    errors = []
    for rel, lang in FEED_FILES.items():
        path = out / rel
        if not path.exists():
            errors.append(f"{rel}: RSS feed missing")
            continue
        text = path.read_text(encoding="utf-8")
        if EM_DASH in text:
            errors.append(f"{rel}: em dash")
        if BOOKS.search(text):
            errors.append(f"{rel}: bookmaker or exchange name ({BOOKS.search(text).group(0)})")
        if SPANISH_TEAMS.search(text):
            errors.append(f"{rel}: Spanish team name ({SPANISH_TEAMS.search(text).group(0)})")
        hit = INTERNAL_COPY.search(text)
        if hit:
            errors.append(f"{rel}: internal reference ({hit.group(0)})")
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            errors.append(f"{rel}: invalid XML ({exc})")
            continue
        if root.tag != "rss" or root.get("version") != "2.0":
            errors.append(f"{rel}: root must be RSS 2.0")
            continue
        channel = root.find("channel")
        if channel is None:
            errors.append(f"{rel}: missing channel")
            continue
        language = (channel.findtext("language") or "").strip()
        if language != lang:
            errors.append(f"{rel}: language should be {lang!r}")
        self_links = [
            el
            for el in channel.findall(RSS_SELF)
            if el.get("rel") == "self" and el.get("type") == "application/rss+xml"
        ]
        if not self_links or not (self_links[0].get("href") or "").startswith("http"):
            errors.append(f"{rel}: missing absolute atom:link rel=self")
        items = channel.findall("item")
        if not items:
            errors.append(f"{rel}: feed has no items")
            continue
        guids: list[str] = []
        weeks: list[tuple[int, int]] = []
        for item in items:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            guid = (item.findtext("guid") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if not title or not link or not guid:
                errors.append(f"{rel}: item missing title, link or guid")
            if guid:
                guids.append(guid)
            if not link.startswith("http"):
                errors.append(f"{rel}: item link is not absolute ({link})")
            try:
                parsedate_to_datetime(pub)
            except (TypeError, ValueError, IndexError):
                errors.append(f"{rel}: pubDate is not RFC 822 ({pub!r})")
            guid_key = GUID_KEY.fullmatch(guid) if guid else None
            if guid and guid_key is None:
                errors.append(f"{rel}: guid is not a season/week key ({guid})")
            elif guid_key is not None:
                weeks.append((int(guid_key.group(1)), int(guid_key.group(2))))
        if len(guids) != len(set(guids)):
            errors.append(f"{rel}: duplicate guid")
        if len(weeks) != len(set(weeks)):
            errors.append(f"{rel}: duplicate season/week")
        if weeks and weeks != sorted(weeks, reverse=True):
            errors.append(f"{rel}: items are not newest week first")
    pages = sorted(out.rglob("*.html"))
    for page in pages:
        rel = page.relative_to(out).as_posix()
        if rel == NOT_FOUND_PAGE:
            continue
        html = page.read_text(encoding="utf-8")
        lang = _lang_of(page.relative_to(out))
        match = re.search(
            r'<link rel="alternate" type="application/rss\+xml" title="[^"]*" href="([^"]+)"',
            html,
        )
        if not match:
            errors.append(f"{rel}: missing RSS autodiscovery link")
            continue
        href = match.group(1)
        want = "/en/feed.xml" if lang == "en" else "/feed.xml"
        if not href.endswith(want) or (lang == "es" and href.endswith("/en/feed.xml")):
            errors.append(f"{rel}: RSS autodiscovery does not point at {want.lstrip('/')}")
    return errors


def check_internal_copy(out: Path) -> list[str]:
    """Reject repository paths on public pages. Verify is excluded on purpose."""
    errors = []
    for page in sorted(out.rglob("*.html")):
        rel = page.relative_to(out).as_posix()
        if rel in VERIFY_PAGES:
            continue
        hit = INTERNAL_COPY.search(page.read_text(encoding="utf-8"))
        if hit:
            errors.append(f"{rel}: internal reference ({hit.group(0)})")
    return errors


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site/_build"
    errors = (
        check_contrast()
        + check_css_rules()
        + check_team_colors()
        + check_output(out)
        + check_parity(out)
        + check_playoffs(out)
        + check_data_truth(out)
        + check_not_found(out)
        + check_internal_copy(out)
        + check_redesign(out)
        + check_feed(out)
    )
    for e in errors:
        print("FAIL:", e)
    if not errors:
        print("check_site: contrast and output are correct")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
