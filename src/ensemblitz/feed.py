"""Static RSS 2.0 feeds built from published weekly snapshots and graded results.

Spanish lives at ``feed.xml``; English lives at ``en/feed.xml``. Dates come from
frozen publication timestamps, never from the clock of the build.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
from xml.sax.saxutils import quoteattr

from ensemblitz import contract_io
from ensemblitz import ledger as L

ATOM_NS = "http://www.w3.org/2005/Atom"
FEED_REL = {"es": "feed.xml", "en": "en/feed.xml"}
WEEK_REL = {"es": "jornada/{week}.html", "en": "en/week/{week}.html"}
HOME_REL = {"es": "", "en": "en/"}


@dataclass(frozen=True)
class WeekEntry:
    season: int
    week: int
    n_games: int
    published_utc: str
    n_played: int
    n_graded: int
    n_correct: int


def xml_text(value: str) -> str:
    """Escape XML text, including quotes, so a title can sit in an attribute too."""
    return xml_escape(value, {'"': "&quot;", "'": "&apos;"})


def rfc822(stamp: str) -> str:
    """RFC 822 date in GMT from a stored UTC timestamp."""
    parsed = L.parse_utc(stamp).astimezone(UTC)
    return format_datetime(parsed, usegmt=True)


def abs_url(base_url: str, dest: str) -> str:
    clean = dest.lstrip("/")
    if not clean:
        return f"{base_url.rstrip('/')}/"
    return f"{base_url.rstrip('/')}/{clean}"


def feed_self_url(base_url: str, lang: str) -> str:
    return abs_url(base_url, FEED_REL[lang])


def week_page_url(base_url: str, lang: str, week: int) -> str:
    return abs_url(base_url, WEEK_REL[lang].format(week=week))


def _week_published_utc(root: Path, season: int, week: int, fallback: str) -> str:
    """Earliest snapshot publication strictly before the week's first kickoff."""
    rows: list[tuple[str, str]] = []
    kicks: list[str] = []
    for art in L.artifacts_for_week(season, week, root):
        published = L.publication_time_utc(art, root)
        if not published:
            continue
        loaded = contract_io.load_week(art.path)
        for game in loaded.doc.get("games") or []:
            kick = game.get("kickoff_utc")
            if kick:
                kicks.append(kick)
                rows.append((published, kick))
    if not rows or not kicks:
        return fallback
    first_kick = min(kicks, key=L.parse_utc)
    before = [pub for pub, kick in rows if L.parse_utc(pub) < L.parse_utc(first_kick)]
    if not before:
        return fallback
    return min(before, key=L.parse_utc)


def _graded_counts(root: Path) -> dict[tuple[int, int], tuple[int, int, int]]:
    """``(n_played, n_graded, n_correct)`` per ``(season, week)`` from ``results/``.

    A finished game with no winner is played and not graded: ``headline_correct`` is
    stored as ``null`` on a tie, so it must not look like a game still waiting.
    """
    out: dict[tuple[int, int], tuple[int, int, int]] = {}
    results = root / "results"
    if not results.exists():
        return out
    for path in sorted(results.glob("*/week*.json")):
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            continue
        played = 0
        graded = 0
        correct = 0
        season = week = None
        for row in rows:
            if row.get("season") is None or row.get("week") is None:
                continue
            season, week = int(row["season"]), int(row["week"])
            if row.get("result") is None:
                continue
            played += 1
            ok = row.get("headline_correct", row.get("ensemble_correct"))
            if ok is None:
                continue
            graded += 1
            correct += int(bool(ok))
        if season is not None and week is not None and played:
            out[(season, week)] = (played, graded, correct)
    return out


