"""CI gate: the ensemble and the model-only stack must not get worse than the committed baseline.

Usage:
  python scripts/check_baseline.py                 # fast: re-stack the cached component predictions
  python scripts/check_baseline.py --ref origin/main   # compare against main's baseline (PRs)
  python scripts/check_baseline.py --full          # recompute components from nflverse data

The fast mode re-runs the strict walk-forward stacking from ``reports/baseline_components.parquet``
(a few seconds, no network) and fails if log loss or Brier of ``ens`` or ``model_only`` worsen
by more than the tolerance stored in the baseline. ``--full`` also regenerates Elo, Kalman and
LightGBM from the data in ``data/`` (run ``ensemblitz update`` first), so it catches changes in
features and models; the weekly workflow ``baseline-full.yml`` runs it.

If you changed the models on purpose, rerun ``ensemblitz baseline --full``, commit the new
baseline files and explain the change in the PR. When ``--ref`` is given the comparison is made
against the baseline on that ref, so regenerating the baseline cannot hide a regression.

``--full --write-pbp-manifest`` is the adoption path: it hashes the closed seasons, recomputes
components, runs diagnostics and the gate, and writes the candidate cache and manifest only
when every check passes. A failed diagnostic or gate leaves the previous bytes untouched.
Exit 1 on failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REL = "reports/baseline_2018_2025.json"
KEYS = ("model_only", "ens")
MANIFEST_REL = "reports/pbp_closed_hashes.json"
COMPONENT_TOL = 1e-3
CACHE_REL = "reports/baseline_components.parquet"
EXPECTED_COMPONENT_ROWS = 2761
EXPECTED_SCORED_GAMES = 2133
EXPECTED_SCORED_SHA256 = "6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144"
HARD_PARITY_PREFIXES = ("market_", "elo_", "kf_")
REVISION_MSG = "Upstream nflverse EPA revision detected (closed-season PBP hash mismatch)"
SCHEMA_CHANGE_MSG = "PBP schema change detected (not an EPA revision)"
UNPINNED_MSG = (
    "no pinned closed-season PBP hashes yet: cannot tell an upstream revision from a regression"
)


def load_baseline(ref: str | None) -> tuple[dict, str]:
    if ref:
        p = subprocess.run(
            ["git", "show", f"{ref}:{REL}"], cwd=ROOT, capture_output=True, text=True, check=False
        )
        if p.returncode == 0:
            return json.loads(p.stdout), f"{ref}:{REL}"
        print(f"aviso: {REL} no existe en {ref}; se usa el baseline del árbol de trabajo")
    return json.loads((ROOT / REL).read_text()), REL


def component_columns(cache: pd.DataFrame) -> list[str]:
    return [c for c in cache.columns if c.endswith(("_prob", "_margin"))]


def column_diffs(cache: pd.DataFrame, fresh: pd.DataFrame) -> tuple[list[dict], int]:
    """Per-column drift between cached and recomputed components, joined on ``game_id``.

    Returns one record per component column (``column``, ``n_diff``, ``n_total``, ``max_abs``,
    ``game_id``, ``cached``, ``fresh`` of the worst cell) and the number of matched games.
    A cell differs when its absolute difference exceeds ``COMPONENT_TOL``; NaN on one side only
    counts as a difference.
    """
    m = cache.merge(fresh, on="game_id", suffixes=("_c", "_f"))
    rows = []
    for c in component_columns(cache):
        a = m[f"{c}_c"].to_numpy(float)
        b = m[f"{c}_f"].to_numpy(float)
        d = np.abs(a - b)
        d[np.isnan(a) != np.isnan(b)] = np.inf
        d = np.where(np.isnan(d), 0.0, d)
        rec = {
            "column": c,
            "n_diff": int((d > COMPONENT_TOL).sum()),
            "n_total": len(m),
            "max_abs": float(d.max()) if len(d) else 0.0,
            "game_id": None,
            "cached": None,
            "fresh": None,
        }
        if len(d):
            i = int(np.argmax(d))
            rec.update(game_id=str(m["game_id"].iloc[i]), cached=float(a[i]), fresh=float(b[i]))
        rows.append(rec)
    return rows, len(m)


def format_column_diffs(rows: list[dict]) -> list[str]:
    out = [f"{'column':<14}{'differ':>16}{'max |diff|':>13}  worst cell (game_id, cached, fresh)"]
    for r in rows:
        drift = r["n_diff"] > 0
        cell = f"{r['game_id']}  cached={r['cached']:.6f}  fresh={r['fresh']:.6f}" if drift else "-"
        out.append(
            f"{r['column']:<14}{r['n_diff']:>7}/{r['n_total']:<8}{r['max_abs']:>13.2e}  {cell}"
        )
    moved = [r["column"] for r in rows if r["n_diff"] > 0]
    same = [r["column"] for r in rows if r["n_diff"] == 0]
    out.append(f"identical columns: {', '.join(same) or 'none'}")
    out.append(f"drifted columns: {', '.join(moved) or 'none'}")
    return out


PBP_HASH_COLS = (
    "game_id",
    "play_id",
    "season",
    "week",
    "season_type",
    "posteam",
    "defteam",
    "epa",
    "success",
    "pass",
    "rush",
    "qb_dropback",
    "qb_kneel",
    "qb_spike",
    "special",
    "play_type",
    "drive",
    "sack",
)


def schema_hash(pbp: pd.DataFrame) -> str:
    """16-char SHA-256 prefix of the actual frame schema (sorted name + dtype pairs)."""
    payload = "\n".join(
        f"{c}\t{t}" for c, t in sorted((str(c), str(t)) for c, t in pbp.dtypes.items())
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def season_pbp_hash(pbp: pd.DataFrame) -> str:
    """SHA-256 of one season's play-by-play, independent of row order and file layout.

    Canonical form: keep the columns of ``PBP_HASH_COLS`` that exist (in that order), sort rows
    by ``game_id`` then ``play_id``, hash every cell with ``pandas.util.hash_pandas_object``
    (index excluded) and digest the resulting uint64 stream plus the column list. ``epa`` is
    included, so an upstream EPA revision changes the hash.
    """
    cols = [c for c in PBP_HASH_COLS if c in pbp.columns]
    keys = [c for c in ("game_id", "play_id") if c in cols]
    d = pbp[cols].sort_values(keys, kind="stable").reset_index(drop=True)
    h = pd.util.hash_pandas_object(d, index=False).to_numpy("<u8")
    return hashlib.sha256(np.ascontiguousarray(h).tobytes() + ",".join(cols).encode()).hexdigest()


def closed_seasons() -> range:
    """Seasons whose PBP feeds ratings or LightGBM folds through LAST_BACKTEST_SEASON.

    Starts at FIRST_SEASON (2015): that warm-up year updates 2016+ Elo/Kalman and enters
    the first LightGBM training fold. WARMUP_SEASON (2016) is the first scored component year.
    """
    from ensemblitz import config as C

    return range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1)


def compute_closed_hashes(raw_dir: Path, seasons) -> dict[int, dict]:
    """Hash ``pbp_<season>.parquet`` in ``raw_dir`` for each closed season present on disk."""
    out = {}
    for s in seasons:
        path = raw_dir / f"pbp_{s}.parquet"
        if not path.is_file():
            continue
        df = pd.read_parquet(path)
        out[int(s)] = {
            "season": int(s),
            "source": "nflverse_pbp",
            "schema_hash": schema_hash(df),
            "sha256": season_pbp_hash(df),
            "file_sha256": file_sha256(path),
            "file_mtime_utc": datetime.fromtimestamp(path.stat().st_mtime, UTC).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "file_size": path.stat().st_size,
            "row_count": int(len(df)),
        }
    return out


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pbp_vintage_id(hashes: dict[int, dict]) -> str:
    """Byte vintage id from ``season:file_sha256`` lines, same recipe as the e2 audit."""
    seasons = sorted(hashes)
    payload = "\n".join(f"{s}:{hashes[s]['file_sha256']}" for s in seasons)
    digest = hashlib.sha256(payload.encode()).hexdigest()[:16]
    return f"nflverse-pbp-{seasons[0]}-{seasons[-1]}-{digest}"


def library_versions() -> dict[str, str]:
    import lightgbm
    import sklearn

    return {
        "python": platform.python_version(),
        "lightgbm": lightgbm.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
    }


def git_head_sha() -> str:
    p = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return p.stdout.strip() if p.returncode == 0 else ""


def git_status_porcelain(cwd: Path | None = None) -> str:
    p = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return p.stdout if p.returncode == 0 else ""


def git_status_short(cwd: Path | None = None) -> str:
    p = subprocess.run(
        ["git", "status", "--short"],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return p.stdout if p.returncode == 0 else ""


def collect_input_provenance(raw_dir: Path, hashes: dict[int, dict]) -> dict:
    """Record every input that entered the candidate cache, not a PBP-only attribution."""
    files = {
        "schedules": raw_dir / "schedules.parquet",
        "injuries": raw_dir / "injuries.parquet",
        "kf_params": ROOT / "models/kf_params.json",
        "uv_lock": ROOT / "uv.lock",
    }
    inputs = {}
    for name, path in files.items():
        inputs[f"{name}_sha256"] = file_sha256(path) if path.is_file() else None
        if path.is_file() and path.suffix == ".parquet":
            inputs[f"{name}_rows"] = int(len(pd.read_parquet(path)))
    porcelain = git_status_porcelain()
    return {
        "pbp_vintage_id": pbp_vintage_id(hashes) if hashes else None,
        "code_commit": git_head_sha(),
        "git_working_tree_clean": porcelain == "",
        "git_status_short": git_status_short(),
        "libraries": library_versions(),
        "inputs": inputs,
    }


def build_manifest(
    hashes: dict[int, dict],
    components_sha: str,
    lock_sha: str,
    note: str,
    provenance: dict | None = None,
) -> dict:
    manifest = {
        "baseline_components_sha256": components_sha,
        "uv_lock_sha256": lock_sha,
        "note": note,
        "seasons": [hashes[s] for s in sorted(hashes)],
    }
    if provenance:
        manifest["pbp_vintage_id"] = provenance.get("pbp_vintage_id")
        manifest["code_commit"] = provenance.get("code_commit")
        manifest["git_working_tree_clean"] = provenance.get("git_working_tree_clean")
        manifest["git_status_short"] = provenance.get("git_status_short")
        manifest["libraries"] = provenance.get("libraries")
        manifest["inputs"] = provenance.get("inputs")
    return manifest


class IncompleteClosedSeasonsError(ValueError):
    """Raised when ``--write-pbp-manifest`` would overwrite the manifest with a partial pin."""

    def __init__(self, missing: list[int]):
        self.missing = [int(s) for s in missing]
        listed = ", ".join(map(str, self.missing))
        super().__init__(
            f"refusing to overwrite {MANIFEST_REL}: missing closed-season PBP files for seasons "
            f"{listed}"
        )


def write_pbp_manifest(
    path: Path,
    hashes: dict[int, dict],
    components_sha: str,
    lock_sha: str,
    note: str,
    expected_seasons,
    provenance: dict | None = None,
) -> dict:
    """Write the closed-season hash manifest, or refuse if any expected season is missing."""
    missing = [int(s) for s in expected_seasons if int(s) not in hashes]
    if missing:
        raise IncompleteClosedSeasonsError(missing)
    manifest = build_manifest(hashes, components_sha, lock_sha, note, provenance)
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def compare_hashes(
    manifest: dict, fresh: dict[int, dict]
) -> tuple[list[int], list[int], list[int]]:
    """Return (EPA/content mismatches, schema mismatches, seasons not comparable).

    A season is an EPA/content mismatch only when ``schema_hash`` matches and ``sha256``
    differs. Schema changes are reported separately and are never labelled as EPA revisions.
    """
    pinned = {r["season"]: r for r in manifest.get("seasons", [])}
    schema_changed = [
        s
        for s, r in sorted(fresh.items())
        if s in pinned and pinned[s]["schema_hash"] != r["schema_hash"]
    ]
    changed = [
        s
        for s, r in sorted(fresh.items())
        if s in pinned
        and pinned[s]["schema_hash"] == r["schema_hash"]
        and pinned[s]["sha256"] != r["sha256"]
    ]
    unchecked = sorted(set(pinned) ^ set(fresh)) if pinned else sorted(fresh)
    return changed, schema_changed, unchecked


def full_diagnostics(
    cache: pd.DataFrame, fresh: pd.DataFrame, manifest: dict | None, hashes: dict[int, dict]
) -> tuple[list[str], list[str]]:
    """Lines to print and error messages for ``--full``. Any component drift stays an error."""
    rows, n_match = column_diffs(cache, fresh)
    worst = max((r["max_abs"] for r in rows), default=0.0)
    lines = [f"recomputed components vs cache: max difference {worst:.2e}"]
    errors: list[str] = []
    pinned = bool((manifest or {}).get("seasons"))
    if not pinned:
        lines.append(UNPINNED_MSG)
    if n_match != len(cache) or worst > COMPONENT_TOL:
        lines += format_column_diffs(rows)
        if n_match != len(cache):
            lines.append(f"matched games: {n_match} of {len(cache)} in cache")
        if pinned:
            changed, schema_changed, unchecked = compare_hashes(manifest or {}, hashes)
            if schema_changed:
                lines.append(f"{SCHEMA_CHANGE_MSG}: seasons {', '.join(map(str, schema_changed))}")
            if changed:
                lines.append(f"{REVISION_MSG}: seasons {', '.join(map(str, changed))}")
            if not schema_changed and not changed:
                lines.append("closed-season PBP hashes unchanged: suspect a code regression")
            if unchecked:
                lines.append(f"seasons not compared: {', '.join(map(str, unchecked))}")
        errors.append(
            "la caché de componentes no coincide con el recálculo desde los datos; "
            "ejecuta `ensemblitz baseline --full` y revisa por qué cambió"
        )
    return lines, errors


def missing_closed_seasons(hashes: dict[int, dict], expected_seasons) -> list[int]:
    return [int(s) for s in expected_seasons if int(s) not in hashes]


def population_report(df: pd.DataFrame) -> dict:
    """Component-row, duplicate and scored-id counts for the candidate or cached frame."""
    from ensemblitz import baseline as B

    n_dup = int(df["game_id"].duplicated().sum()) if "game_id" in df.columns else 0
    needed = {"season", "week", "played", "result", "game_id"}
    if needed <= set(df.columns) and all(c in df.columns for c in ("market_prob", "elo_prob")):
        wf, _ = B.walk_forward(df)
        pop = B.population_audit(wf)
        n_scored = int(pop["n_scored"])
        scored_sha = pop["scored_game_ids_sha256"]
    else:
        n_scored = None
        scored_sha = None
    return {
        "n_rows": int(len(df)),
        "n_duplicates": n_dup,
        "n_scored": n_scored,
        "scored_game_ids_sha256": scored_sha,
        "season_min": int(df["season"].min()) if "season" in df.columns and len(df) else None,
        "season_max": int(df["season"].max()) if "season" in df.columns and len(df) else None,
    }


def population_errors(
    df: pd.DataFrame,
    expected_sha: str | None = EXPECTED_SCORED_SHA256,
    expected_rows: int | None = EXPECTED_COMPONENT_ROWS,
    expected_scored: int | None = EXPECTED_SCORED_GAMES,
) -> tuple[list[str], dict]:
    report = population_report(df)
    errors: list[str] = []
    if expected_rows is not None and report["n_rows"] != expected_rows:
        errors.append(f"component rows {report['n_rows']} != {expected_rows}")
    if report["n_duplicates"]:
        errors.append(f"duplicate game_id rows: {report['n_duplicates']}")
    if expected_scored is not None and report["n_scored"] != expected_scored:
        errors.append(f"scored games {report['n_scored']} != {expected_scored}")
    if expected_sha and report["scored_game_ids_sha256"] not in (None, expected_sha):
        errors.append(
            f"scored game_id SHA-256 {report['scored_game_ids_sha256']} != {expected_sha}"
        )
    return errors, report


def hard_parity_errors(cache: pd.DataFrame, fresh: pd.DataFrame) -> list[str]:
    """Require bit-exact market, Elo and Kalman columns between cache and recompute."""
    rows, n_match = column_diffs(cache, fresh)
    errors: list[str] = []
    if n_match != len(cache) or n_match != len(fresh):
        errors.append(f"matched games {n_match} (cache {len(cache)}, fresh {len(fresh)})")
    for r in rows:
        if r["column"].startswith(HARD_PARITY_PREFIXES) and (r["max_abs"] != 0.0 or r["n_diff"]):
            errors.append(
                f"{r['column']} is not bit-exact: n_diff={r['n_diff']} max_abs={r['max_abs']}"
            )
    return errors


def gate_tolerance_errors(gate: dict, new: dict, tol_ll: float, tol_br: float) -> list[str]:
    errors: list[str] = []
    for k in KEYS:
        for metric, tol in (("log_loss", tol_ll), ("brier", tol_br)):
            b, n = gate[k][metric], new[k][metric]
            if n - b > tol:
                errors.append(f"{k} {metric}: {n:.4f} frente a {b:.4f} (tolerancia {tol})")
    return errors


def _snapshot(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _restore(path: Path, original: bytes | None) -> None:
    if original is None:
        if path.is_file():
            path.unlink()
        return
    path.write_bytes(original)


def write_candidate_if_green(
    *,
    cache_path: Path,
    manifest_path: Path,
    candidate: pd.DataFrame,
    fresh: pd.DataFrame,
    hashes: dict[int, dict],
    expected_seasons,
    gate: dict,
    tol_ll: float,
    tol_br: float,
    note: str,
    provenance: dict | None = None,
    existing_manifest: dict | None = None,
    expected_sha: str | None = EXPECTED_SCORED_SHA256,
    expected_rows: int | None = EXPECTED_COMPONENT_ROWS,
    expected_scored: int | None = EXPECTED_SCORED_GAMES,
    save_cache=None,
    gate_metrics=None,
) -> tuple[int, list[str], list[str]]:
    """Write cache and manifest only after diagnostics, population, parity and the gate pass.

    Returns ``(exit_code, lines, errors)``. On any failure the previous cache and manifest
    bytes are left unchanged.
    """
    from ensemblitz import baseline as B

    save_cache = save_cache or B.save_cache
    gate_metrics = gate_metrics or B.gate_metrics
    lines: list[str] = []
    errors: list[str] = []

    missing = missing_closed_seasons(hashes, expected_seasons)
    if missing:
        errors.append("missing closed-season PBP files for seasons " + ", ".join(map(str, missing)))

    diag_manifest = existing_manifest
    if hashes and not (existing_manifest or {}).get("seasons"):
        diag_manifest = {"seasons": [hashes[s] for s in sorted(hashes)]}
    diag_lines, diag_errors = full_diagnostics(candidate, fresh, diag_manifest, hashes)
    lines.extend(diag_lines)
    errors.extend(diag_errors)
    errors.extend(hard_parity_errors(candidate, fresh))

    pop_errors, pop = population_errors(
        candidate,
        expected_sha=expected_sha,
        expected_rows=expected_rows,
        expected_scored=expected_scored,
    )
    lines.append(
        "population: "
        f"rows={pop['n_rows']} duplicates={pop['n_duplicates']} "
        f"scored={pop['n_scored']} sha256={pop['scored_game_ids_sha256']}"
    )
    errors.extend(pop_errors)

    new = gate_metrics(candidate)
    gate_errs = gate_tolerance_errors(gate, new, tol_ll, tol_br)
    errors.extend(gate_errs)
    lines.append(
        f"gate candidate: n_games={new['n_games']} "
        f"model_only log_loss={new['model_only']['log_loss']:.10f} "
        f"ens log_loss={new['ens']['log_loss']:.10f}"
    )

    if errors:
        lines.append("adoption checks failed: cache and manifest left unchanged")
        return 1, lines, errors

    cache_before = _snapshot(cache_path)
    manifest_before = _snapshot(manifest_path)
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        save_cache(candidate, cache_path)
        write_pbp_manifest(
            manifest_path,
            hashes,
            file_sha256(cache_path),
            file_sha256(ROOT / "uv.lock"),
            note,
            expected_seasons,
            provenance,
        )
    except Exception:
        _restore(cache_path, cache_before)
        _restore(manifest_path, manifest_before)
        raise
    lines.append(f"cache written: {cache_path}")
    lines.append(f"manifest written: {manifest_path} ({len(hashes)} seasons)")
    return 0, lines, []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="recompute components from data/")
    ap.add_argument(
        "--write-pbp-manifest", action="store_true", help="with --full: pin closed-season hashes"
    )
    ap.add_argument("--ref", default=None, help="git ref whose baseline is the reference")
    ap.add_argument("--tol-log-loss", type=float, default=None)
    ap.add_argument("--tol-brier", type=float, default=None)
    a = ap.parse_args()

    from ensemblitz import baseline as B

    base, src = load_baseline(a.ref)
    gate = base["gate"]
    tol_ll = a.tol_log_loss if a.tol_log_loss is not None else gate["tolerance_log_loss"]
    tol_br = a.tol_brier if a.tol_brier is not None else gate["tolerance_brier"]

    errors: list[str] = []
    cache_path = ROOT / CACHE_REL
    mp = ROOT / MANIFEST_REL
    if a.full:
        from ensemblitz import config as C

        if a.write_pbp_manifest and not a.ref:
            print(
                "--write-pbp-manifest requires --ref so the gate compares against origin/main",
                file=sys.stderr,
            )
            return 1
        hashes = compute_closed_hashes(C.RAW_DIR, closed_seasons())
        missing = missing_closed_seasons(hashes, closed_seasons())
        if missing:
            print(
                "missing closed-season PBP files for seasons " + ", ".join(map(str, missing)),
                file=sys.stderr,
            )
            return 1
        fresh = B.components_from_pipeline()
        manifest = json.loads(mp.read_text()) if mp.is_file() else None
        if a.write_pbp_manifest:
            # Second recompute: diagnostics compare the candidate cache with a fresh rerun.
            fresh_check = B.components_from_pipeline()
            note = (
                "Pinned 2015-2025 PBP hashes for the candidate baseline cache. "
                "Adoption is current code + environment + data vintage, not a PBP-only attribution."
            )
            provenance = collect_input_provenance(C.RAW_DIR, hashes)
            code, lines, write_errors = write_candidate_if_green(
                cache_path=cache_path,
                manifest_path=mp,
                candidate=fresh,
                fresh=fresh_check,
                hashes=hashes,
                expected_seasons=closed_seasons(),
                gate=gate,
                tol_ll=tol_ll,
                tol_br=tol_br,
                note=note,
                provenance=provenance,
                existing_manifest=manifest,
                expected_sha=base.get("population", {}).get(
                    "scored_game_ids_sha256", EXPECTED_SCORED_SHA256
                ),
            )
            print("\n".join(lines))
            if code:
                print("\nBARRERA DE BASELINE: FALLA", file=sys.stderr)
                for e in write_errors:
                    print(f"  - {e}", file=sys.stderr)
                return 1
            cache = B.load_cache()
            new = B.gate_metrics(cache)
        else:
            cache = B.load_cache()
            lines, full_errors = full_diagnostics(cache, fresh, manifest, hashes)
            errors.extend(full_errors)
            errors.extend(hard_parity_errors(cache, fresh))
            pop_errors, pop = population_errors(
                cache,
                expected_sha=base.get("population", {}).get(
                    "scored_game_ids_sha256", EXPECTED_SCORED_SHA256
                ),
            )
            print("\n".join(lines))
            print(
                "population: "
                f"rows={pop['n_rows']} duplicates={pop['n_duplicates']} "
                f"scored={pop['n_scored']} sha256={pop['scored_game_ids_sha256']}"
            )
            print(f"closed seasons hashed: {', '.join(map(str, sorted(hashes)))}")
            errors.extend(pop_errors)
            new = B.gate_metrics(fresh)
    else:
        cache = B.load_cache()
        new = B.gate_metrics(cache)

    print(f"referencia: {src}  ({gate['n_games']} partidos; ahora {new['n_games']})")
    print(f"{'fuente':<11}{'métrica':<10}{'base':>9}{'ahora':>9}{'delta':>9}{'tope':>8}")
    for k in KEYS:
        for metric, tol in (("log_loss", tol_ll), ("brier", tol_br)):
            b, n = gate[k][metric], new[k][metric]
            bad = n - b > tol
            print(
                f"{k:<11}{metric:<10}{b:9.4f}{n:9.4f}{n - b:+9.4f}{tol:8.4f}{'  FALLA' if bad else ''}"
            )
            if bad:
                errors.append(f"{k} {metric}: {n:.4f} frente a {b:.4f} (tolerancia {tol})")
    mk = new["market"]["log_loss"] - gate["market"]["log_loss"]
    if abs(mk) > 1e-4:
        print(
            f"aviso: el log loss del mercado cambió {mk:+.5f}: datos o caché distintos del baseline"
        )
    if new["n_games"] != gate["n_games"]:
        print("aviso: el número de partidos evaluados cambió respecto al baseline")

    if errors:
        print("\nBARRERA DE BASELINE: FALLA", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("\nbarrera de baseline: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
