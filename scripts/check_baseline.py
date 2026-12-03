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
Exit 1 on failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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
    from ensemblitz import config as C

    return range(C.WARMUP_SEASON, C.LAST_BACKTEST_SEASON + 1)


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
            "file_mtime_utc": datetime.fromtimestamp(path.stat().st_mtime, UTC).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "file_size": path.stat().st_size,
            "row_count": int(len(df)),
        }
    return out


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(hashes: dict[int, dict], components_sha: str, lock_sha: str, note: str) -> dict:
    return {
        "baseline_components_sha256": components_sha,
        "uv_lock_sha256": lock_sha,
        "note": note,
        "seasons": [hashes[s] for s in sorted(hashes)],
    }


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
) -> dict:
    """Write the closed-season hash manifest, or refuse if any expected season is missing."""
    missing = [int(s) for s in expected_seasons if int(s) not in hashes]
    if missing:
        raise IncompleteClosedSeasonsError(missing)
    manifest = build_manifest(hashes, components_sha, lock_sha, note)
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
    cache = B.load_cache()
    if a.full:
        from ensemblitz import config as C

        fresh = B.components_from_pipeline()
        mp = ROOT / MANIFEST_REL
        manifest = json.loads(mp.read_text()) if mp.is_file() else None
        hashes = compute_closed_hashes(C.RAW_DIR, closed_seasons())
        if a.write_pbp_manifest:
            note = "pinned from the local data/raw cache; verify it matches the cache vintage"
            try:
                manifest = write_pbp_manifest(
                    mp,
                    hashes,
                    file_sha256(ROOT / "reports/baseline_components.parquet"),
                    file_sha256(ROOT / "uv.lock"),
                    note,
                    closed_seasons(),
                )
            except IncompleteClosedSeasonsError as e:
                print(str(e), file=sys.stderr)
                return 1
            print(f"manifest written: {MANIFEST_REL} ({len(hashes)} seasons)")
        lines, full_errors = full_diagnostics(cache, fresh, manifest, hashes)
        errors.extend(full_errors)
        print("\n".join(lines))
        new = B.gate_metrics(fresh)
    else:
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