def collect_weeks(root: Path) -> list[WeekEntry]:
    """Published weeks, newest first. One item per ``(season, week)``."""
    graded = _graded_counts(root)
    entries: list[WeekEntry] = []
    for art in L.iter_latest(root):
        loaded = contract_io.load_week(art.path)
        doc = loaded.doc
        season, week = int(doc["season"]), int(doc["week"])
        games = doc.get("games") or []
        fallback = doc.get("generated_at_utc") or doc.get("generated_at") or art.generated_at_utc
        published = _week_published_utc(root, season, week, fallback)
        n_played, n_graded, n_correct = graded.get((season, week), (0, 0, 0))
        entries.append(
            WeekEntry(
                season=season,
                week=week,
                n_games=len(games),
                published_utc=published,
                n_played=n_played,
                n_graded=n_graded,
                n_correct=n_correct,
            )
        )
    entries.sort(key=lambda item: (item.season, item.week), reverse=True)
    return entries


def _strings(lang: str) -> dict[str, str]:
    from ensemblitz.site.strings import STRINGS

    return STRINGS[lang]


def _item_copy(lang: str, entry: WeekEntry) -> tuple[str, str]:
    strings = _strings(lang)
    fields = {
        "week": entry.week,
        "season": entry.season,
        "n": entry.n_games,
        "ok": entry.n_correct,
        "played": entry.n_played,
        "graded": entry.n_graded,
        "ties": entry.n_played - entry.n_graded,
    }
    if entry.n_played == 0:
        title = strings["feed.item_title"].format(**fields)
        description = strings["feed.item_desc"].format(**fields)
    elif entry.n_played < entry.n_games:
        title = strings["feed.item_title_partial"].format(**fields)
        description = strings["feed.item_desc_partial"].format(**fields)
    elif entry.n_graded < entry.n_played:
        title = strings["feed.item_title_tied"].format(**fields)
        description = strings["feed.item_desc_tied"].format(**fields)
    else:
        title = strings["feed.item_title_graded"].format(**fields)
        description = strings["feed.item_desc_graded"].format(**fields)
    return title, description


def render_feed(root: Path, base_url: str, lang: str) -> str:
    """RSS 2.0 document for one language. Same inputs always produce the same bytes."""
    if lang not in FEED_REL:
        raise ValueError(f"unsupported feed language: {lang!r}")
    strings = _strings(lang)
    weeks = collect_weeks(root)
    self_url = feed_self_url(base_url, lang)
    home = abs_url(base_url, HOME_REL[lang])
    last = max((w.published_utc for w in weeks), key=L.parse_utc) if weeks else None
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<rss version="2.0" xmlns:atom="{ATOM_NS}">',
        "  <channel>",
        f"    <title>{xml_text(strings['feed.title'])}</title>",
        f"    <link>{xml_text(home)}</link>",
        f"    <description>{xml_text(strings['feed.description'])}</description>",
        f"    <language>{xml_text(lang)}</language>",
        f'    <atom:link href={quoteattr(self_url)} rel="self" type="application/rss+xml"/>',
    ]
    if last:
        stamp = rfc822(last)
        lines.append(f"    <lastBuildDate>{xml_text(stamp)}</lastBuildDate>")
        lines.append(f"    <pubDate>{xml_text(stamp)}</pubDate>")
    for entry in weeks:
        title, description = _item_copy(lang, entry)
        link = week_page_url(base_url, lang, entry.week)
        guid = f"ensemblitz:{entry.season}:week:{entry.week}:{lang}"
        lines.extend(
            [
                "    <item>",
                f"      <title>{xml_text(title)}</title>",
                f"      <link>{xml_text(link)}</link>",
                f"      <description>{xml_text(description)}</description>",
                f"      <pubDate>{xml_text(rfc822(entry.published_utc))}</pubDate>",
                f'      <guid isPermaLink="false">{xml_text(guid)}</guid>',
                "    </item>",
            ]
        )
    lines.extend(["  </channel>", "</rss>", ""])
    return "\n".join(lines)


def write_feeds(root: Path, out: Path, base_url: str) -> None:
    """Write the Spanish and English RSS files into a built site."""
    for lang, rel in FEED_REL.items():
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_feed(root, base_url, lang), encoding="utf-8")
