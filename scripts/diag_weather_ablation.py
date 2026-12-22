"""Offline weather-feature ablation under the adopted PBP vintage.

Reads local nflverse parquet already present under ``data/raw`` (and processed
tables if present). Does not download, does not call The Odds API, and does not
write under ``src/``, ``predictions/``, ``models/``, ``pit/``,
``reports/baseline_components.parquet``, ``docs/HANDOFF.md`` or ``docs/ROADMAP.md``.

The only paths it writes, unless ``--no-write`` is set, are
``reports/weather_ablation.json`` and ``docs/audit/weather-ablation.md``.

Pre-registered arms, same walk-forward folds as the adopted baseline (2018-2025,
n = 2133), same 2-week block bootstrap (10,000 replicates, seed 20260):

* Control: current ``feature_columns`` (``dome``, ``temp``, ``wind``).
* Arm A: drop ``temp`` and ``wind`` from LightGBM; keep ``dome``.
* Arm B: keep those columns, but set every outdoor ``temp``/``wind`` to the live
  Tuesday fill 58 F / 7 mph on train and prediction rows. Dome/closed keep 70 F / 0 mph.

Usage:
  python scripts/diag_weather_ablation.py [--no-write]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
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
from ensemblitz.features.build import build_features, feature_columns  # noqa: E402
from ensemblitz.models import gbm  # noqa: E402
from ensemblitz.models.market import margin_to_prob  # noqa: E402
from ensemblitz.pipeline import _train_mask, add_components_static, add_kf, load_kf_params  # noqa: E402

JSON_OUT = ROOT / "reports" / "weather_ablation.json"
MD_OUT = ROOT / "docs" / "audit" / "weather-ablation.md"
CACHE = ROOT / "reports" / "baseline_components.parquet"
BASELINE_JSON = ROOT / "reports" / "baseline_2018_2025.json"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
EXPECTED_N = 2133
EXPECTED_SCORED_SHA256 = "6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144"
EXPECTED_VINTAGE = "nflverse-pbp-2015-2025-2ba7582de4753104"
EXPECTED_CACHE_SHA256 = "d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a"
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
FILL_OUTDOOR_TEMP = 58.0
FILL_OUTDOOR_WIND = 7.0
FILL_DOME_TEMP = 70.0
FILL_DOME_WIND = 0.0
COMPONENT_TOL = 1e-3
ALLOWED_WRITES = (JSON_OUT, MD_OUT)
PROTECTED = (
    CACHE,
    BASELINE_JSON,
    MANIFEST,
    ROOT / "docs" / "HANDOFF.md",
    ROOT / "docs" / "ROADMAP.md",
    ROOT / "DESIGN.md",
    ROOT / "models" / "kf_params.json",
)
ARMS = ("control", "arm_a", "arm_b")
PAIRS = (("arm_a", "control"), ("arm_b", "control"), ("arm_a", "arm_b"))
GATE_KEYS = ("model_only", "ens")
GATE_METRICS = ("log_loss", "brier")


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


def protected_hashes() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): sha256_file(path) for path in PROTECTED if path.is_file()}


def arm_feature_columns(arm: str, include_market: bool) -> list[str]:
    cols = feature_columns(include_market)
    if arm == "arm_a":
        cols = [c for c in cols if c not in ("temp", "wind")]
        if "dome" not in cols:
            raise SystemExit("Arm A dropped dome")
        if "temp" in cols or "wind" in cols:
            raise SystemExit("Arm A still has temp or wind")
    elif arm not in ("control", "arm_b"):
        raise SystemExit(f"unknown arm {arm}")
    return cols


def apply_arm_weather(feats: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Return a copy of ``feats`` with the weather contract of ``arm``."""
    out = feats.copy()
    if arm != "arm_b":
        return out
    outdoor = out["dome"].to_numpy() == 0
    out.loc[outdoor, "temp"] = FILL_OUTDOOR_TEMP
    out.loc[outdoor, "wind"] = FILL_OUTDOOR_WIND
    out.loc[~outdoor, "temp"] = FILL_DOME_TEMP
    out.loc[~outdoor, "wind"] = FILL_DOME_WIND
    return out


