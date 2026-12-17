"""pit-capture CLI: fail-soft semantics, forward-only exit code and isolation from production."""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from ensemblitz.cli import app
from ensemblitz.pit import capture, fetch
from test_pit_fixtures import (
    NOW,
    FakeFetchers,
    no_network,  # noqa: F401
)

pytestmark = pytest.mark.usefixtures("no_network")

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


@pytest.fixture
def wire(monkeypatch):
    def install(fakes: FakeFetchers) -> FakeFetchers:
        monkeypatch.setattr(fetch, "default_fetchers", lambda: fakes.build())
        monkeypatch.setattr(capture, "utc_now", lambda: NOW)
        return fakes

    return install


def run(tmp_path, *args):
    return runner.invoke(
        app,
        ["pit-capture", "--season", "2026", "--week", "14", "--out", str(tmp_path / "pit"),
         "--raw-dir", str(tmp_path / "raw"), *args],
    )  # fmt: skip


def files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def capture_files(root: Path) -> list[str]:
    return [name for name in files(root) if not name.endswith("execution_log.jsonl")]


def test_successful_run_writes_all_three_sources(tmp_path, wire):
    wire(FakeFetchers())
    res = run(tmp_path)
    assert res.exit_code == 0, res.output
    assert len(capture_files(tmp_path / "pit")) == 3
    assert (tmp_path / "pit" / "2026" / "execution_log.jsonl").is_file()
    again = run(tmp_path)
    assert again.exit_code == 0
    assert "unchanged" in again.output
    assert len(capture_files(tmp_path / "pit")) == 3


def test_fail_soft_upstream_error_warns_skips_that_source_and_exits_zero(tmp_path, wire):
    wire(FakeFetchers(injuries=TimeoutError("nflverse timed out")))
    res = run(tmp_path, "--fail-soft")
    assert res.exit_code == 0, res.output
    assert "WARNING pit: injury failed" in res.output
    assert "nflverse timed out" in res.output
    written = files(tmp_path / "pit")
    assert not any("/injury/" in f for f in written)
    assert any("/weather/" in f for f in written) and any("/starting_qb/" in f for f in written)


def test_without_fail_soft_the_same_error_exits_non_zero(tmp_path, wire):
    wire(FakeFetchers(injuries=TimeoutError("nflverse timed out")))
    res = run(tmp_path)
    assert res.exit_code == 1
    assert "WARNING pit: injury failed" in res.output
    assert not any("/injury/" in f for f in files(tmp_path / "pit"))


def _injury_log(root: Path) -> dict:
    path = root / "pit" / "2026" / "execution_log.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return next(row for row in rows if row["source"] == "injury")


def test_cli_records_fail_soft_on_the_failed_log_line(tmp_path, wire):
    wire(FakeFetchers(injuries=TimeoutError("nflverse timed out")))
    soft = run(tmp_path / "soft", "--fail-soft")
    assert soft.exit_code == 0, soft.output
    soft_row = _injury_log(tmp_path / "soft")
    assert soft_row["status"] == "failed"
    assert soft_row["fail_soft"] is True
    assert "nflverse timed out" in soft_row["error"]

    hard = run(tmp_path / "hard")
    assert hard.exit_code == 1, hard.output
    hard_row = _injury_log(tmp_path / "hard")
    assert hard_row["status"] == "failed"
    assert hard_row["fail_soft"] is False
    assert "nflverse timed out" in hard_row["error"]


def test_weather_failure_writes_no_partial_weather_output(tmp_path, wire):
    calls = {"n": 0}

    class Flaky(FakeFetchers):
        def build(self, **kw):
            f = super().build(**kw)

            def weather(lat, lon, ko):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise ConnectionError("open-meteo unreachable")
                return f.weather(lat, lon, ko)

            return fetch.Fetchers(f.schedule, f.injuries, f.depth_charts, weather)

    wire(Flaky())
    res = run(tmp_path, "--fail-soft")
    assert res.exit_code == 0
    assert "WARNING pit: weather failed" in res.output
    assert not any("/weather/" in f for f in files(tmp_path / "pit"))
    raw_texts = [p.read_text() for p in (tmp_path / "raw").rglob("*.json")]
    assert raw_texts and not any('"hourly"' in t for t in raw_texts)


