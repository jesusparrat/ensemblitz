"""Guards CSS grid-template-areas rows against unequal token counts."""

from __future__ import annotations

import re
from pathlib import Path

CSS_PATH = Path(__file__).resolve().parents[1] / "src/ensemblitz/site/static/style.css"

_AREAS_RE = re.compile(r"grid-template-areas:\s*([^;]+);")
_ROW_RE = re.compile(r'"([^"]*)"')


def _area_declarations(css: str) -> list[tuple[int, list[str]]]:
    declarations: list[tuple[int, list[str]]] = []
    for match in _AREAS_RE.finditer(css):
        line = css[: match.start()].count("\n") + 1
        rows = _ROW_RE.findall(match.group(1))
        declarations.append((line, rows))
    return declarations


def test_grid_template_areas_rows_have_equal_token_counts() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")
    declarations = _area_declarations(css)
    assert declarations, "expected at least one grid-template-areas declaration"
    for line, rows in declarations:
        counts = [len(row.split()) for row in rows]
        assert counts, f"empty grid-template-areas at line {line}"
        assert len(set(counts)) == 1, (
            f"grid-template-areas at line {line} has unequal row token counts {counts}: {rows}"
        )


def test_parser_flags_unequal_row_token_counts() -> None:
    css = (
        '.game { grid-template-areas: "t m p x mg tt" '
        '". why why why why why" ". bd bd bd bd bd bd" '
        '". ctx ctx ctx ctx ctx"; }'
    )
    _line, rows = _area_declarations(css)[0]
    counts = [len(row.split()) for row in rows]
    assert counts == [6, 6, 7, 6]
    assert len(set(counts)) != 1


def test_season_projection_css_uses_only_tokens_and_no_pills() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")
    block = css[css.index("/* season projections and playoff leverage */") :]
    assert "#" not in re.sub(r"/\*.*?\*/", "", block, flags=re.S), "use :root tokens, not hex"
    assert "border-radius" not in block and "animation" not in block
    assert "grid-template-areas" not in block
