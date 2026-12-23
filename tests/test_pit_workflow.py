"""Workflow contract for the isolated `pit` job in weekly.yml.

PyYAML is not a project dependency, so the file is split into job and step
blocks by indentation, which is stable for this workflow's formatting.
"""

import re
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "weekly.yml"
TEXT = WF.read_text()


def _jobs() -> dict[str, str]:
    body = TEXT.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([A-Za-z0-9_-]+):\n", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def _steps(job: str) -> list[str]:
    return re.split(r"^      - ", job.split("    steps:\n", 1)[1], flags=re.M)[1:]


JOBS = _jobs()
PREDICT = JOBS["predict"]
PIT = JOBS["pit"]


def _step(job: str, needle: str) -> str:
    matches = [s for s in _steps(job) if needle in s]
    assert len(matches) == 1, needle
    return matches[0]


def test_predict_unchanged():
    assert list(JOBS)[:2] == ["predict", "pit"]
    for banned in ("pit-capture", "pit/", "data/pit_raw", "pit_raw"):
        assert banned not in PREDICT
    steps = _steps(PREDICT)
    commit = next(i for i, s in enumerate(steps) if "Commit predictions and results" in s)
    assert "git add predictions results reports/odds" in steps[commit]
    assert "Attest finalized manifest" in steps[commit + 1]
    assert not any(s.startswith("name: ") and "pit" in s.splitlines()[0].lower() for s in steps)


def test_pit_job_structure():
    assert re.search(r"^    needs: predict$", PIT, re.M)
    assert re.search(r"^    if: github\.ref == 'refs/heads/main'$", PIT, re.M)
    assert re.search(r"^    timeout-minutes: 15$", PIT, re.M)
    checkout = _steps(PIT)[0]
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in checkout
    assert "ref: main" in checkout
    assert "persist-credentials: true" in checkout


def test_capture_fail_soft_and_timeout():
    step = _step(PIT, "pit-capture")
    assert "run: uv run ensemblitz pit-capture --fail-soft" in step
    assert re.search(r"timeout-minutes: 5\b", step)


def test_raw_upload_fail_soft():
    step = _step(PIT, "actions/upload-artifact@")
    assert re.search(r"^        continue-on-error: true$", step, re.M)
    assert "path: data/pit_raw/" in step
    assert "retention-days: 90" in step
    assert "if-no-files-found: ignore" in step


def test_commit_staging_and_push_safety():
    run = _step(PIT, "git commit")
    assert run.count("git add") == 1 and "git add pit/\n" in run
    assert "data/pit_raw" not in run
    assert "git diff --cached --quiet" in run
    assert "[skip ci]" in run
    assert run.index("git diff --cached --quiet") < run.index("git commit")
    assert run.index("git commit") < run.index("git rebase origin/main")
    seq = "git fetch origin main && git rebase origin/main"
    assert run.count(seq) == 2
    assert run.count("git push") == 2
    assert "if ! git push" in run


def test_no_new_secrets():
    assert "secrets." not in PIT
    assert "ODDS_API_KEY" not in PIT
    assert "THE_ODDS_API_KEY" not in PIT
    assert "ensemblitz odds" not in PIT


def test_fail_soft_summary_step_reports_failures():
    steps = _steps(PIT)
    cap_i = next(i for i, s in enumerate(steps) if "pit-capture" in s)
    sum_i = next(i for i, s in enumerate(steps) if "GITHUB_STEP_SUMMARY" in s)
    commit_i = next(i for i, s in enumerate(steps) if "git commit" in s)
    assert cap_i < sum_i < commit_i
    step = steps[sum_i]
    assert "format_failure_summary" in step
    assert "format_failure_warnings" in step
    assert "execution_log.jsonl" in step
    assert "unresolved_execution_log.jsonl" in step