def test_fail_soft_schedule_failure_writes_nothing_and_exits_zero(tmp_path, wire):
    wire(FakeFetchers(schedule=ConnectionError("no route")))
    res = run(tmp_path, "--fail-soft")
    assert res.exit_code == 0
    assert "WARNING pit: schedule failed" in res.output
    assert files(tmp_path / "pit") == ["2026/execution_log.jsonl"]
    assert not (tmp_path / "raw").exists()
    assert run(tmp_path).exit_code == 1


def run_infer_week(tmp_path, *args):
    return runner.invoke(
        app,
        [
            "pit-capture",
            "--season",
            "2026",
            "--out",
            str(tmp_path / "pit"),
            "--raw-dir",
            str(tmp_path / "raw"),
            *args,
        ],
    )


def _unresolved_rows(root: Path) -> list[dict]:
    path = root / "pit" / "unresolved_execution_log.jsonl"
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    return [json.loads(line) for line in text.splitlines()]


def test_infer_week_failure_without_week_flag_logs_once_and_exits_zero_with_fail_soft(
    tmp_path, wire
):
    wire(FakeFetchers(schedule=ConnectionError("no route")))
    res = run_infer_week(tmp_path, "--fail-soft")
    assert res.exit_code == 0, res.output
    assert "WARNING pit: schedule failed" in res.output
    rows = _unresolved_rows(tmp_path)
    assert len(rows) == 1
    row = rows[0]
    assert row["week"] is None
    assert row["source"] == "infer_week"
    assert row["status"] == "failed"
    assert row["fail_soft"] is True
    assert "ConnectionError: no route" in row["error"]
    assert files(tmp_path / "pit") == ["unresolved_execution_log.jsonl"]
    assert not (tmp_path / "raw").exists()


def test_infer_week_failure_without_week_flag_exits_non_zero_without_fail_soft(tmp_path, wire):
    wire(FakeFetchers(schedule=ConnectionError("no route")))
    res = run_infer_week(tmp_path)
    assert res.exit_code == 1
    rows = _unresolved_rows(tmp_path)
    assert len(rows) == 1
    assert rows[0]["week"] is None
    assert rows[0]["source"] == "infer_week"
    assert rows[0]["fail_soft"] is False


def test_infer_week_failure_log_write_error_exits_non_zero_even_with_fail_soft(
    tmp_path, wire, monkeypatch
):
    wire(FakeFetchers(schedule=ConnectionError("no route")))

    def boom(_path, _record):
        raise OSError("disk full")

    monkeypatch.setattr(capture, "append_execution_log", boom)
    res = run_infer_week(tmp_path, "--fail-soft")
    assert res.exit_code == 1
    assert not (tmp_path / "pit" / "unresolved_execution_log.jsonl").exists()


def test_unresolved_execution_log_is_append_only_across_infer_week_failures(tmp_path, wire):
    wire(FakeFetchers(schedule=ConnectionError("no route")))
    assert run_infer_week(tmp_path, "--fail-soft").exit_code == 0
    log = tmp_path / "pit" / "unresolved_execution_log.jsonl"
    first = log.read_bytes()
    assert run_infer_week(tmp_path, "--fail-soft").exit_code == 0
    second = log.read_bytes()
    assert second.startswith(first)
    assert len(_unresolved_rows(tmp_path)) == 2


