"""Offline tests for the --full diagnostics of scripts/check_baseline.py (synthetic data only)."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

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
        "schema_hash": CB.hash_schema(),
        "sha256": CB.season_pbp_hash(pbp),
        "retrieved_at_utc": "2026-12-03T00:00:00Z",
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


def test_manifest_schema_and_compute(tmp_path):
    _pbp().to_parquet(tmp_path / "pbp_2020.parquet", index=False)
    hashes = CB.compute_closed_hashes(tmp_path, range(2019, 2022))
    assert list(hashes) == [2020]
    man = CB.build_manifest(hashes, "a" * 64, "b" * 64, "note")
    assert {"baseline_components_sha256", "uv_lock_sha256", "note", "seasons"} <= set(man)
    assert set(man["seasons"][0]) == {
        "season",
        "source",
        "schema_hash",
        "sha256",
        "retrieved_at_utc",
        "file_size",
        "row_count",
    }
    assert man["seasons"][0]["source"] == "nflverse_pbp"
    committed = json.loads((ROOT / CB.MANIFEST_REL).read_text())
    assert {"baseline_components_sha256", "uv_lock_sha256", "note", "seasons"} <= set(committed)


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
    assert errors

    lines, errors = CB.full_diagnostics(cache, fresh, manifest, {2020: _entry(p)})
    assert CB.REVISION_MSG not in "\n".join(lines)
    assert "suspect a code regression" in "\n".join(lines)
    assert errors

    lines, errors = CB.full_diagnostics(cache, fresh, None, {})
    assert "no PBP hashes pinned" in "\n".join(lines)
    assert errors


def test_identical_components_pass_even_if_hash_differs():
    cache = _cache()
    p = _pbp()
    revised = p.assign(epa=p["epa"] + 1)
    lines, errors = CB.full_diagnostics(
        cache, cache.copy(), {"seasons": [_entry(p)]}, {2020: _entry(revised)}
    )
    assert errors == []
    assert CB.REVISION_MSG not in "\n".join(lines)