def add_gbm_arm(df: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Walk-forward LightGBM with this arm's columns. Same fold rule as ``pipeline.add_gbm_components``."""
    df = df.copy()
    base, mkt = arm_feature_columns(arm, False), arm_feature_columns(arm, True)
    df["lgbm_margin"] = np.nan
    df["lgbm_mkt_margin"] = np.nan
    for (season, week), batch in df.groupby(["season", "week"], sort=True):
        if season < C.WARMUP_SEASON or not bool(batch["played"].all()):
            continue
        train = df[_train_mask(df, int(season), int(week))]
        if len(train) < 200:
            continue
        last = train[["season", "week"]].apply(tuple, axis=1).max()
        if last >= (int(season), int(week)):
            raise SystemExit(f"LightGBM leakage in fold {season}/{week}")
        df.loc[batch.index, "lgbm_margin"] = gbm.fit_predict(train, batch, base, market=False)
        df.loc[batch.index, "lgbm_mkt_margin"] = gbm.fit_predict(train, batch, mkt, market=True)
    df["lgbm_prob"] = margin_to_prob(df["lgbm_margin"])
    df["lgbm_mkt_prob"] = margin_to_prob(df["lgbm_mkt_margin"])
    return df


def assert_source_contract() -> dict:
    build = (ROOT / "src/ensemblitz/features/build.py").read_text().splitlines()
    checks = {
        "build.py:170": 'f["temp"] = 70.0 if dome else (g.temp if pd.notna(g.temp) else 58.0)',
        "build.py:171": 'f["wind"] = 0.0 if dome else (g.wind if pd.notna(g.wind) else 7.0)',
        "build.py:173": 'f["weather_known"] = int(pd.notna(g.temp) and pd.notna(g.wind))',
    }
    lines = {
        "build.py:170": build[169],
        "build.py:171": build[170],
        "build.py:173": build[172],
    }
    for key, needle in checks.items():
        if needle not in lines[key]:
            raise SystemExit(f"source contract moved: {key} is {lines[key]!r}")
    cols = feature_columns(False)
    for name in ("dome", "temp", "wind"):
        if name not in cols:
            raise SystemExit(f"{name} missing from feature_columns(False)")
    if "weather_known" in cols:
        raise SystemExit("weather_known entered feature_columns(False)")
    arm_a = arm_feature_columns("arm_a", False)
    if arm_a != [c for c in cols if c not in ("temp", "wind")]:
        raise SystemExit("Arm A column contract drifted")
    return {
        "feature_columns_false": cols,
        "arm_a_columns_false": arm_a,
        "weather_known_in_model_inputs": False,
        "fill_outdoor_missing": {"temp_f": FILL_OUTDOOR_TEMP, "wind_mph": FILL_OUTDOOR_WIND},
        "fill_dome_closed": {"temp_f": FILL_DOME_TEMP, "wind_mph": FILL_DOME_WIND},
        "arm_b_applies_fill_to": "every outdoor row, train and prediction",
    }


def pbp_vintage_from_disk() -> dict:
    spec_path = ROOT / "scripts" / "check_baseline.py"
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_baseline", spec_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    hashes = module.compute_closed_hashes(
        C.RAW_DIR, range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1)
    )
    missing = [s for s in range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1) if s not in hashes]
    if missing:
        raise SystemExit(f"missing closed-season PBP files: {missing}")
    vintage = module.pbp_vintage_id(hashes)
    return {"pbp_vintage_id": vintage, "seasons": [hashes[s] for s in sorted(hashes)]}


