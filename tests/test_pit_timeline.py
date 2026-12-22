"""Offline tests for the game-page PIT timeline (starting_qb and weather only)."""

from __future__ import annotations

import json
from pathlib import Path

from ensemblitz.site import pit_timeline as PIT
from ensemblitz.site.build import build_site
from test_site import _repo

SHA = "a" * 64


def _envelope(game_id: str, record_type: str, captured: str, payload: dict, week: int = 11) -> dict:
    return {
        "schema_version": "pit.v1",
        "record_type": record_type,
        "source": "nflverse:depth_charts"
        if record_type == "starting_qb"
        else "open-meteo:forecast",
        "published_at_utc": None,
        "captured_at_utc": captured,
        "season": 2026,
        "week": week,
        "game_id": game_id,
        "kickoff_utc": "2099-11-20T01:15:00Z",
        "cutoff_utc": "2099-11-20T01:15:00Z",
        "raw_sha256": SHA,
        "payload": payload,
    }


def _qb(team: str, name: str, order: int = 1) -> dict:
    return {
        "team": team,
        "gsis_id": "00-0012345",
        "player_or_unit": name,
        "position": "QB",
        "starter_status": "projected" if order == 1 else "unknown",
        "depth_chart_order": order,
    }


def _wx(temp: float, wind: float, roof: str = "outdoors") -> dict:
    return {
        "stadium_or_location": "NRG Stadium",
        "observation_type": "forecast",
        "valid_at_utc": "2099-11-20T01:00:00Z",
        "fields": {
            "temperature": temp,
            "wind_speed": wind,
            "wind_gusts": wind + 4,
            "precipitation_probability": 20.0,
            "precipitation": 0.0,
            "roof": roof,
            "surface": "grass",
        },
        "units": {
            "temperature": "F",
            "wind_speed": "mph",
            "wind_gusts": "mph",
            "precipitation_probability": "%",
            "precipitation": "mm",
        },
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def _stamp_name(captured: str) -> str:
    return captured.replace("-", "").replace(":", "")


def test_zero_snapshots_leave_the_game_page_blank(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    out = build_site(root=root, out=tmp_path / "out")
    html = (out / "partido" / "2026_11_IND_HOU.html").read_text(encoding="utf-8")
    assert "Capturas previas al saque" not in html
    assert "Capturado el" not in html
    assert PIT.game_timeline({}, 2026, 11, "2026_11_IND_HOU", "HOU", "IND") is None


def test_single_snapshot_shows_captured_at_in_both_languages(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    gid = "2026_11_IND_HOU"
    captured = "2026-11-18T20:00:00Z"
    folder = root / "pit" / "2026" / "week11"
    _write_jsonl(
        folder / "starting_qb" / f"{_stamp_name(captured)}.jsonl",
        [
            _envelope(gid, "starting_qb", captured, _qb("IND", "Anthony Richardson")),
            _envelope(gid, "starting_qb", captured, _qb("HOU", "C.J. Stroud")),
            _envelope(gid, "starting_qb", captured, _qb("HOU", "Davis Mills", order=2)),
        ],
    )
    _write_jsonl(
        folder / "weather" / f"{_stamp_name(captured)}.jsonl",
        [_envelope(gid, "weather", captured, _wx(50.0, 6.0))],
    )
    index = PIT.load_index(root)
    tl = PIT.game_timeline(index, 2026, 11, gid, "HOU", "IND")
    assert tl is not None and tl["mode"] == "single"
    out = build_site(root=root, out=tmp_path / "out")
    es = (out / "partido" / f"{gid}.html").read_text(encoding="utf-8")
    en = (out / "en" / "game" / f"{gid}.html").read_text(encoding="utf-8")
    assert "Capturas previas al saque" in es
    assert "Capturado el" in es
    assert "Madrid" in es
    assert "C.J. Stroud" in es and "Anthony Richardson" in es
    assert "10 °C" in es or "10\u202f°C" in es
    assert "Captures before kickoff" in en
    assert "Captured at" in en
    assert " ET" in en
    assert "Changed since" not in en
    assert '<details class="pit-timeline">' not in es
    for html in (es, en):
        assert 'href="https://open-meteo.com/"' in html
        assert 'href="https://creativecommons.org/licenses/by/4.0/"' in html
        assert "creativecommons.org/licenses/by/4.0/?" not in html
    assert "°C, km/h" in es and "°C, km/h" in en


def test_qb_and_weather_movement_renders_a_timeline(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    gid = "2026_11_IND_HOU"
    t1, t2 = "2026-11-18T12:00:00Z", "2026-11-19T18:30:00Z"
    folder = root / "pit" / "2026" / "week11"
    _write_jsonl(
        folder / "starting_qb" / f"{_stamp_name(t1)}.jsonl",
        [
            _envelope(gid, "starting_qb", t1, _qb("IND", "Anthony Richardson")),
            _envelope(gid, "starting_qb", t1, _qb("HOU", "C.J. Stroud")),
        ],
    )
    _write_jsonl(
        folder / "starting_qb" / f"{_stamp_name(t2)}.jsonl",
        [
            _envelope(gid, "starting_qb", t2, _qb("IND", "Anthony Richardson")),
            _envelope(gid, "starting_qb", t2, _qb("HOU", "Davis Mills")),
        ],
    )
    _write_jsonl(
        folder / "weather" / f"{_stamp_name(t1)}.jsonl",
        [_envelope(gid, "weather", t1, _wx(50.0, 6.0))],
    )
    _write_jsonl(
        folder / "weather" / f"{_stamp_name(t2)}.jsonl",
        [_envelope(gid, "weather", t2, _wx(41.0, 14.0))],
    )
    tl = PIT.game_timeline(PIT.load_index(root), 2026, 11, gid, "HOU", "IND")
    assert tl is not None and tl["mode"] == "movement"
    assert [c["captured_at_utc"] for c in tl["captures"]] == [t1, t2]
    assert tl["captures"][1]["qb_changed"] is True
    assert tl["captures"][1]["weather_changed"] is True
    out = build_site(root=root, out=tmp_path / "out")
    es = (out / "partido" / f"{gid}.html").read_text(encoding="utf-8")
    en = (out / "en" / "game" / f"{gid}.html").read_text(encoding="utf-8")
    assert '<details class="pit-timeline">' in es
    assert "Cambios capturados antes del saque" in es
    assert "Davis Mills" in es
    assert "cambio respecto a la captura anterior" in es
    assert "Changes captured before kickoff" in en
    assert "changed since the previous capture" in en
    assert "23" in es  # 14 mph -> 23 km/h at 0 decimals


def test_injury_captures_stay_off_the_timeline(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    gid = "2026_11_IND_HOU"
    t1, t2 = "2026-11-18T12:00:00Z", "2026-11-19T18:30:00Z"
    folder = root / "pit" / "2026" / "week11"
    injury = {
        "team": "HOU",
        "gsis_id": "00-0012345",
        "player_or_unit": "Nico Collins",
        "position": "WR",
        "injury_status": "out",
        "practice_status": "DNP",
        "depth_chart_order": 1,
    }
    later = dict(injury, injury_status="questionable", practice_status="LP")
    _write_jsonl(
        folder / "injury" / f"{_stamp_name(t1)}.jsonl",
        [_envelope(gid, "injury", t1, injury)],
    )
    _write_jsonl(
        folder / "injury" / f"{_stamp_name(t2)}.jsonl",
        [_envelope(gid, "injury", t2, later)],
    )
    assert PIT.game_timeline(PIT.load_index(root), 2026, 11, gid, "HOU", "IND") is None
    out = build_site(root=root, out=tmp_path / "out")
    html = (out / "partido" / f"{gid}.html").read_text(encoding="utf-8")
    assert "Nico Collins" not in html
    assert "Capturas previas al saque" not in html
    assert PIT.SCOPED_TYPES == ("starting_qb", "weather")


def test_qb_only_capture_omits_the_open_meteo_credit(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    gid = "2026_11_IND_HOU"
    captured = "2026-11-18T20:00:00Z"
    folder = root / "pit" / "2026" / "week11"
    _write_jsonl(
        folder / "starting_qb" / f"{_stamp_name(captured)}.jsonl",
        [
            _envelope(gid, "starting_qb", captured, _qb("IND", "Anthony Richardson")),
            _envelope(gid, "starting_qb", captured, _qb("HOU", "C.J. Stroud")),
        ],
    )
    out = build_site(root=root, out=tmp_path / "out")
    es = (out / "partido" / f"{gid}.html").read_text(encoding="utf-8")
    en = (out / "en" / "game" / f"{gid}.html").read_text(encoding="utf-8")
    assert "C.J. Stroud" in es
    assert "open-meteo.com" not in es and "open-meteo.com" not in en
    assert "creativecommons.org/licenses/by/4.0" not in es
    assert "creativecommons.org/licenses/by/4.0" not in en


def test_staggered_weather_is_not_attributed_to_a_later_qb_timestamp(tmp_path: Path) -> None:
    root = _repo(tmp_path, with_odds=False, with_backtest=False)
    gid = "2026_11_IND_HOU"
    tuesday, wednesday = "2026-11-17T18:00:00Z", "2026-11-18T18:00:00Z"
    folder = root / "pit" / "2026" / "week11"
    _write_jsonl(
        folder / "weather" / f"{_stamp_name(tuesday)}.jsonl",
        [_envelope(gid, "weather", tuesday, _wx(50.0, 6.0))],
    )
    _write_jsonl(
        folder / "starting_qb" / f"{_stamp_name(wednesday)}.jsonl",
        [
            _envelope(gid, "starting_qb", wednesday, _qb("IND", "Anthony Richardson")),
            _envelope(gid, "starting_qb", wednesday, _qb("HOU", "C.J. Stroud")),
        ],
    )
    tl = PIT.game_timeline(PIT.load_index(root), 2026, 11, gid, "HOU", "IND")
    assert tl is not None and tl["mode"] == "movement"
    assert [c["captured_at_utc"] for c in tl["captures"]] == [tuesday, wednesday]
    assert tl["captures"][0]["wrote_weather"] is True
    assert tl["captures"][0]["wrote_qb"] is False
    assert tl["captures"][0]["weather"] is not None
    assert tl["captures"][0]["qb"] is None
    assert tl["captures"][1]["wrote_qb"] is True
    assert tl["captures"][1]["wrote_weather"] is False
    assert tl["captures"][1]["qb"] is not None
    assert tl["captures"][1]["weather"] is None
    out = build_site(root=root, out=tmp_path / "out")
    es = (out / "partido" / f"{gid}.html").read_text(encoding="utf-8")
    en = (out / "en" / "game" / f"{gid}.html").read_text(encoding="utf-8")
    for html, weather_label, qb_label in (
        (es, "Tiempo previsto", "QB previsto"),
        (en, "Forecast weather", "Projected QB"),
    ):
        block = html[html.index('class="pit-timeline"') : html.index("</details>")]
        steps = block.split("<li>")
        weather_step = next(s for s in steps if weather_label in s)
        qb_step = next(s for s in steps if qb_label in s)
        assert weather_label in weather_step
        assert qb_label not in weather_step
        assert qb_label in qb_step
        assert weather_label not in qb_step
        assert "10 °C" in weather_step or "10\u202f°C" in weather_step
        assert "10 °C" not in qb_step and "10\u202f°C" not in qb_step
