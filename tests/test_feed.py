"""Offline tests for the static RSS 2.0 feeds."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

from ensemblitz import feed
from ensemblitz.site import build as B
from ensemblitz.site.strings import STRINGS
from test_site import _game, _repo

ATOM = {"atom": feed.ATOM_NS}


def _write_week(root: Path, week: int, generated: str, n_games: int = 2) -> None:
    games = [
        _game(f"2026_{week:02d}_IND_HOU", "HOU", "IND", f"2099-11-{week:02d}T01:15:00Z"),
        _game(f"2026_{week:02d}_ARI_KC", "KC", "ARI", f"2099-11-{week:02d}T18:00:00Z"),
    ][:n_games]
    for game in games:
        game["week"] = week
    dest = root / "predictions" / "2026"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / f"week{week:02d}.json").write_text(
        json.dumps({"season": 2026, "week": week, "generated_at": generated, "games": games}),
        encoding="utf-8",
    )


def _write_results(root: Path, week: int, hits: list[int | None]) -> None:
    dest = root / "results" / "2026"
    dest.mkdir(parents=True, exist_ok=True)
    rows = []
    teams = [("HOU", "IND"), ("KC", "ARI")]
    for i, ok in enumerate(hits):
        home, away = teams[i]
        rows.append(
            {
                "game_id": f"2026_{week:02d}_{away}_{home}",
                "season": 2026,
                "week": week,
                "home_team": home,
                "away_team": away,
                "headline_correct": ok,
                "ensemble_correct": ok,
                "result": 3.0 if ok is not None else 0.0,
            }
        )
    (dest / f"week{week}.json").write_text(json.dumps(rows), encoding="utf-8")


def _parse(text: str) -> ET.Element:
    root = ET.fromstring(text)
    assert root.tag == "rss"
    assert root.get("version") == "2.0"
    return root


def test_xml_text_escapes_markup() -> None:
    assert feed.xml_text("A & B <C> \"D\" 'E'") == "A &amp; B &lt;C&gt; &quot;D&quot; &apos;E&apos;"


def test_rfc822_uses_stored_utc_not_the_clock() -> None:
    assert feed.rfc822("2026-11-17T20:00:00Z") == "Tue, 17 Nov 2026 20:00:00 GMT"
    source = Path(feed.__file__).read_text(encoding="utf-8")
    assert "datetime.now" not in source


def test_feed_parses_orders_newest_first_and_uses_absolute_links(tmp_path: Path) -> None:
    _write_week(tmp_path, 11, "2026-11-17T20:00:00Z")
    _write_week(tmp_path, 12, "2026-11-24T18:26:45Z")
    xml = feed.render_feed(tmp_path, "https://example.org/nfl", "es")
    root = _parse(xml)
    channel = root.find("channel")
    assert channel is not None
    assert channel.findtext("language") == "es"
    self_link = channel.find("atom:link", ATOM)
    assert self_link is not None
    assert self_link.get("rel") == "self"
    assert self_link.get("href") == "https://example.org/nfl/feed.xml"
    items = channel.findall("item")
    assert [item.findtext("guid") for item in items] == [
        "ensemblitz:2026:week:12:es",
        "ensemblitz:2026:week:11:es",
    ]
    assert items[0].findtext("link") == "https://example.org/nfl/jornada/12.html"
    assert items[1].findtext("link") == "https://example.org/nfl/jornada/11.html"
    assert items[0].findtext("title") == "Jornada 12 (2026): 2 partidos"
    parsedate_to_datetime(items[0].findtext("pubDate") or "")
    assert items[0].findtext("pubDate") == "Tue, 24 Nov 2026 18:26:45 GMT"
    assert channel.findtext("lastBuildDate") == items[0].findtext("pubDate")


def test_english_feed_and_graded_summary(tmp_path: Path) -> None:
    _write_week(tmp_path, 11, "2026-11-17T20:00:00Z")
    _write_results(tmp_path, 11, [1, 0])
    xml = feed.render_feed(tmp_path, "https://example.org/nfl", "en")
    item = _parse(xml).find("channel/item")
    assert item is not None
    assert item.findtext("title") == "Week 11 (2026): 1 of 2 correct"
    assert "1 of 2" in (item.findtext("description") or "")
    assert item.findtext("link") == "https://example.org/nfl/en/week/11.html"
    self_link = _parse(xml).find("channel/atom:link", ATOM)
    assert self_link is not None
    assert self_link.get("href") == "https://example.org/nfl/en/feed.xml"


def test_partial_week_names_played_count(tmp_path: Path) -> None:
    _write_week(tmp_path, 11, "2026-11-17T20:00:00Z")
    _write_results(tmp_path, 11, [1])
    item = _parse(feed.render_feed(tmp_path, "https://example.org/nfl", "es")).find("channel/item")
    assert item is not None
    assert item.findtext("title") == "Jornada 11 (2026): 1 de 2 partidos jugados"


def test_tied_game_is_played_and_not_counted_as_missing(tmp_path: Path) -> None:
    _write_week(tmp_path, 11, "2026-11-17T20:00:00Z")
    _write_results(tmp_path, 11, [1, None])
    item = _parse(feed.render_feed(tmp_path, "https://example.org/nfl", "es")).find("channel/item")
    assert item is not None
    assert item.findtext("title") == "Jornada 11 (2026): aciertos 1 de 1 decididos"
    assert "empates: 1" in (item.findtext("description") or "")
    assert "jugados" in (item.findtext("description") or "")


def test_render_is_deterministic_and_escapes_channel_copy(tmp_path: Path, monkeypatch) -> None:
    _write_week(tmp_path, 11, "2026-11-17T20:00:00Z")
    first = feed.render_feed(tmp_path, "https://example.org/nfl", "es")
    second = feed.render_feed(tmp_path, "https://example.org/nfl", "es")
    assert first == second
    monkeypatch.setitem(STRINGS["es"], "feed.title", 'A & B <C> "D"')
    escaped = feed.render_feed(tmp_path, "https://example.org/nfl", "es")
    parsed = _parse(escaped)
    assert parsed.findtext("channel/title") == 'A & B <C> "D"'
    assert "&amp;" in escaped
    assert "<C>" not in escaped


def test_site_build_writes_feeds_and_autodiscovery(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    out = B.build_site(root=root, out=tmp_path / "out", base_url="https://example.org/nfl")
    es = (out / "feed.xml").read_text(encoding="utf-8")
    en = (out / "en" / "feed.xml").read_text(encoding="utf-8")
    assert _parse(es).find("channel/item") is not None
    assert _parse(en).find("channel/item") is not None
    home = (out / "index.html").read_text(encoding="utf-8")
    home_en = (out / "en" / "index.html").read_text(encoding="utf-8")
    week = (out / "jornada" / "11.html").read_text(encoding="utf-8")
    assert (
        '<link rel="alternate" type="application/rss+xml" title="ensemblitz: pronósticos NFL" '
        'href="https://example.org/nfl/feed.xml">'
    ) in home
    assert 'href="https://example.org/nfl/feed.xml"' in week
    assert (
        '<link rel="alternate" type="application/rss+xml" title="ensemblitz: NFL predictions" '
        'href="https://example.org/nfl/en/feed.xml">'
    ) in home_en
    rebuilt = B.build_site(root=root, out=tmp_path / "out2", base_url="https://example.org/nfl")
    assert (rebuilt / "feed.xml").read_bytes() == (out / "feed.xml").read_bytes()
    assert (rebuilt / "en" / "feed.xml").read_bytes() == (out / "en" / "feed.xml").read_bytes()


def test_check_feed_requires_files_xml_and_items(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_site", Path(__file__).resolve().parents[1] / "scripts" / "check_site.py"
    )
    check_site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_site)
    assert any("missing" in e for e in check_site.check_feed(tmp_path))
    (tmp_path / "feed.xml").write_text("<rss>", encoding="utf-8")
    (tmp_path / "en").mkdir()
    (tmp_path / "en" / "feed.xml").write_text("<rss>", encoding="utf-8")
    assert any("invalid XML" in e for e in check_site.check_feed(tmp_path))


def _rss(items: str, lang: str = "es") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">'
        "<channel>"
        f"<language>{lang}</language>"
        '<atom:link rel="self" type="application/rss+xml" href="https://example.org/nfl/feed.xml"/>'
        f"{items}"
        "</channel></rss>"
    )


def _item(guid: str, week: int) -> str:
    return (
        "<item>"
        f"<title>Jornada {week}</title>"
        f"<link>https://example.org/nfl/jornada/{week}.html</link>"
        f'<guid isPermaLink="false">{guid}</guid>'
        "<pubDate>Tue, 17 Nov 2026 20:00:00 GMT</pubDate>"
        "</item>"
    )


def test_check_feed_rejects_duplicate_guid_and_season_week(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_site", Path(__file__).resolve().parents[1] / "scripts" / "check_site.py"
    )
    check_site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_site)
    (tmp_path / "en").mkdir()
    dup_guid = _item("ensemblitz:2026:week:12:es", 12) + _item("ensemblitz:2026:week:12:es", 11)
    (tmp_path / "feed.xml").write_text(_rss(dup_guid), encoding="utf-8")
    (tmp_path / "en" / "feed.xml").write_text(
        _rss(_item("ensemblitz:2026:week:12:en", 12), lang="en").replace(
            "https://example.org/nfl/feed.xml", "https://example.org/nfl/en/feed.xml"
        ),
        encoding="utf-8",
    )
    errs = " ".join(check_site.check_feed(tmp_path))
    assert "duplicate guid" in errs
    assert "duplicate season/week" in errs
    same_week = _item("ensemblitz:2026:week:12:es", 12) + _item("ensemblitz:2026:week:12:alt", 12)
    (tmp_path / "feed.xml").write_text(_rss(same_week), encoding="utf-8")
    errs = " ".join(check_site.check_feed(tmp_path))
    assert "duplicate season/week" in errs
    assert "duplicate guid" not in errs


def test_check_feed_rejects_malformed_guid_without_week(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_site", Path(__file__).resolve().parents[1] / "scripts" / "check_site.py"
    )
    check_site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_site)
    (tmp_path / "en").mkdir()
    malformed = "ensemblitz:2026:jornada:12:es"
    (tmp_path / "feed.xml").write_text(_rss(_item(malformed, 12)), encoding="utf-8")
    (tmp_path / "en" / "feed.xml").write_text(
        _rss(_item("ensemblitz:2026:week:12:en", 12), lang="en").replace(
            "https://example.org/nfl/feed.xml", "https://example.org/nfl/en/feed.xml"
        ),
        encoding="utf-8",
    )
    errs = check_site.check_feed(tmp_path)
    joined = " ".join(errs)
    assert "guid is not a season/week key" in joined
    assert malformed in joined
    assert "duplicate guid" not in joined