def test_forward_only_violation_is_an_error_even_with_fail_soft(tmp_path, wire):
    fakes = wire(FakeFetchers())
    res = runner.invoke(
        app,
        ["pit-capture", "--season", "2026", "--week", "13", "--out", str(tmp_path), "--fail-soft"],
    )
    assert res.exit_code == 2
    assert "never backfilled" in res.output
    assert fakes.calls == {}
    old = runner.invoke(
        app, ["pit-capture", "--season", "2025", "--week", "5", "--out", str(tmp_path)]
    )
    assert old.exit_code == 2


def test_inferred_week_before_week_14_is_a_clean_no_op(tmp_path, wire, monkeypatch):
    wire(FakeFetchers())
    monkeypatch.setattr(capture, "utc_now", lambda: NOW.replace(month=11, day=20))
    res = runner.invoke(
        app,
        [
            "pit-capture",
            "--season",
            "2026",
            "--out",
            str(tmp_path / "pit"),
            "--raw-dir",
            str(tmp_path / "raw"),
        ],
    )
    assert res.exit_code == 0
    assert "nothing to capture" in res.output
    assert not (tmp_path / "pit").exists()


def test_inferred_week_is_the_first_with_a_game_before_kickoff(tmp_path, wire):
    wire(FakeFetchers())
    res = runner.invoke(
        app,
        [
            "pit-capture",
            "--season",
            "2026",
            "--out",
            str(tmp_path / "pit"),
            "--raw-dir",
            str(tmp_path / "raw"),
        ],
    )
    assert res.exit_code == 0, res.output
    names = files(tmp_path / "pit")
    assert any(name.endswith("execution_log.jsonl") for name in names)
    assert all("/week14/" in name for name in names if not name.endswith("execution_log.jsonl"))


def snapshot(*roots: str) -> dict[str, str]:
    out = {}
    for r in roots:
        base = ROOT / r
        for p in sorted(base.rglob("*")):
            if p.is_file():
                out[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_pit_run_never_touches_predictions_manifest_or_reports(tmp_path, wire):
    wire(FakeFetchers())
    before = snapshot("predictions", "reports", "results")
    assert "predictions/MANIFEST.json" in before
    assert run(tmp_path).exit_code == 0
    assert run(tmp_path, "--fail-soft").exit_code == 0
    assert snapshot("predictions", "reports", "results") == before
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "predictions", "reports", "results"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert status.stdout == ""


def test_pit_writes_only_inside_the_two_requested_directories(tmp_path, wire):
    wire(FakeFetchers())
    run(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["pit", "raw"]


def test_package_is_not_wired_into_production_and_never_uses_the_odds_api():
    forbidden = {"predict", "models", "ensemble", "site", "explain", "grade", "ledger", "contract",
                 "contract_io", "odds", "pipeline"}  # fmt: skip
    for path in (ROOT / "src" / "ensemblitz" / "pit").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.ImportFrom) and node.module:
                mods = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
            elif isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            for mod in mods:
                parts = mod.split(".")
                if parts[0] == "ensemblitz" and len(parts) > 1:
                    assert parts[1] not in forbidden, f"{path.name} imports {mod}"
        text = path.read_text().lower()
        assert "the-odds-api" not in text and "odds_api" not in text
    for other in ("predict.py", "pipeline.py", "ledger.py", "contract.py"):
        assert "ensemblitz.pit" not in (ROOT / "src" / "ensemblitz" / other).read_text()
    build = (ROOT / "src" / "ensemblitz" / "site" / "build.py").read_text()
    assert "ensemblitz.pit" not in build


def test_raw_directory_is_git_ignored_and_pit_dir_is_tracked():
    ignored = subprocess.run(
        ["git", "check-ignore", "-v", "data/pit_raw/"], cwd=ROOT, capture_output=True, text=True
    )
    assert ignored.returncode == 0 and "/data/" in ignored.stdout
    pit_gitkeep = subprocess.run(
        ["git", "check-ignore", "-q", "pit/.gitkeep"], cwd=ROOT, capture_output=True
    )
    assert pit_gitkeep.returncode == 1
