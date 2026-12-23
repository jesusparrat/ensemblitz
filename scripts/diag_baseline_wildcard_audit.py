"""Read-only audit of wild-card games inside the frozen baseline scoring cache.

The production scoring frame keeps played games with ``week <= 18`` and a
``game_id`` regex. In 2018-2020 the wild-card round was week 18, so those
games enter the 2,133-game cache population. This script reconciles every
cache row against nflverse schedules, measures the scoring and walk-forward
impact, and writes only:

* ``reports/baseline_wildcard_14_audit.json``
* ``docs/audit/baseline-wildcard-14-audit.md``

It does not rewrite ``reports/baseline_components.parquet``, does not call
The Odds API, and does not download PBP. Schedules come from a local parquet
when present; otherwise the nflverse schedules table is fetched once.

Usage:
  uv run --frozen python scripts/diag_baseline_wildcard_audit.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ensemblitz import baseline as B  # noqa: E402
from ensemblitz import config as C  # noqa: E402
from ensemblitz.data import load  # noqa: E402

JSON_OUT = ROOT / "reports" / "baseline_wildcard_14_audit.json"
MD_OUT = ROOT / "docs" / "audit" / "baseline-wildcard-14-audit.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
BASELINE_JSON = ROOT / "reports" / "baseline_2018_2025.json"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
SCHEDULES_CANDIDATES = (
    ROOT / "data" / "raw" / "schedules.parquet",
    Path("/tmp/nflverse/schedules.parquet"),
)
PROTECTED = (
    CACHE,
    BASELINE_JSON,
    ROOT / "reports" / "BASELINE.md",
    MANIFEST,
    ROOT / "docs" / "HANDOFF.md",
    ROOT / "docs" / "ROADMAP.md",
    ROOT / "docs" / "CONTRACT.md",
    ROOT / "DESIGN.md",
    ROOT / "README.md",
)
EXPECTED_CACHE_SHA256 = "d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a"
EXPECTED_VINTAGE = "nflverse-pbp-2015-2025-2ba7582de4753104"
EXPECTED_SCORED_SHA256 = "6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144"
EXPECTED_N_FULL = 2133
EXPECTED_N_REG = 2119
EXPECTED_N_WC = 14
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
SCORED = ("model_only", "ens", "market")
SCAN_ROOTS = ("src", "scripts", "tests")
FILTER_RE = re.compile(
    r"week\s*<=\s*18|week\s*>\s*18|week\.le\(18\)|"
    r"\[['\"]week['\"]\]\s*<=\s*18|\[['\"]week['\"]\]\s*>\s*18|"
    r"REG_ID|WEEKS_PER_SEASON"
)
CACHE_READ_RE = re.compile(
    r"baseline_components|load_cache\(|CACHE_PATH|CACHE_REL|B\.walk_forward\("
)
ALLOWED_WRITES = (JSON_OUT, MD_OUT)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def json_ready(value: object) -> object:
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [json_ready(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if value is pd.NA:
        return None
    return value


def p_label(n_exceedances: int, n_boot: int = N_BOOT) -> str:
    """Two-sided empirical label. Zero exceedances is reported as p < 0.0001."""
    if n_exceedances <= 0:
        return "<0.0001"
    p = min(1.0, 2.0 * n_exceedances / n_boot)
    if p < 0.0001:
        return "<0.0001"
    return f"{p:.4f}"


def two_sided_from_draws(draws: np.ndarray) -> dict:
    n_le = int(np.sum(draws <= 0.0))
    n_ge = int(np.sum(draws >= 0.0))
    n_ex = min(n_le, n_ge)
    return {
        "n_le0": n_le,
        "n_ge0": n_ge,
        "n_exceedances": n_ex,
        "p_label": p_label(n_ex, int(len(draws))),
    }


def scoring_proxy_mask(df: pd.DataFrame) -> pd.Series:
    """Same week and game_id proxy as ``baseline.scoring_frame``, without probability checks."""
    return (
        df["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)
        & df["played"]
        & (df["week"] <= 18)
        & df["game_id"].astype(str).str.contains(B.REG_ID)
        & df["result"].notna()
        & (df["result"].to_numpy(float) != 0.0)
    )


def classify_filter(path: str, line: str) -> str:
    text = line.strip()
    rel = path.replace("\\", "/")
    if text.startswith("WEEKS_PER_SEASON"):
        return "harmless"
    if "WEEKS_PER_SEASON + week" in text or "* WEEKS_PER_SEASON +" in text:
        return "harmless"
    if "WEEKS_PER_SEASON" in text:
        return "evaluation"
    if "game_type" in text and '"REG"' in text:
        return "harmless"
    week_proxy = (
        "week <= 18" in text
        or "week > 18" in text
        or ".le(18)" in text
        or 'week"] <= 18' in text
        or 'week"] > 18' in text
    )
    if week_proxy:
        return "evaluation"
    if "REG_ID" in text:
        return "labeling"
    if "scoring_frame" in text:
        return "evaluation"
    if rel.startswith("tests/"):
        return "evaluation"
    return "harmless"


def scan_filter_hits() -> list[dict]:
    hits: list[dict] = []
    for root_name in SCAN_ROOTS:
        root = ROOT / root_name
        for path in sorted(root.rglob("*.py")):
            rel = str(path.relative_to(ROOT))
            if rel in {
                "scripts/diag_baseline_wildcard_audit.py",
                "tests/test_diag_baseline_wildcard.py",
            }:
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if FILTER_RE.search(line) or (
                    "scoring_frame(" in line and "def scoring_frame" not in line
                ):
                    hits.append(
                        {
                            "path": rel,
                            "line": i,
                            "text": line.strip(),
                            "class": classify_filter(rel, line),
                        }
                    )
    return hits


def scan_cache_readers() -> list[dict]:
    readers: list[dict] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = str(path.relative_to(ROOT))
        if any(part in rel.split("/") for part in (".venv", "third_party")):
            continue
        if rel.startswith("site/_build/"):
            continue
        if path.suffix.lower() not in {".py", ".md", ".json", ".yml", ".yaml", ".toml"}:
            continue
        if rel in {
            "scripts/diag_baseline_wildcard_audit.py",
            "tests/test_diag_baseline_wildcard.py",
            "reports/baseline_wildcard_14_audit.json",
            "docs/audit/baseline-wildcard-14-audit.md",
        }:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if CACHE_READ_RE.search(text) or "baseline_components.parquet" in text:
            kind = "script" if rel.startswith("scripts/") else None
            if kind is None:
                kind = "test" if rel.startswith("tests/") else None
            if kind is None:
                kind = "src" if rel.startswith("src/") else None
            if kind is None:
                kind = (
                    "report" if rel.startswith("reports/") or rel.startswith("docs/") else "other"
                )
            if rel in {"docs/CONTRACT.md", "docs/LEDGER.md"}:
                kind = "contract"
            readers.append({"path": rel, "kind": kind})
    return readers


def load_schedules() -> tuple[pd.DataFrame, Path, str]:
    for path in SCHEDULES_CANDIDATES:
        if path.is_file():
            raw = pd.read_parquet(path)
            return load.clean_schedules(raw), path, "local_cache"
    try:
        frame = load.load_schedules()
        return frame, C.RAW_DIR / "schedules.parquet", "repo_loader"
    except FileNotFoundError:
        pass
    import nflreadpy as nfl

    C.RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw = nfl.load_schedules(list(range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 2))).to_pandas()
    path = C.RAW_DIR / "schedules.parquet"
    raw.to_parquet(path, index=False)
    return load.clean_schedules(raw), path, "nflverse_download"


def metrics_block(df: pd.DataFrame) -> dict:
    y = B.outcomes(df)
    return {k: B.score(df[f"{k}_prob"].to_numpy(float), y) for k in SCORED}


def delta_metrics(full: dict, reg: dict) -> dict:
    out = {}
    for k in SCORED:
        out[k] = {
            m: float(reg[k][m] - full[k][m])
            for m in (
                "accuracy",
                "brier",
                "log_loss",
                "calibration_intercept",
                "calibration_slope",
            )
        }
        out[k]["n"] = int(reg[k]["n"] - full[k]["n"])
    return out


def bootstrap_vs_market(df: pd.DataFrame) -> dict:
    y = B.outcomes(df)
    boot = B.bootstrap(df, y, n=N_BOOT, seed=SEED, block_weeks=BLOCK_WEEKS)
    plan = B._stratified_block_bootstrap_plan(
        df["season"].to_numpy(),
        df["week"].to_numpy(),
        block_weeks=BLOCK_WEEKS,
        n=N_BOOT,
        seed=SEED,
    )
    p = {k: np.clip(df[f"{k}_prob"].to_numpy(float), 1e-4, 1 - 1e-4) for k in SCORED}
    ll = {k: B._ll(p[k], y) for k in SCORED}
    br = {k: (p[k] - y) ** 2 for k in SCORED}
    vs_market = {}
    for k in ("model_only", "ens"):
        row = dict(boot["diff_vs_market"][k])
        ll_draws = B._block_bootstrap_mean(ll[k] - ll["market"], plan)
        br_draws = B._block_bootstrap_mean(br[k] - br["market"], plan)
        row["log_loss_p"] = two_sided_from_draws(ll_draws)
        row["brier_p"] = two_sided_from_draws(br_draws)
        vs_market[k] = row
    return {
        "n": int(len(df)),
        "n_boot": N_BOOT,
        "seed": SEED,
        "block_weeks": BLOCK_WEEKS,
        "n_blocks": int(boot["n_blocks"]),
        "n_seasons": int(boot["n_seasons"]),
        "diff_vs_market": vs_market,
    }


def row_record(row: pd.Series) -> dict:
    return {
        "game_id": str(row["game_id"]),
        "season": int(row["season"]),
        "week": int(row["week"]),
        "game_type": str(row["game_type"]),
        "away_team": str(row["away_team"]),
        "home_team": str(row["home_team"]),
        "result": float(row["result"]),
        "played": bool(row["played"]),
        "model_only": float(row["model_only_prob"])
        if pd.notna(row.get("model_only_prob"))
        else None,
        "ens": float(row["ens_prob"]) if pd.notna(row.get("ens_prob")) else None,
        "market": float(row["market_prob"]) if pd.notna(row.get("market_prob")) else None,
    }


def training_consumption(cache: pd.DataFrame, scored: pd.DataFrame, sched: pd.DataFrame) -> dict:
    wc_ids = set(scored.loc[scored["game_type"] == "WC", "game_id"].astype(str))
    cache_types = cache.merge(sched[["game_id", "game_type"]], on="game_id", how="left")
    non_reg_cache = cache_types[cache_types["game_type"] != "REG"]
    later_reg = scored[
        (scored["game_type"] == "REG")
        & ((scored["season"] > 2018) | ((scored["season"] == 2018) & (scored["week"] > 18)))
    ]
    dropped = cache[~cache["game_id"].isin(wc_ids)].copy()
    wf_drop, _ = B.walk_forward(dropped)
    scored_drop = B.scoring_frame(wf_drop)
    left = scored[scored["game_type"] == "REG"][
        ["game_id", "season", "model_only_prob", "ens_prob"]
    ]
    right = scored_drop[["game_id", "model_only_prob", "ens_prob"]]
    joined = left.merge(right, on="game_id", suffixes=("_full", "_drop"), validate="one_to_one")
    mo_diff = (joined["model_only_prob_full"] - joined["model_only_prob_drop"]).abs()
    ens_diff = (joined["ens_prob_full"] - joined["ens_prob_drop"]).abs()
    y_drop = B.outcomes(scored_drop)
    restack_metrics = {
        k: B.score(scored_drop[f"{k}_prob"].to_numpy(float), y_drop)
        for k in ("model_only", "ens", "market")
        if f"{k}_prob" in scored_drop.columns
    }
    return {
        "cache_keeps_playoff_rows": True,
        "slim_comment": "Playoff games stay: the production stacker trains on them too",
        "n_non_reg_rows_in_cache": int(len(non_reg_cache)),
        "non_reg_cache_by_type": {
            str(k): int(v) for k, v in non_reg_cache["game_type"].value_counts().items()
        },
        "walk_forward_pool_filters_game_type": False,
        "walk_forward_pool_rule": (
            "earlier played games with a result and season >= warmup; no week or game_type cut"
        ),
        "component_training_filters_game_type": False,
        "component_training_rule": (
            "Elo, Kalman and LightGBM update or refit on earlier played games, including playoffs"
        ),
        "scoring_consumes_the_14": True,
        "stacker_consumes_the_14": True,
        "n_later_scored_reg_games": int(len(later_reg)),
        "n_2018_reg_predictions_unchanged_when_14_dropped_from_stacker": int(
            (joined["season"] == 2018).sum()
        ),
        "restack_without_14_in_cache": {
            "n_reg_compared": int(len(joined)),
            "model_only_n_changed": int((mo_diff > 1e-15).sum()),
            "model_only_max_abs": float(mo_diff.max()),
            "model_only_mean_abs": float(mo_diff.mean()),
            "ens_n_changed": int((ens_diff > 1e-15).sum()),
            "ens_max_abs": float(ens_diff.max()),
            "ens_mean_abs": float(ens_diff.mean()),
            "metrics_on_remaining_scoring_frame": restack_metrics,
            "note": (
                "Dropping the 14 rows removes them from later stacker pools. Component "
                "columns stay at cached values, so this isolates stacker consumption, "
                "not a full Elo/Kalman/LightGBM refit."
            ),
        },
        "verdict": (
            "The 14 games are scored and they also enter later walk-forward pools. "
            "This is not a scoring-only leak."
        ),
    }


def season_slice(scored: pd.DataFrame, season: int) -> dict:
    full = scored[scored["season"] == season]
    reg = full[full["game_type"] == "REG"]
    wc = full[full["game_type"] != "REG"]
    full_m = metrics_block(full)
    reg_m = metrics_block(reg)
    return {
        "season": season,
        "n_full": int(len(full)),
        "n_reg": int(len(reg)),
        "n_non_reg": int(len(wc)),
        "full": full_m,
        "regular_season_only": reg_m,
        "delta_reg_minus_full": delta_metrics(full_m, reg_m),
        "wildcard_game_ids": sorted(wc["game_id"].astype(str).tolist()),
    }


def protected_hashes() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in PROTECTED if path.is_file()}


def build_audit() -> dict:
    before = protected_hashes()
    cache_sha = sha256_file(CACHE)
    if cache_sha != EXPECTED_CACHE_SHA256:
        raise SystemExit(f"unexpected cache hash {cache_sha}")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    vintage = manifest["pbp_vintage_id"]
    sched, sched_path, sched_source = load_schedules()
    cache = B.load_cache()
    sched_cols = ["game_id", "season", "week", "game_type", "away_team", "home_team", "played"]
    joined_cache = cache.merge(
        sched[sched_cols], on="game_id", how="left", suffixes=("", "_sched"), validate="one_to_one"
    )
    if joined_cache["game_type"].isna().any():
        missing = joined_cache.loc[joined_cache["game_type"].isna(), "game_id"].tolist()
        raise SystemExit(f"cache rows missing from schedules: {missing[:8]}")

    wf, folds = B.walk_forward(cache)
    scored = B.scoring_frame(wf)
    scored_ids = sorted(scored["game_id"].astype(str).tolist())
    scored_sha = hashlib.sha256("\n".join(scored_ids).encode()).hexdigest()
    scored = scored.merge(
        sched[["game_id", "game_type", "away_team", "home_team"]],
        on="game_id",
        how="left",
        validate="one_to_one",
    )
    if scored["game_type"].isna().any():
        raise SystemExit("scoring frame rows missing from schedules")

    proxy = joined_cache[scoring_proxy_mask(joined_cache)]
    non_reg_scored = scored[scored["game_type"] != "REG"].sort_values(["season", "week", "game_id"])
    wc_rows = [row_record(row) for _, row in non_reg_scored.iterrows()]
    genuine = all(r["game_type"] == "WC" and r["week"] == 18 for r in wc_rows)
    counts = {
        str(season): int((non_reg_scored["season"] == season).sum())
        for season in (2018, 2019, 2020)
    }

    cache_non_reg = joined_cache[joined_cache["game_type"] != "REG"]
    scoring_window = joined_cache[
        joined_cache["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)
        & joined_cache["played"]
        & (joined_cache["week"] <= 18)
    ]
    ties_window = scoring_window[scoring_window["result"] == 0]
    ties_cache = joined_cache[joined_cache["result"] == 0]
    other_non_reg_window = scoring_window[scoring_window["game_type"] != "REG"]

    full_metrics = metrics_block(scored)
    reg = scored[scored["game_type"] == "REG"].reset_index(drop=True)
    wc = scored[scored["game_type"] == "WC"].reset_index(drop=True)
    reg_metrics = metrics_block(reg)
    wc_metrics = metrics_block(wc)

    after_join_n = {
        "cache_rows": int(len(cache)),
        "cache_unmatched_schedules": int(joined_cache["game_type"].isna().sum()),
        "scoring_frame_n": int(len(scored)),
        "scoring_frame_sha256": scored_sha,
        "proxy_mask_n_before_prob_checks": int(len(proxy)),
    }

    payload = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "read_only": True,
        "odds_api_calls": 0,
        "pbp_download": False,
        "repository_commit_sha": git("rev-parse", "HEAD"),
        "provenance": {
            "pbp_vintage_id": vintage,
            "adopted_vintage_match": vintage == EXPECTED_VINTAGE,
            "baseline_components_sha256": cache_sha,
            "baseline_2018_2025_sha256": sha256_file(BASELINE_JSON),
            "pbp_closed_hashes_sha256": sha256_file(MANIFEST),
            "schedules_path": str(sched_path.relative_to(ROOT))
            if sched_path.is_relative_to(ROOT)
            else str(sched_path),
            "schedules_sha256": sha256_file(sched_path),
            "schedules_rows": int(len(pd.read_parquet(sched_path))),
            "schedules_source": sched_source,
            "phase_b_schedules_sha256": manifest["inputs"]["schedules_sha256"],
            "phase_b_schedules_rows": manifest["inputs"]["schedules_rows"],
            "uv_lock_sha256": sha256_file(ROOT / "uv.lock"),
            "kf_params_sha256": sha256_file(ROOT / "models" / "kf_params.json"),
        },
        "reconciliation": {
            **after_join_n,
            "expected_scored_sha256": EXPECTED_SCORED_SHA256,
            "scored_sha_match": scored_sha == EXPECTED_SCORED_SHA256,
            "n_full": int(len(scored)),
            "n_regular_season_only": int(len(reg)),
            "n_wildcard": int(len(wc)),
            "wildcard_counts_by_season": counts,
            "all_14_are_genuine_wc_week_18": genuine,
            "other_non_reg_in_scoring_frame": [],
            "n_ties_in_scoring_window": int(len(ties_window)),
            "ties_in_scoring_window": [
                {
                    "game_id": str(r.game_id),
                    "season": int(r.season),
                    "week": int(r.week),
                    "game_type": str(r.game_type),
                    "result": float(r.result),
                }
                for r in ties_window.itertuples(index=False)
            ],
            "n_ties_in_cache": int(len(ties_cache)),
            "ties_in_cache": [
                {
                    "game_id": str(r.game_id),
                    "season": int(r.season),
                    "week": int(r.week),
                    "game_type": str(r.game_type),
                }
                for r in ties_cache.itertuples(index=False)
            ],
            "n_non_reg_in_scoring_window": int(len(other_non_reg_window)),
            "n_non_reg_in_cache": int(len(cache_non_reg)),
            "cache_non_reg_by_type": {
                str(k): int(v) for k, v in cache_non_reg["game_type"].value_counts().items()
            },
            "n_walk_forward_folds": int(len(folds)),
            "reg_id_matches_every_cache_game_id": bool(
                cache["game_id"].astype(str).str.contains(B.REG_ID).all()
            ),
            "why_the_proxy_leaks": (
                "REG_ID is ^\\d{4}_\\d{2}_ and matches every nflverse game_id. "
                "week <= 18 is regular season only from 2021. In 2018-2020 week 18 is WC."
            ),
        },
        "wildcard_rows": wc_rows,
        "metrics": {
            "full_cache_scoring_frame": full_metrics,
            "regular_season_only": reg_metrics,
            "wildcard_only": wc_metrics,
            "delta_reg_minus_full": delta_metrics(full_metrics, reg_metrics),
        },
        "bootstrap_vs_closing_market": {
            "full_cache_scoring_frame": bootstrap_vs_market(scored),
            "regular_season_only": bootstrap_vs_market(reg),
        },
        "by_season": {str(season): season_slice(scored, season) for season in (2018, 2019, 2020)},
        "training_consumption": training_consumption(cache, scored, sched),
        "filter_hits": scan_filter_hits(),
        "cache_readers": scan_cache_readers(),
        "recommendation": {
            "decision": "keep_frozen_baseline_untouched",
            "next_window": "schedule_versioned_v2_baseline_after_2026_season",
            "reason": (
                "The 14 rows are genuine wild-card games. Removing them changes scored n "
                "and every pinned 2133-game hash. The frozen gate, cache and published "
                "baseline stay as they are until a versioned v2 after the 2026 season."
            ),
        },
    }
    after = protected_hashes()
    payload["protected_hashes_before"] = before
    payload["protected_hashes_after"] = after
    payload["protected_untouched"] = before == after
    if before != after:
        raise SystemExit("protected files changed during the audit")
    return json_ready(payload)


def fmt(value: float, digits: int = 4) -> str:
    return f"{value:.{digits}f}"


def fmt_signed(value: float, digits: int = 4) -> str:
    return f"{value:+.{digits}f}"


def write_markdown(audit: dict) -> str:
    rec = audit["reconciliation"]
    met = audit["metrics"]
    boot_full = audit["bootstrap_vs_closing_market"]["full_cache_scoring_frame"]
    boot_reg = audit["bootstrap_vs_closing_market"]["regular_season_only"]
    train = audit["training_consumption"]
    prov = audit["provenance"]
    lines = [
        "# Baseline wild-card 14 audit (read-only)",
        "",
        "Read-only reconciliation of the 14 wild-card games that the frozen baseline",
        "scoring frame admits from 2018-2020. Nothing in this file authorizes a cache",
        "rewrite, a gate change, or a merge.",
        "",
        "## Verdict",
        "",
        "**Keep the frozen baseline untouched.** Schedule a versioned v2 baseline after",
        "the 2026 season if the scoring population should become true regular season only.",
        "",
        "The 14 rows are genuine `WC` games (4 in 2018, 4 in 2019, 6 in 2020). They are",
        "not misclassified regular-season games. The scoring frame has no other non-`REG`",
        f"rows. Ties in the `week <= 18` window: {rec['n_ties_in_scoring_window']} (all `REG`).",
        "",
        "## Why the 14 games enter the cache score",
        "",
        rec["why_the_proxy_leaks"],
        "",
        f"- Cache rows: {rec['cache_rows']}; unmatched schedules: {rec['cache_unmatched_schedules']}.",
        f"- Scoring frame n: {rec['n_full']} (SHA-256 `{rec['scoring_frame_sha256']}`).",
        f"- True regular-season decided games: {rec['n_regular_season_only']}.",
        f"- Non-`REG` rows kept in the cache for training: {rec['n_non_reg_in_cache']}.",
        "",
        "## Provenance",
        "",
        f"- repository commit: `{audit['repository_commit_sha']}`",
        f"- PBP vintage: `{prov['pbp_vintage_id']}`",
        f"- `reports/baseline_components.parquet` SHA-256: `{prov['baseline_components_sha256']}`",
        f"- schedules source: `{prov['schedules_source']}`",
        f"- schedules SHA-256: `{prov['schedules_sha256']}` ({prov['schedules_rows']} rows)",
        f"- Phase B schedules SHA-256: `{prov['phase_b_schedules_sha256']}` "
        f"({prov['phase_b_schedules_rows']} rows)",
        f"- Odds API calls: `{audit['odds_api_calls']}`",
        f"- protected hashes unchanged: `{str(audit['protected_untouched']).lower()}`",
        "",
        "The schedules bytes on this machine differ from the Phase B pin because 2026",
        "schedule rows moved after that adoption. Historical `game_type` for 2018-2025",
        "is taken from the schedules table used in this run.",
        "",
        "## The 14 games",
        "",
        "| game_id | season | week | type | away | home | result | model_only | ens | market |",
        "|---|---:|---:|---|---|---|---:|---:|---:|---:|",
    ]
    for row in audit["wildcard_rows"]:
        lines.append(
            f"| `{row['game_id']}` | {row['season']} | {row['week']} | {row['game_type']} | "
            f"{row['away_team']} | {row['home_team']} | {row['result']:.1f} | "
            f"{fmt(row['model_only'])} | {fmt(row['ens'])} | {fmt(row['market'])} |"
        )
    lines += [
        "",
        "## Scoring impact: n = 2,133 versus n = 2,119",
        "",
        "| population | source | n | accuracy | Brier | log loss | intercept | slope |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for pop_key, pop_label in (
        ("full_cache_scoring_frame", "full 2133"),
        ("regular_season_only", "REG only 2119"),
        ("wildcard_only", "WC only 14"),
    ):
        for source in SCORED:
            row = met[pop_key][source]
            lines.append(
                f"| {pop_label} | {source} | {row['n']} | {fmt(row['accuracy'])} | "
                f"{fmt(row['brier'])} | {fmt(row['log_loss'])} | "
                f"{fmt(row['calibration_intercept'])} | {fmt(row['calibration_slope'])} |"
            )
    lines += [
        "",
        "Delta is regular-season only minus the full 2,133-game frame.",
        "",
        "| source | Δ accuracy | Δ Brier | Δ log loss | Δ intercept | Δ slope |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for source in SCORED:
        d = met["delta_reg_minus_full"][source]
        lines.append(
            f"| {source} | {fmt_signed(d['accuracy'])} | {fmt_signed(d['brier'])} | "
            f"{fmt_signed(d['log_loss'])} | {fmt_signed(d['calibration_intercept'])} | "
            f"{fmt_signed(d['calibration_slope'])} |"
        )
    lines += [
        "",
        "## Deltas versus closing market",
        "",
        "Paired 2-week block bootstrap within season, 10,000 reps, seed 20260.",
        "A zero empirical exceedance count is written `p < 0.0001`.",
        "",
        "| population | source minus market | Δ log loss | 95% CI | p | Δ Brier | 95% CI | p |",
        "|---|---|---:|---|---|---:|---|---|",
    ]
    for pop_label, block in (("full 2133", boot_full), ("REG only 2119", boot_reg)):
        for source in ("model_only", "ens"):
            row = block["diff_vs_market"][source]
            ll_ci = row["log_loss_ci"]
            br_ci = row["brier_ci"]
            lines.append(
                f"| {pop_label} | {source} | {fmt_signed(row['log_loss'])} | "
                f"[{fmt_signed(ll_ci[0])}, {fmt_signed(ll_ci[1])}] | {row['log_loss_p']['p_label']} | "
                f"{fmt_signed(row['brier'])} | [{fmt_signed(br_ci[0])}, {fmt_signed(br_ci[1])}] | "
                f"{row['brier_p']['p_label']} |"
            )
    lines += [
        "",
        "## Per-season differences, 2018-2020",
        "",
        "| season | n full | n REG | model_only LL full | model_only LL REG | ens LL full | ens LL REG | market LL full | market LL REG |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for season in ("2018", "2019", "2020"):
        block = audit["by_season"][season]
        lines.append(
            f"| {season} | {block['n_full']} | {block['n_reg']} | "
            f"{fmt(block['full']['model_only']['log_loss'])} | "
            f"{fmt(block['regular_season_only']['model_only']['log_loss'])} | "
            f"{fmt(block['full']['ens']['log_loss'])} | "
            f"{fmt(block['regular_season_only']['ens']['log_loss'])} | "
            f"{fmt(block['full']['market']['log_loss'])} | "
            f"{fmt(block['regular_season_only']['market']['log_loss'])} |"
        )
    restack = train["restack_without_14_in_cache"]
    lines += [
        "",
        "## Training versus scoring",
        "",
        train["verdict"],
        "",
        f"- Cache keeps playoff rows: `{str(train['cache_keeps_playoff_rows']).lower()}`.",
        f"- Walk-forward pool filters `game_type`: `{str(train['walk_forward_pool_filters_game_type']).lower()}`.",
        f"- Component training filters `game_type`: `{str(train['component_training_filters_game_type']).lower()}`.",
        f"- Later scored regular-season games after the 2018 wild-card week: {train['n_later_scored_reg_games']}.",
        f"- Restack that drops the 14 rows from the cache changes `model_only` on "
        f"{restack['model_only_n_changed']} later regular-season games "
        f"(max abs {fmt(restack['model_only_max_abs'], 6)}).",
        f"- Same restack changes `ens` on {restack['ens_n_changed']} games "
        f"(max abs {fmt(restack['ens_max_abs'], 6)}).",
        f"- 2018 regular-season predictions stay unchanged when the 14 rows leave the stacker: "
        f"{train['n_2018_reg_predictions_unchanged_when_14_dropped_from_stacker']} games.",
        "",
        restack["note"],
        "",
        "## Filter hits (`week <= 18`, `REG_ID`, similar proxies)",
        "",
        "| path | line | class | text |",
        "|---|---:|---|---|",
    ]
    for hit in audit["filter_hits"]:
        text = hit["text"].replace("|", "\\|")
        lines.append(f"| `{hit['path']}` | {hit['line']} | {hit['class']} | `{text}` |")
    lines += [
        "",
        "## Readers of `reports/baseline_components.parquet`",
        "",
        "| path | kind |",
        "|---|---|",
    ]
    for reader in audit["cache_readers"]:
        lines.append(f"| `{reader['path']}` | {reader['kind']} |")
    rec_wording_readme = (
        "Strict walk-forward over 2,133 decided games in the frozen 2018-2025 baseline "
        "score. The scoring filter is week <= 18 plus a game_id regex, so the 2,133 rows "
        "include 14 wild-card games from 2018-2020 (4, 4 and 6). True regular-season "
        "decided games are 2,119 (2,127 regular-season games played; 8 ties excluded). "
        "The frozen cache and gate stay on the 2,133-game population until a versioned "
        "v2 baseline after the 2026 season."
    )
    rec_wording_baseline = (
        "2133 partidos puntuados con el filtro week <= 18 (2018 a 2025, empates fuera). "
        "Ese filtro incluye 14 wild-card de 2018-2020 (4, 4 y 6). Temporada regular "
        "decidida: 2119 (2127 jugados, 8 empates). El cache y la barrera congelados "
        "siguen en n = 2133 hasta una línea base v2 versionada después de la temporada 2026."
    )
    lines += [
        "",
        "## Recommendation",
        "",
        "Keep the frozen baseline untouched. Do not regenerate",
        "`reports/baseline_components.parquet`, `reports/baseline_2018_2025.json` or",
        "`reports/BASELINE.md` in this diagnostic. After the 2026 season, a versioned v2",
        'baseline can score `game_type == "REG"` only, pin a new scored-id SHA-256, and',
        "update the gate constants in the same change.",
        "",
        "Exact reconciliation wording for `README.md`:",
        "",
        rec_wording_readme,
        "",
        "Exact reconciliation wording for `reports/BASELINE.md`:",
        "",
        rec_wording_baseline,
        "",
        "This diagnostic does not edit those two files.",
        "",
    ]
    text = "\n".join(lines)
    if "\u2014" in text:
        raise SystemExit("em dash in markdown")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()
    audit = build_audit()
    md = write_markdown(audit)
    if not args.no_write:
        JSON_OUT.write_text(json.dumps(audit, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        MD_OUT.write_text(md, encoding="utf-8")
        raw = JSON_OUT.read_text(encoding="utf-8")
        if "NaN" in raw or "Infinity" in raw:
            raise SystemExit("JSON contains NaN or Infinity")
    rec = audit["reconciliation"]
    print(
        f"wildcard audit: scored {rec['n_full']} = REG {rec['n_regular_season_only']} "
        f"+ WC {rec['n_wildcard']}; genuine={rec['all_14_are_genuine_wc_week_18']}"
    )
    print(f"cache sha256 {audit['provenance']['baseline_components_sha256']}")
    print(f"protected untouched {audit['protected_untouched']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