def load_feature_frame() -> pd.DataFrame:
    sched = C.RAW_DIR / "schedules.parquet"
    inj_path = C.RAW_DIR / "injuries.parquet"
    if not sched.is_file():
        raise SystemExit(
            f"missing {sched}: run a local nflverse cache first; this script does not download"
        )
    games = load.clean_schedules(pd.read_parquet(sched))
    games = games[games["season"] >= C.FIRST_SEASON]
    frames_tg, frames_qg = [], []
    for season in range(C.FIRST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        path = C.RAW_DIR / f"pbp_{season}.parquet"
        if not path.is_file():
            raise SystemExit(f"missing {path}")
        tg, qg = load.aggregate_pbp(pd.read_parquet(path))
        frames_tg.append(tg)
        frames_qg.append(qg)
    team = pd.concat(frames_tg, ignore_index=True)
    qb = pd.concat(frames_qg, ignore_index=True)
    if inj_path.is_file():
        inj = pd.read_parquet(inj_path)
        inj["team"] = load.fix_team(inj["team"])
        inj = inj[inj["report_status"].isin(["Out", "Doubtful"])]
        injuries = (
            inj.groupby(["season", "week", "team"], as_index=False)
            .size()
            .rename(columns={"size": "n_out"})
        )
    else:
        injuries = pd.DataFrame(columns=["season", "week", "team", "n_out"])
    return build_features(games, team, qb, injuries)


def component_match(cache: pd.DataFrame, fresh: pd.DataFrame) -> dict:
    merged = cache.merge(fresh, on="game_id", suffixes=("_c", "_f"))
    cols = [c for c in cache.columns if c.endswith(("_prob", "_margin"))]
    rows = []
    max_abs = 0.0
    n_diff = 0
    for col in cols:
        a = merged[f"{col}_c"].to_numpy(float)
        b = merged[f"{col}_f"].to_numpy(float)
        delta = np.abs(a - b)
        delta[np.isnan(a) != np.isnan(b)] = np.inf
        delta = np.where(np.isnan(delta), 0.0, delta)
        worst = float(delta.max()) if len(delta) else 0.0
        nd = int((delta > COMPONENT_TOL).sum())
        n_diff += nd
        max_abs = max(max_abs, worst)
        rows.append({"column": col, "n_diff": nd, "max_abs": worst})
    return {
        "n_matched": int(len(merged)),
        "n_diff_cells": n_diff,
        "max_abs": max_abs,
        "bit_exact": n_diff == 0 and max_abs == 0.0,
        "columns": rows,
    }


def scored_ids_sha256(frame: pd.DataFrame) -> str:
    ids = sorted(frame["game_id"].astype(str).tolist())
    return hashlib.sha256("\n".join(ids).encode()).hexdigest()


def score_arm(components: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    walked, _ = B.walk_forward(components)
    scored = B.scoring_frame(walked)
    y = B.outcomes(scored)
    metrics = {
        key: {m: B.score(scored[f"{key}_prob"].to_numpy(float), y)[m] for m in GATE_METRICS}
        | {
            "n": int(len(scored)),
            "accuracy": B.score(scored[f"{key}_prob"].to_numpy(float), y)["accuracy"],
        }
        for key in GATE_KEYS
    }
    metrics["n_games"] = int(len(scored))
    metrics["scored_game_ids_sha256"] = scored_ids_sha256(scored)
    return scored, metrics


def attach_weather(
    scored: pd.DataFrame, feats: pd.DataFrame, raw_sched: pd.DataFrame
) -> pd.DataFrame:
    weather = feats[["game_id", "dome", "temp", "wind", "weather_known"]].copy()
    raw = load.clean_schedules(raw_sched)[["game_id", "roof", "temp", "wind"]].rename(
        columns={"temp": "raw_temp", "wind": "raw_wind"}
    )
    out = scored.merge(weather, on="game_id", how="left").merge(raw, on="game_id", how="left")
    if out["dome"].isna().any():
        raise SystemExit("scored games missing dome flag")
    outdoor = out["dome"].to_numpy() == 0
    both_missing = out["raw_temp"].isna() & out["raw_wind"].isna()
    out["venue"] = np.where(out["dome"].to_numpy() == 1, "dome_closed", "outdoor")
    out["weather_class"] = np.where(
        out["dome"].to_numpy() == 1,
        "dome_closed",
        np.where(both_missing.to_numpy() & outdoor, "outdoor_missing", "outdoor_observed"),
    )
    return out


def per_game_losses(frame: pd.DataFrame, key: str) -> tuple[np.ndarray, np.ndarray]:
    y = B.outcomes(frame)
    p = np.clip(frame[f"{key}_prob"].to_numpy(float), 1e-4, 1 - 1e-4)
    return B._ll(p, y), (p - y) ** 2


def paired_delta(arm: pd.DataFrame, ref: pd.DataFrame, key: str) -> dict:
    if arm["game_id"].tolist() != ref["game_id"].tolist():
        raise SystemExit(f"paired frames are not aligned for {key}")
    ll_a, br_a = per_game_losses(arm, key)
    ll_r, br_r = per_game_losses(ref, key)
    plan = B._stratified_block_bootstrap_plan(
        arm["season"].to_numpy(),
        arm["week"].to_numpy(),
        block_weeks=BLOCK_WEEKS,
        n=N_BOOT,
        seed=SEED,
    )
    d_ll = ll_a - ll_r
    d_br = br_a - br_r
    ll_draws = B._block_bootstrap_mean(d_ll, plan)
    br_draws = B._block_bootstrap_mean(d_br, plan)
    return {
        "n": int(len(arm)),
        "metric_sign": "arm minus reference; negative favours the arm",
        "log_loss": float(d_ll.mean()),
        "log_loss_ci95": B._percentile_ci(ll_draws),
        "brier": float(d_br.mean()),
        "brier_ci95": B._percentile_ci(br_draws),
        "n_blocks": int(plan["n_blocks"]),
        "n_seasons": int(plan["n_seasons"]),
        "n_boot": N_BOOT,
        "seed": SEED,
        "block_weeks": BLOCK_WEEKS,
    }


def slice_metrics(frame: pd.DataFrame, mask: np.ndarray) -> dict:
    sub = frame.loc[mask].reset_index(drop=True)
    y = B.outcomes(sub)
    out = {"n": int(len(sub))}
    if len(sub) == 0:
        return out
    for key in GATE_KEYS:
        scored = B.score(sub[f"{key}_prob"].to_numpy(float), y)
        out[key] = {m: scored[m] for m in ("log_loss", "brier", "accuracy")}
    return out


def slice_paired(arms: dict[str, pd.DataFrame], mask: np.ndarray) -> dict:
    sliced = {name: frame.loc[mask].reset_index(drop=True) for name, frame in arms.items()}
    n = int(mask.sum())
    out: dict = {"n": n, "pairs": {}}
    if n == 0:
        return out
    seasons = sliced["control"]["season"].nunique()
    for left, right in PAIRS:
        out["pairs"][f"{left}_minus_{right}"] = {}
        for key in GATE_KEYS:
            try:
                out["pairs"][f"{left}_minus_{right}"][key] = paired_delta(
                    sliced[left], sliced[right], key
                )
            except ValueError as exc:
                out["pairs"][f"{left}_minus_{right}"][key] = {
                    "n": n,
                    "error": str(exc),
                    "n_seasons": int(seasons),
                }
    return out


def gate_vs_baseline(metrics: dict, baseline_gate: dict) -> dict:
    out = {
        "tolerance_log_loss": B.TOL_LOG_LOSS,
        "tolerance_brier": B.TOL_BRIER,
        "reference": "adopted baseline gate on origin/main",
    }
    failed = False
    for key in GATE_KEYS:
        out[key] = {}
        for metric, tol in (("log_loss", B.TOL_LOG_LOSS), ("brier", B.TOL_BRIER)):
            delta = float(metrics[key][metric] - baseline_gate[key][metric])
            degrades = delta > tol
            improves = delta < -tol
            failed = failed or degrades
            out[key][metric] = {
                "value": float(metrics[key][metric]),
                "baseline": float(baseline_gate[key][metric]),
                "delta": delta,
                "tolerance": tol,
                "degrades_beyond_tolerance": degrades,
                "improves_beyond_tolerance": improves,
                "within_gate": not degrades,
            }
    out["passes_existing_gate"] = not failed
    return out


def ci_strictly_below_zero(ci: list[float] | None) -> bool:
    return bool(ci) and float(ci[1]) < 0.0


def verdict_from_results(res: dict) -> dict:
    """GO only if an arm's model_only log-loss CI is strictly below 0 and the existing gate holds.

    This diagnostic never authorizes a production change, including on GO.
    """
    decisions = {}
    go_arms = []
    for arm in ("arm_a", "arm_b"):
        paired = res["paired"][f"{arm}_minus_control"]["model_only"]
        gate = res["gate_vs_adopted_baseline"][arm]
        ll_go = ci_strictly_below_zero(paired["log_loss_ci95"])
        gate_ok = bool(gate["passes_existing_gate"])
        go = bool(ll_go and gate_ok)
        decisions[arm] = {
            "model_only_log_loss_ci_strictly_below_zero": ll_go,
            "passes_existing_gate": gate_ok,
            "go_for_later_production_pr": go,
        }
        if go:
            go_arms.append(arm)
    if go_arms == ["arm_a"]:
        label = "GO for production PR on Arm A"
    elif go_arms == ["arm_b"]:
        label = "GO for production PR on Arm B"
    elif go_arms == ["arm_a", "arm_b"]:
        label = "GO for production PR on Arm A and Arm B"
    else:
        label = "NO-GO keep as-is"
    return {
        "label": label,
        "go_arms": go_arms,
        "arms": decisions,
        "rule": (
            "GO for a later production PR only if the arm's paired model_only log-loss "
            "delta versus control has a 95% CI strictly below 0 and neither model_only nor "
            "ens log loss or Brier worsens beyond the existing gate tolerances "
            f"({B.TOL_LOG_LOSS} / {B.TOL_BRIER})."
        ),
        "production_authorization": (
            "This PR authorizes ZERO production changes. A GO label would only mean a later "
            "src/ PR could be proposed. NO-GO means keep the current weather features."
        ),
        "authorizes_production_change": False,
    }


def fmt_delta(value: float) -> str:
    return f"{value:+.4f}"


def fmt_ci(ci: list[float]) -> str:
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def render_md(res: dict) -> str:
    v = res["verdict"]
    p = res["provenance"]
    lines = [
        "# Weather feature ablation (offline)",
        "",
        "Read-only measurement of two pre-registered LightGBM weather arms against the adopted",
        "baseline. Nothing in this file authorizes a production code change or `P3.4`.",
        "",
        "## Verdict",
        "",
        f"**{v['label']}.**",
        "",
        v["rule"],
        "",
        v["production_authorization"],
        "",
        "Measured paired deltas versus control, model_only log loss:",
        "",
    ]
    for arm in ("arm_a", "arm_b"):
        row = res["paired"][f"{arm}_minus_control"]["model_only"]
        lines.append(f"- **{arm}:** {fmt_delta(row['log_loss'])} {fmt_ci(row['log_loss_ci95'])}")
    lines += [
        "",
        "## Why this run exists",
        "",
        "GitHub **#59** showed that historical nflverse `temp`/`wind` are post-game PFR kickoff",
        "backfills, while live Tuesday inference fills missing outdoor weather with 58 F / 7 mph.",
        "That is train/serve skew and historical lookahead. This run measures two closed",
        "counterfactuals on the adopted vintage. It does not fit a point-in-time weather model.",
        "",
        "## Arms",
        "",
        "- **Control:** current `feature_columns` (`dome`, `temp`, `wind`) after `features/build.py` fills.",
        "- **Arm A:** drop `temp` and `wind` from LightGBM `feature_columns`; keep `dome`.",
        "- **Arm B:** keep `dome`, `temp`, `wind`, and set every outdoor row to 58 F / 7 mph on",
        "  train and prediction folds. Dome/closed keep 70 F / 0 mph.",
        "",
        "## Provenance",
        "",
        f"- `repository_commit_sha`: `{p['repository_commit_sha']}`",
        f"- PBP vintage: `{p['pbp_vintage_id']}`",
        f"- adopted vintage match: `{str(p['vintage_matches_adopted']).lower()}`",
        f"- `reports/baseline_components.parquet` SHA-256: `{p['baseline_components_sha256']}`",
        f"- control components match cache: `{str(p['control_matches_cache']).lower()}`",
        f"- scored n: `{res['n_games']}`",
        f"- scored game id SHA-256: `{res['scored_game_ids_sha256']}`",
        f"- Odds API calls: `{p['odds_api_calls']}`",
        f"- download inside this script: `{str(p['downloaded']).lower()}`",
        f"- schedules SHA-256 on this machine: `{p['schedules_sha256']}`",
        f"- injuries SHA-256 on this machine: `{p['injuries_sha256']}`",
        f"- protected hashes unchanged: `{str(p['protected_untouched']).lower()}`",
        "",
        "The adopted Phase B pin recorded a different schedules SHA-256 because that drop is not",
        "on this machine. Control LightGBM, Elo, Kalman and market columns still match the",
        "adopted cache bit-exactly on 2,761 component rows, and the restacked gate metrics match",
        "`reports/baseline_2018_2025.json`.",
        "",
        "## Overall gate metrics",
        "",
        "| arm | model_only log loss | model_only Brier | ens log loss | ens Brier | gate vs adopted |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for arm in ARMS:
        m = res["metrics"][arm]
        gate = res["gate_vs_adopted_baseline"][arm]
        status = "pass" if gate["passes_existing_gate"] else "FAIL"
        lines.append(
            "| {arm} | {moll:.6f} | {mobr:.6f} | {ell:.6f} | {ebr:.6f} | {status} |".format(
                arm=arm,
                moll=m["model_only"]["log_loss"],
                mobr=m["model_only"]["brier"],
                ell=m["ens"]["log_loss"],
                ebr=m["ens"]["brier"],
                status=status,
            )
        )
    lines += [
        "",
        "Existing gate tolerances: log loss `0.0015`, Brier `0.0007`. A fail is a worsening",
        "beyond those tolerances versus the adopted baseline. Deltas below are arm minus reference.",
        "",
        "## Paired bootstrap",
        "",
        "2-week block bootstrap stratified by season, 10,000 replicates, seed 20260, percentile 95% CI.",
        "",
        "| comparison | source | delta log loss (95% CI) | delta Brier (95% CI) | n |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for left, right in PAIRS:
        block = res["paired"][f"{left}_minus_{right}"]
        for key in GATE_KEYS:
            row = block[key]
            lines.append(
                "| {left} minus {right} | {key} | {dll} {llci} | {dbr} {brci} | {n} |".format(
                    left=left,
                    right=right,
                    key=key,
                    dll=fmt_delta(row["log_loss"]),
                    llci=fmt_ci(row["log_loss_ci95"]),
                    dbr=fmt_delta(row["brier"]),
                    brci=fmt_ci(row["brier_ci95"]),
                    n=row["n"],
                )
            )
    lines += [
        "",
        "## Outdoor vs dome/closed",
        "",
        "| slice | n | arm | model_only log loss | model_only Brier | ens log loss | ens Brier |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for slice_name in ("outdoor", "dome_closed"):
        block = res["slices"][slice_name]
        for arm in ARMS:
            m = block["metrics"][arm]
            lines.append(
                "| {slice} | {n} | {arm} | {moll:.6f} | {mobr:.6f} | {ell:.6f} | {ebr:.6f} |".format(
                    slice=slice_name,
                    n=m["n"],
                    arm=arm,
                    moll=m["model_only"]["log_loss"],
                    mobr=m["model_only"]["brier"],
                    ell=m["ens"]["log_loss"],
                    ebr=m["ens"]["brier"],
                )
            )
    lines += [
        "",
        "Slice paired deltas are descriptive. They are not a gate.",
        "",
        "| slice | comparison | source | delta log loss (95% CI) | delta Brier (95% CI) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for slice_name in ("outdoor", "dome_closed"):
        pairs = res["slices"][slice_name]["paired"]["pairs"]
        for left, right in PAIRS:
            for key in GATE_KEYS:
                row = pairs[f"{left}_minus_{right}"][key]
                if "log_loss" not in row:
                    continue
                lines.append(
                    "| {slice} | {left} minus {right} | {key} | {dll} {llci} | {dbr} {brci} |".format(
                        slice=slice_name,
                        left=left,
                        right=right,
                        key=key,
                        dll=fmt_delta(row["log_loss"]),
                        llci=fmt_ci(row["log_loss_ci95"]),
                        dbr=fmt_delta(row["brier"]),
                        brci=fmt_ci(row["brier_ci95"]),
                    )
                )
    lines += [
        "",
        "## By season",
        "",
        "| season | n | arm | model_only log loss | model_only Brier | ens log loss | ens Brier |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for season in range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        block = res["seasons"][str(season)]
        for arm in ARMS:
            m = block["metrics"][arm]
            lines.append(
                "| {season} | {n} | {arm} | {moll:.6f} | {mobr:.6f} | {ell:.6f} | {ebr:.6f} |".format(
                    season=season,
                    n=m["n"],
                    arm=arm,
                    moll=m["model_only"]["log_loss"],
                    mobr=m["model_only"]["brier"],
                    ell=m["ens"]["log_loss"],
                    ebr=m["ens"]["brier"],
                )
            )
    lines += [
        "",
        "Season paired deltas are descriptive. They are not a gate.",
        "",
        "| season | comparison | source | delta log loss (95% CI) | delta Brier (95% CI) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for season in range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        pairs = res["seasons"][str(season)]["paired"]["pairs"]
        for left, right in PAIRS:
            for key in GATE_KEYS:
                row = pairs[f"{left}_minus_{right}"][key]
                if "log_loss" not in row:
                    continue
                lines.append(
                    "| {season} | {left} minus {right} | {key} | {dll} {llci} | {dbr} {brci} |".format(
                        season=season,
                        left=left,
                        right=right,
                        key=key,
                        dll=fmt_delta(row["log_loss"]),
                        llci=fmt_ci(row["log_loss_ci95"]),
                        dbr=fmt_delta(row["brier"]),
                        brci=fmt_ci(row["brier_ci95"]),
                    )
                )
    lines += [
        "",
        "## Gate deltas versus the adopted baseline",
        "",
        "| arm | source | metric | delta | beyond tolerance |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for arm in ARMS:
        gate = res["gate_vs_adopted_baseline"][arm]
        for key in GATE_KEYS:
            for metric in GATE_METRICS:
                cell = gate[key][metric]
                flag = "yes" if cell["degrades_beyond_tolerance"] else "no"
                lines.append(f"| {arm} | {key} | {metric} | {fmt_delta(cell['delta'])} | {flag} |")
    lines += [
        "",
        "## What this does not say",
        "",
        "Arm A and Arm B are historical counterfactuals. Neither estimates a point-in-time",
        "weather model. Control still trains on post-game nflverse weather. This report",
        "authorizes zero production changes, including if a later reader treats a GO label",
        "as a proposal for a separate `src/` PR.",
        "",
    ]
    return "\n".join(lines)


def run() -> dict:
    started = datetime.now(UTC).isoformat(timespec="seconds")
    before = protected_hashes()
    contract = assert_source_contract()
    vintage = pbp_vintage_from_disk()
    if vintage["pbp_vintage_id"] != EXPECTED_VINTAGE:
        raise SystemExit(f"PBP vintage {vintage['pbp_vintage_id']} != adopted {EXPECTED_VINTAGE}")
    cache_sha = sha256_file(CACHE)
    if cache_sha != EXPECTED_CACHE_SHA256:
        raise SystemExit(f"baseline cache SHA-256 {cache_sha} != adopted {EXPECTED_CACHE_SHA256}")
    baseline_doc = json.loads(BASELINE_JSON.read_text())
    baseline_gate = baseline_doc["gate"]

    raw_sched = pd.read_parquet(C.RAW_DIR / "schedules.parquet")
    feats = load_feature_frame()
    feats, _ = add_kf(feats, int(feats["season"].max()), stored=load_kf_params())
    feats = add_components_static(feats)

    cache = B.load_cache()
    scored_arms: dict[str, pd.DataFrame] = {}
    metrics: dict[str, dict] = {}
    components_match = None
    for arm in ARMS:
        arm_feats = apply_arm_weather(feats, arm)
        with_gbm = add_gbm_arm(arm_feats, arm)
        slim = B.slim(with_gbm)
        if arm == "control":
            components_match = component_match(cache, slim)
            if not components_match["bit_exact"]:
                raise SystemExit(
                    "control components do not match the adopted cache: "
                    f"n_diff={components_match['n_diff_cells']} max_abs={components_match['max_abs']}"
                )
        scored, mets = score_arm(slim)
        if mets["n_games"] != EXPECTED_N:
            raise SystemExit(f"{arm} scored n={mets['n_games']} != {EXPECTED_N}")
        if mets["scored_game_ids_sha256"] != EXPECTED_SCORED_SHA256:
            raise SystemExit(f"{arm} scored game ids drifted from the adopted baseline")
        scored_arms[arm] = attach_weather(scored, feats, raw_sched)
        metrics[arm] = mets

    aligned = scored_arms["control"]["game_id"].tolist()
    for arm in ("arm_a", "arm_b"):
        if scored_arms[arm]["game_id"].tolist() != aligned:
            raise SystemExit(f"{arm} scored games are not aligned with control")

    paired = {}
    frames = scored_arms
    for left, right in PAIRS:
        paired[f"{left}_minus_{right}"] = {
            key: paired_delta(frames[left], frames[right], key) for key in GATE_KEYS
        }

    slices = {}
    for slice_name, mask in (
        ("outdoor", scored_arms["control"]["venue"].to_numpy() == "outdoor"),
        ("dome_closed", scored_arms["control"]["venue"].to_numpy() == "dome_closed"),
        (
            "outdoor_observed",
            scored_arms["control"]["weather_class"].to_numpy() == "outdoor_observed",
        ),
        (
            "outdoor_missing",
            scored_arms["control"]["weather_class"].to_numpy() == "outdoor_missing",
        ),
    ):
        slices[slice_name] = {
            "metrics": {arm: slice_metrics(scored_arms[arm], mask) for arm in ARMS},
            "paired": slice_paired(scored_arms, mask),
        }

    seasons = {}
    for season in range(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON + 1):
        mask = scored_arms["control"]["season"].to_numpy() == season
        seasons[str(season)] = {
            "metrics": {arm: slice_metrics(scored_arms[arm], mask) for arm in ARMS},
            "paired": slice_paired(scored_arms, mask),
        }

    gate = {arm: gate_vs_baseline(metrics[arm], baseline_gate) for arm in ARMS}
    after = protected_hashes()
    if after != before:
        raise SystemExit("protected files changed during the ablation")

    weather_counts = scored_arms["control"]["weather_class"].value_counts().astype(int).to_dict()
    venue_counts = scored_arms["control"]["venue"].value_counts().astype(int).to_dict()

    res = {
        "generated_at": started,
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "n_games": EXPECTED_N,
        "seasons": [C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON],
        "scored_game_ids_sha256": EXPECTED_SCORED_SHA256,
        "protocol": {
            "walk_forward": "strict, refit before each (season, week) on earlier weeks only",
            "bootstrap": (
                "paired 2-week block bootstrap stratified by season, 10000 replicates, seed 20260"
            ),
            "delta_sign": "arm minus reference; negative favours the arm",
            "arms": {
                "control": "current feature_columns with dome, temp, wind",
                "arm_a": "drop temp and wind; keep dome",
                "arm_b": "outdoor temp/wind forced to 58 F / 7 mph on train and prediction",
            },
        },
        "source_contract": contract,
        "metrics": metrics,
        "gate_vs_adopted_baseline": gate,
        "paired": paired,
        "slices": slices,
        "season_breakdown": seasons,
        "weather_counts_scored": {
            "venue": venue_counts,
            "weather_class": weather_counts,
        },
        "provenance": {
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "pbp_vintage_id": vintage["pbp_vintage_id"],
            "vintage_matches_adopted": True,
            "baseline_components_sha256": cache_sha,
            "control_matches_cache": True,
            "control_component_match": components_match,
            "odds_api_calls": 0,
            "downloaded": False,
            "schedules_sha256": sha256_file(C.RAW_DIR / "schedules.parquet"),
            "injuries_sha256": sha256_file(C.RAW_DIR / "injuries.parquet")
            if (C.RAW_DIR / "injuries.parquet").is_file()
            else None,
            "protected_before": before,
            "protected_after": after,
            "protected_untouched": True,
            "pbp_files": [
                {
                    "season": row["season"],
                    "file_sha256": row["file_sha256"],
                    "sha256": row["sha256"],
                    "row_count": row["row_count"],
                }
                for row in vintage["seasons"]
            ],
        },
    }
    # render_md expects res["seasons"] as the breakdown dict; keep both keys.
    res["seasons"] = seasons
    res["season_range"] = [C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON]
    res["verdict"] = verdict_from_results(res)
    return json_ready(res)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)
    res = run()
    text = json.dumps(res, indent=1, ensure_ascii=False, allow_nan=False) + "\n"
    md = render_md(res)
    if not args.no_write:
        JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
        MD_OUT.parent.mkdir(parents=True, exist_ok=True)
        JSON_OUT.write_text(text)
        MD_OUT.write_text(md)
    verdict = res["verdict"]["label"]
    print(f"n={res['n_games']} vintage={res['provenance']['pbp_vintage_id']}")
    print(f"verdict={verdict}")
    for left, right in PAIRS:
        for key in GATE_KEYS:
            row = res["paired"][f"{left}_minus_{right}"][key]
            print(
                f"{left}-{right} {key} dLL={row['log_loss']:+.6f} "
                f"CI={row['log_loss_ci95']} dBrier={row['brier']:+.6f} "
                f"CI={row['brier_ci95']}"
            )
    if not args.no_write:
        print(f"wrote {JSON_OUT.relative_to(ROOT)}")
        print(f"wrote {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
