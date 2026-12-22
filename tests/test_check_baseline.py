"""Offline tests for the --full diagnostics of scripts/check_baseline.py (synthetic data only)."""

import importlib.util
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_baseline", ROOT / "scripts/check_baseline.py")
CB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CB)


def _cache() -> pd.DataFrame:
    n = 6
    rng = np.random.default_rng(1)
    return pd.DataFrame(
        {
            "game_id": [f"g{i}" for i in range(n)],
            "market_prob": rng.uniform(0.3, 0.7, n),
            "market_margin": rng.normal(0, 5, n),
            "elo_prob": rng.uniform(0.3, 0.7, n),
            "kf_margin": rng.normal(0, 5, n),
            "lgbm_margin": rng.normal(0, 5, n),
        }
    )


def _pbp(seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = 40
    return pd.DataFrame(
        {
            "game_id": [f"g{i // 10}" for i in range(n)],
            "play_id": np.arange(n),
            "season": 2020,
            "epa": rng.normal(0, 1, n),
            "posteam": ["A", "B"] * (n // 2),
            "ignored": rng.normal(size=n),
        }
    )


def _entry(pbp: pd.DataFrame, season: int = 2020) -> dict:
    return {
        "season": season,
        "source": "nflverse_pbp",
        "schema_hash": CB.schema_hash(pbp),
        "sha256": CB.season_pbp_hash(pbp),
        "file_mtime_utc": "2026-12-03T00:00:00Z",
        "file_size": 1,
        "row_count": len(pbp),
    }


def test_column_summary_and_worst_cell():
    cache = _cache()
    fresh = cache.copy()
    fresh.loc[2, "lgbm_margin"] += 0.5
    fresh.loc[4, "lgbm_margin"] -= 2.0
    rows, n = CB.column_diffs(cache, fresh)
    by = {r["column"]: r for r in rows}
    assert n == 6
    assert by["lgbm_margin"]["n_diff"] == 2
    assert by["lgbm_margin"]["game_id"] == "g4"
    assert abs(by["lgbm_margin"]["max_abs"] - 2.0) < 1e-12
    assert by["lgbm_margin"]["cached"] == cache.loc[4, "lgbm_margin"]
    assert by["lgbm_margin"]["fresh"] == fresh.loc[4, "lgbm_margin"]
    for c in ("market_prob", "market_margin", "elo_prob", "kf_margin"):
        assert by[c]["n_diff"] == 0
    text = "\n".join(CB.format_column_diffs(rows))
    assert "identical columns: market_prob, market_margin, elo_prob, kf_margin" in text
    assert "drifted columns: lgbm_margin" in text
    assert "g4" in text and "2/6" in text.replace(" ", "")


def test_hash_deterministic_order_independent_and_epa_sensitive():
    p = _pbp()
    h = CB.season_pbp_hash(p)
    assert h == CB.season_pbp_hash(p.sample(frac=1, random_state=3).reset_index(drop=True))
    assert h == CB.season_pbp_hash(p.drop(columns="ignored"))
    q = p.copy()
    q.loc[7, "epa"] += 0.01
    assert h != CB.season_pbp_hash(q)


def test_schema_hash_tracks_actual_columns_and_dtypes():
    p = _pbp()
    h = CB.schema_hash(p)
    assert h == CB.schema_hash(p.copy())
    added = p.copy()
    added["new_col"] = 1
    assert CB.schema_hash(added) != h
    recast = p.copy()
    recast["play_id"] = recast["play_id"].astype("float64")
    assert CB.schema_hash(recast) != h
    # The content hash ignores extra columns, so schema_hash is what detects them.
    assert CB.season_pbp_hash(added) == CB.season_pbp_hash(p)


def test_manifest_schema_and_compute(tmp_path):
    src = _pbp()
    src.to_parquet(tmp_path / "pbp_2020.parquet", index=False)
    hashes = CB.compute_closed_hashes(tmp_path, range(2019, 2022))
    assert list(hashes) == [2020]
    man = CB.build_manifest(hashes, "a" * 64, "b" * 64, "note")
    assert {"baseline_components_sha256", "uv_lock_sha256", "note", "seasons"} <= set(man)
    entry = man["seasons"][0]
    assert set(entry) == {
        "season",
        "source",
        "schema_hash",
        "sha256",
        "file_sha256",
        "file_mtime_utc",
        "file_size",
        "row_count",
    }
    assert entry["file_sha256"] == CB.file_sha256(tmp_path / "pbp_2020.parquet")
    assert "retrieved_at_utc" not in entry
    loaded = pd.read_parquet(tmp_path / "pbp_2020.parquet")
    assert entry["schema_hash"] == CB.schema_hash(loaded)
    mtime = datetime.fromtimestamp((tmp_path / "pbp_2020.parquet").stat().st_mtime, UTC).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    assert entry["file_mtime_utc"] == mtime
    assert entry["source"] == "nflverse_pbp"
    committed = json.loads((ROOT / CB.MANIFEST_REL).read_text())
    assert {"baseline_components_sha256", "uv_lock_sha256", "note", "seasons"} <= set(committed)
    assert [row["season"] for row in committed["seasons"]] == list(range(2015, 2026))
    for row in committed["seasons"]:
        assert {"schema_hash", "sha256", "file_sha256", "row_count", "file_size"} <= set(row)
    assert committed["pbp_vintage_id"].startswith("nflverse-pbp-2015-2025-")
    assert "retrieved_at_utc" not in json.dumps(committed)


def test_hash_mismatch_reports_upstream_revision_and_still_fails():
    cache = _cache()
    fresh = cache.copy()
    fresh.loc[1, "lgbm_margin"] += 1.0
    p = _pbp()
    revised = p.copy()
    revised.loc[3, "epa"] += 0.1
    manifest = {"seasons": [_entry(p)]}
    lines, errors = CB.full_diagnostics(cache, fresh, manifest, {2020: _entry(revised)})
    assert CB.REVISION_MSG in "\n".join(lines)
    assert CB.SCHEMA_CHANGE_MSG not in "\n".join(lines)
    assert errors

    lines, errors = CB.full_diagnostics(cache, fresh, manifest, {2020: _entry(p)})
    assert CB.REVISION_MSG not in "\n".join(lines)
    assert "suspect a code regression" in "\n".join(lines)
    assert errors

    lines, errors = CB.full_diagnostics(cache, fresh, None, {})
    assert "no pinned closed-season PBP hashes" in "\n".join(lines)
    assert CB.REVISION_MSG not in "\n".join(lines)
    assert errors


def test_empty_manifest_reports_unpinned_hashes_without_epa_false_positive():
    cache = _cache()
    fresh = cache.copy()
    fresh.loc[1, "lgbm_margin"] += 1.0
    lines, errors = CB.full_diagnostics(cache, fresh, {"seasons": []}, {})
    text = "\n".join(lines)
    assert "no pinned closed-season PBP hashes" in text
    assert CB.REVISION_MSG not in text
    assert errors

    lines, errors = CB.full_diagnostics(cache, cache.copy(), {"seasons": []}, {})
    text = "\n".join(lines)
    assert "no pinned closed-season PBP hashes" in text
    assert CB.REVISION_MSG not in text
    assert errors == []


def test_full_diagnostics_distinguishes_schema_change_from_epa_revision():
    cache = _cache()
    fresh = cache.copy()
    fresh.loc[1, "lgbm_margin"] += 1.0
    p = _pbp()
    schema_changed = p.copy()
    schema_changed["extra"] = 0.0
    manifest = {"seasons": [_entry(p)]}
    lines, errors = CB.full_diagnostics(cache, fresh, manifest, {2020: _entry(schema_changed)})
    text = "\n".join(lines)
    assert CB.SCHEMA_CHANGE_MSG in text
    assert CB.REVISION_MSG not in text
    assert errors

    recast = p.copy()
    recast["play_id"] = recast["play_id"].astype("float64")
    lines, errors = CB.full_diagnostics(cache, fresh, manifest, {2020: _entry(recast)})
    text = "\n".join(lines)
    assert CB.SCHEMA_CHANGE_MSG in text
    assert CB.REVISION_MSG not in text
    assert errors


def test_write_pbp_manifest_refuses_partial_closed_seasons(tmp_path):
    _pbp().to_parquet(tmp_path / "pbp_2020.parquet", index=False)
    hashes = CB.compute_closed_hashes(tmp_path, range(2019, 2022))
    dest = tmp_path / "pbp_closed_hashes.json"
    before = '{"seasons": [{"season": 2019}]}\n'
    dest.write_text(before)
    with pytest.raises(CB.IncompleteClosedSeasonsError) as excinfo:
        CB.write_pbp_manifest(dest, hashes, "a" * 64, "b" * 64, "note", range(2019, 2022))
    assert excinfo.value.missing == [2019, 2021]
    assert "refusing to overwrite" in str(excinfo.value)
    assert "2019" in str(excinfo.value) and "2021" in str(excinfo.value)
    assert dest.read_text() == before


def test_write_pbp_manifest_succeeds_when_all_expected_seasons_are_present(tmp_path):
    for s in (2019, 2020, 2021):
        _pbp().assign(season=s).to_parquet(tmp_path / f"pbp_{s}.parquet", index=False)
    hashes = CB.compute_closed_hashes(tmp_path, range(2019, 2022))
    dest = tmp_path / "pbp_closed_hashes.json"
    man = CB.write_pbp_manifest(dest, hashes, "a" * 64, "b" * 64, "note", range(2019, 2022))
    assert [r["season"] for r in man["seasons"]] == [2019, 2020, 2021]
    written = json.loads(dest.read_text())
    assert written == man
    assert "file_mtime_utc" in written["seasons"][0]
    assert "file_sha256" in written["seasons"][0]
    assert "retrieved_at_utc" not in written["seasons"][0]


def _gate(ll: float = 0.63, br: float = 0.22) -> dict:
    block = {"log_loss": ll, "brier": br, "accuracy": 0.65}
    return {
        "tolerance_log_loss": 0.0015,
        "tolerance_brier": 0.0007,
        "n_games": 6,
        "model_only": dict(block),
        "ens": dict(block),
        "market": dict(block),
    }


def _save_bytes(df: pd.DataFrame, path: Path) -> None:
    path.write_bytes(b"candidate-cache:" + str(len(df)).encode())


def test_closed_seasons_include_2015_warmup():
    closed = list(CB.closed_seasons())
    assert closed[0] == 2015
    assert closed[-1] == 2025
    assert closed == list(range(2015, 2026))


def test_failing_diagnostic_leaves_cache_and_manifest_untouched(tmp_path):
    cache_path = tmp_path / "baseline_components.parquet"
    manifest_path = tmp_path / "pbp_closed_hashes.json"
    cache_path.write_bytes(b"original-cache-bytes")
    manifest_path.write_text('{"seasons": [], "note": "original"}\n')
    cache_before = cache_path.read_bytes()
    manifest_before = manifest_path.read_bytes()

    candidate = _cache()
    fresh = candidate.copy()
    fresh.loc[1, "lgbm_margin"] += 1.0
    pbp = _pbp()
    hashes = {2020: _entry(pbp)}
    hashes[2020]["file_sha256"] = "c" * 64

    code, lines, errors = CB.write_candidate_if_green(
        cache_path=cache_path,
        manifest_path=manifest_path,
        candidate=candidate,
        fresh=fresh,
        hashes=hashes,
        expected_seasons=[2020],
        gate=_gate(),
        tol_ll=0.0015,
        tol_br=0.0007,
        note="note",
        expected_sha=None,
        expected_rows=len(candidate),
        expected_scored=None,
        save_cache=_save_bytes,
        gate_metrics=lambda df: _gate(),
    )
    assert code == 1
    assert errors
    assert "left unchanged" in "\n".join(lines)
    assert cache_path.read_bytes() == cache_before
    assert manifest_path.read_bytes() == manifest_before


def test_failing_gate_leaves_cache_and_manifest_untouched(tmp_path):
    cache_path = tmp_path / "baseline_components.parquet"
    manifest_path = tmp_path / "pbp_closed_hashes.json"
    cache_path.write_bytes(b"original-cache-bytes")
    manifest_path.write_text('{"seasons": [], "note": "original"}\n')
    cache_before = cache_path.read_bytes()
    manifest_before = manifest_path.read_bytes()

    candidate = _cache()
    pbp = _pbp()
    hashes = {2020: _entry(pbp)}
    hashes[2020]["file_sha256"] = "c" * 64

    def worse(_df):
        g = _gate()
        g["model_only"]["log_loss"] = 0.63 + 0.002
        return g

    code, lines, errors = CB.write_candidate_if_green(
        cache_path=cache_path,
        manifest_path=manifest_path,
        candidate=candidate,
        fresh=candidate.copy(),
        hashes=hashes,
        expected_seasons=[2020],
        gate=_gate(),
        tol_ll=0.0015,
        tol_br=0.0007,
        note="note",
        expected_sha=None,
        expected_rows=len(candidate),
        expected_scored=None,
        save_cache=_save_bytes,
        gate_metrics=worse,
    )
    assert code == 1
    assert any("model_only log_loss" in e for e in errors)
    assert "left unchanged" in "\n".join(lines)
    assert cache_path.read_bytes() == cache_before
    assert manifest_path.read_bytes() == manifest_before


def test_green_adoption_writes_cache_and_manifest(tmp_path):
    cache_path = tmp_path / "baseline_components.parquet"
    manifest_path = tmp_path / "pbp_closed_hashes.json"
    cache_path.write_bytes(b"original-cache-bytes")
    manifest_path.write_text('{"seasons": [], "note": "original"}\n')

    candidate = _cache()
    pbp = _pbp()
    hashes = {2020: _entry(pbp)}
    hashes[2020]["file_sha256"] = "c" * 64
    provenance = {
        "pbp_vintage_id": "nflverse-pbp-2020-2020-deadbeefdeadbeef",
        "code_commit": "abc",
        "libraries": {"python": "3.12.0"},
        "inputs": {"uv_lock_sha256": "d" * 64},
    }
    code, lines, errors = CB.write_candidate_if_green(
        cache_path=cache_path,
        manifest_path=manifest_path,
        candidate=candidate,
        fresh=candidate.copy(),
        hashes=hashes,
        expected_seasons=[2020],
        gate=_gate(),
        tol_ll=0.0015,
        tol_br=0.0007,
        note="adopted",
        provenance=provenance,
        expected_sha=None,
        expected_rows=len(candidate),
        expected_scored=None,
        save_cache=_save_bytes,
        gate_metrics=lambda df: _gate(),
    )
    assert code == 0
    assert errors == []
    assert cache_path.read_bytes() != b"original-cache-bytes"
    written = json.loads(manifest_path.read_text())
    assert written["note"] == "adopted"
    assert written["pbp_vintage_id"] == provenance["pbp_vintage_id"]
    assert written["seasons"][0]["season"] == 2020
    assert written["baseline_components_sha256"] == CB.file_sha256(cache_path)


def _init_git_repo(path: Path) -> None:
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=path,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"], cwd=path, check=True, capture_output=True
    )
    (path / "README").write_text("clean\n")
    subprocess.run(["git", "add", "README"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=path, check=True, capture_output=True)


def test_collect_input_provenance_reports_clean_and_dirty_working_tree(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)
    monkeypatch.setattr(CB, "ROOT", repo)

    clean = CB.collect_input_provenance(repo, {})
    assert clean["git_working_tree_clean"] is True
    assert clean["git_status_short"] == ""
    assert CB.git_status_porcelain(repo) == ""

    (repo / "dirt.txt").write_text("dirty\n")
    dirty = CB.collect_input_provenance(repo, {})
    assert dirty["git_working_tree_clean"] is False
    assert "dirt.txt" in dirty["git_status_short"]
    assert "dirt.txt" in CB.git_status_porcelain(repo)


def test_identical_components_pass_even_if_hash_differs():
    cache = _cache()
    p = _pbp()
    revised = p.assign(epa=p["epa"] + 1)
    lines, errors = CB.full_diagnostics(
        cache, cache.copy(), {"seasons": [_entry(p)]}, {2020: _entry(revised)}
    )
    assert errors == []
    assert CB.REVISION_MSG not in "\n".join(lines)
    assert CB.SCHEMA_CHANGE_MSG not in "\n".join(lines)
