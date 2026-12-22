"""P3.2 Entry Gate 2: LightGBM unit-feature overlap and residual audit (read-only).

Inspects the current LightGBM feature matrix, restacks MODEL_ONLY from the adopted
baseline cache, and measures remaining MODEL_ONLY-versus-market excess log loss
outside the #40 realized-starter QB-change slice. Writes only
``reports/p3_2_feature_overlap_residuals.json``. Does not train a model, does not
call The Odds API, and does not touch ``src/``, ``predictions/``, or the cache.

Usage:
  python scripts/diag_p3_2_feature_overlap.py [--no-write]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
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
from ensemblitz.explain import LGBM_GROUPS  # noqa: E402
from ensemblitz.features.build import (  # noqa: E402
    UNITS,
    FeatureParams,
    build_features,
    feature_columns,
)
from ensemblitz.pipeline import make_features  # noqa: E402

JSON_OUT = ROOT / "reports" / "p3_2_feature_overlap_residuals.json"
CACHE = ROOT / "reports" / "baseline_components.parquet"
MANIFEST = ROOT / "reports" / "pbp_closed_hashes.json"
EXPECTED_N = 2133
EXPECTED_CACHE_SHA256 = "d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a"
EXPECTED_VINTAGE = "nflverse-pbp-2015-2025-2ba7582de4753104"
N_BOOT = 10_000
SEED = 20260
BLOCK_WEEKS = 2
TIMING = (("weeks_1_4", 1, 4), ("weeks_5_12", 5, 12), ("weeks_13_18", 13, 18))
UNIT_LGBM_COLS = tuple(
    col for unit in UNITS for col in (f"h_vs_a_{unit}", f"a_vs_h_{unit}", f"net_{unit}")
)


def _load_error_audit():
    spec = importlib.util.spec_from_file_location(
        "audit_model_only_errors", ROOT / "scripts" / "audit_model_only_errors.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AUDIT = _load_error_audit()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def pbp_vintage_id(file_hashes: dict[int, str]) -> str:
    seasons = sorted(file_hashes)
    payload = "\n".join(f"{s}:{file_hashes[s]}" for s in seasons)
    digest = hashlib.sha256(payload.encode()).hexdigest()[:16]
    return f"nflverse-pbp-{seasons[0]}-{seasons[-1]}-{digest}"


def unit_columns_computed() -> list[str]:
    cols: list[str] = []
    for unit in UNITS:
        cols += [
            f"h_off_{unit}",
            f"a_off_{unit}",
            f"h_def_{unit}",
            f"a_def_{unit}",
            f"h_vs_a_{unit}",
            f"a_vs_h_{unit}",
            f"net_{unit}",
            f"h_off_{unit}_rank",
            f"a_off_{unit}_rank",
            f"h_def_{unit}_rank",
            f"a_def_{unit}_rank",
        ]
    return cols


def inventory_features(feature_table_columns: list[str] | None = None) -> dict:
    """Exact LightGBM inventory versus columns computed by ``build_features``."""
    fp = FeatureParams()
    consumed = feature_columns(include_market=False)
    consumed_mkt = feature_columns(include_market=True)
    computed_units = unit_columns_computed()
    consumed_set = set(consumed)
    computed_not_consumed = [c for c in computed_units if c not in consumed_set]
    extra_computed = []
    if feature_table_columns is not None:
        extra_computed = [
            c
            for c in feature_table_columns
            if c not in consumed_set
            and c
            not in {
                "game_id",
                "season",
                "home_team",
                "away_team",
                "kickoff_utc",
                "played",
                "result",
                "total",
                "home_score",
                "away_score",
                "h_qb_id",
                "a_qb_id",
                "spread_line",
                "total_line",
                "home_moneyline",
                "away_moneyline",
                "weather_known",
            }
        ]
    missing_consumed = [c for c in UNIT_LGBM_COLS if c not in consumed_set]
    if missing_consumed:
        raise SystemExit(f"expected unit columns missing from LightGBM: {missing_consumed}")
    if set(LGBM_GROUPS["pass_game"] + LGBM_GROUPS["rush_game"] + LGBM_GROUPS["efficiency"]) != set(
        UNIT_LGBM_COLS
    ):
        raise SystemExit("LGBM_GROUPS unit partition drifted from feature_columns")
    return {
        "source_files": [
            "src/ensemblitz/features/build.py",
            "src/ensemblitz/features/ratings.py",
            "src/ensemblitz/data/load.py",
            "src/ensemblitz/explain.py",
        ],
        "units": list(UNITS),
        "lookback": {
            "team_rating": "DecayedMean, one state per team and unit",
            "decay_per_game": fp.decay,
            "season_keep": fp.season_keep,
            "prior_pass_pseudo_plays": fp.prior_pass,
            "prior_rush_pseudo_plays": fp.prior_rush,
            "prior_sr_pseudo_plays": fp.prior_sr,
            "success_rate_centre": 0.45,
            "opponent_adjustment": (
                "offense update uses observed EPA or success minus the opponent defense "
                "rating before the game; defense update uses observed minus the opponent "
                "offense rating before the game"
            ),
            "batching": "features of a (season, week) batch use state from earlier batches only",
            "single_horizon": True,
            "home_away_split": False,
        },
        "qb_lookback": {
            "decay_per_update": fp.qb_decay,
            "prior_pseudo_dropbacks": fp.qb_prior,
            "season_keep": fp.qb_keep,
            "prior_mean": 0.0,
        },
        "lgbm_market_free_columns": consumed,
        "lgbm_market_columns_added": [c for c in consumed_mkt if c not in consumed_set],
        "lgbm_groups": {k: list(v) for k, v in LGBM_GROUPS.items()},
        "unit_columns_consumed_by_lgbm": list(UNIT_LGBM_COLS),
        "unit_columns_computed_not_consumed": computed_not_consumed,
        "other_computed_not_consumed": extra_computed,
        "team_games_fields_used": [
            "n_pass",
            "n_rush",
            "epa_pass",
            "epa_rush",
            "succ",
        ],
        "team_games_fields_unused_by_features": ["drives", "td_drives", "fg_drives"],
        "pbp_columns_downloaded_unused_by_unit_ratings": ["sack", "play_type", "qb_dropback"],
        "not_represented": [
            {
                "family": "raw_unit_ratings",
                "detail": (
                    "h_off_*, a_off_*, h_def_*, a_def_* and league ranks are computed for "
                    "the site and explanations, then dropped from feature_columns. LightGBM "
                    "sees only the two matchup diffs and their difference, per unit."
                ),
                "redundant_with_current_lgbm": False,
            },
            {
                "family": "success_rate",
                "detail": "Already consumed as the sr unit (h_vs_a_sr, a_vs_h_sr, net_sr).",
                "redundant_with_current_lgbm": True,
            },
            {
                "family": "pass_epa_and_rush_epa",
                "detail": (
                    "Already consumed as opponent-adjusted decayed pass and rush matchups. "
                    "A second copy of the same DecayedMean ratings is redundant."
                ),
                "redundant_with_current_lgbm": True,
            },
            {
                "family": "special_teams_epa",
                "detail": "aggregate_pbp drops special==1 plays; no kicking or return rating.",
                "redundant_with_current_lgbm": False,
            },
            {
                "family": "explosives_pressure_third_down_red_zone_pace_pass_rate",
                "detail": (
                    "Not in team_games aggregates used by build_features. Matchup Card v2 "
                    "lists these as needing a prior data-source audit."
                ),
                "redundant_with_current_lgbm": False,
            },
            {
                "family": "drive_td_fg_rates",
                "detail": "drives, td_drives and fg_drives are aggregated and unused.",
                "redundant_with_current_lgbm": False,
            },
            {
                "family": "sack_rate",
                "detail": "sack is downloaded in PBP_COLS and unused by unit ratings.",
                "redundant_with_current_lgbm": False,
            },
            {
                "family": "second_lookback_or_home_away_split",
                "detail": "One decay (0.92) and no home/away split of unit ratings.",
                "redundant_with_current_lgbm": False,
            },
        ],
        "algebra": {
            "h_vs_a_u": "h_off_u - a_def_u",
            "a_vs_h_u": "a_off_u - h_def_u",
            "net_u": "h_vs_a_u - a_vs_h_u",
            "net_is_linear_in_the_two_matchup_diffs": True,
        },
    }


def scoring_frame() -> pd.DataFrame:
    full = B.load_cache()
    market = full[["game_id", "market_prob"]]
    inputs = full.drop(columns=[c for c in AUDIT.MARKET_SIDE_COLS if c in full.columns])
    wf = AUDIT.walk_forward_model_only(inputs)
    d = wf[wf["season"].between(C.FIRST_BACKTEST_SEASON, C.LAST_BACKTEST_SEASON)]
    d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]
    d = d.dropna(subset=["model_only_prob", "result"])
    p = d["model_only_prob"].to_numpy(float)
    d = d[np.isfinite(p) & (p >= 0) & (p <= 1) & (d["result"].to_numpy(float) != 0)]
    d = d.merge(market, on="game_id", how="left", validate="one_to_one").reset_index(drop=True)
    if d["market_prob"].isna().any():
        raise SystemExit("frame rows without a market probability")
    if len(d) != EXPECTED_N:
        raise SystemExit(f"scoring frame n={len(d)} (expected {EXPECTED_N})")
    return d[["game_id", "season", "week", "result", "model_only_prob", "market_prob"]]


def qb_masks(
    frame: pd.DataFrame, labels: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    d = frame.merge(labels, on="game_id", how="left", validate="one_to_one")
    if len(d) != len(frame):
        raise SystemExit("QB label join lost games")
    hc = d["h_qb_change"].to_numpy(float)
    ac = d["a_qb_change"].to_numpy(float)
    known = ~(np.isnan(hc) | np.isnan(ac))
    change = known & ((hc == 1) | (ac == 1))
    stable = known & (hc == 0) & (ac == 0)
    if int(change.sum() + stable.sum()) != len(frame) or not bool(known.all()):
        raise SystemExit("QB starter-change labels incomplete on the scoring frame")
    return change, stable, d


def attach_unit_metrics(frame: pd.DataFrame, feats: pd.DataFrame) -> pd.DataFrame:
    cols = ["game_id", *unit_columns_computed(), "week"]
    missing = [c for c in cols if c not in feats.columns]
    if missing:
        raise SystemExit(f"feature table missing unit columns: {missing}")
    out = frame.merge(feats[cols], on=["game_id", "week"], how="left", validate="one_to_one")
    if out["net_pass"].isna().any():
        raise SystemExit("unit feature join lost games")
    out["pass_rush_gap"] = (out["net_pass"] - out["net_rush"]).abs()
    out["mismatch_l1"] = out["net_pass"].abs() + out["net_rush"].abs() + out["net_sr"].abs()
    out["off_def_rank_div"] = 0.5 * (
        (out["h_off_pass_rank"] - out["h_def_pass_rank"]).abs()
        + (out["a_off_pass_rank"] - out["a_def_pass_rank"]).abs()
    )
    out["pass_matchup_abs"] = out["net_pass"].abs()
    out["rush_matchup_abs"] = out["net_rush"].abs()
    out["sr_matchup_abs"] = out["net_sr"].abs()
    return out


def median_split(values: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    base = np.asarray(mask, bool)
    v = np.asarray(values, float)
    med = float(np.median(v[base]))
    high = base & (v >= med)
    low = base & (v < med)
    return high, low, med


def slice_table(fr: AUDIT.Frame, specs: dict[str, np.ndarray]) -> dict:
    return {name: fr.stats(mask) for name, mask in specs.items()}


def spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3:
        return None
    rx = pd.Series(x).rank().to_numpy(float)
    ry = pd.Series(y).rank().to_numpy(float)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def residual_correlations(fr: AUDIT.Frame, metrics: pd.DataFrame, mask: np.ndarray) -> dict:
    idx = np.asarray(mask, bool)
    excess = fr.diff[idx]
    out = {}
    for name in (
        "pass_rush_gap",
        "mismatch_l1",
        "off_def_rank_div",
        "pass_matchup_abs",
        "rush_matchup_abs",
        "sr_matchup_abs",
        "net_pass",
        "net_rush",
        "net_sr",
    ):
        out[name] = {
            "spearman_vs_excess_ll": spearman(metrics.loc[idx, name].to_numpy(float), excess),
            "n": int(idx.sum()),
        }
    return out


def feature_self_check(
    games: pd.DataFrame, team_games: pd.DataFrame, qb_games: pd.DataFrame
) -> dict:
    """Perturb unit inputs from three cuts on; earlier unit features must not move."""
    base = build_features(games, team_games, qb_games)
    cols = unit_columns_computed()
    checked = 0
    for cut in ((2019, 5), (2021, 1), (2023, 10)):
        later_g = (games["season"] > cut[0]) | (
            (games["season"] == cut[0]) & (games["week"] >= cut[1])
        )
        later_ids = set(games.loc[later_g, "game_id"])
        tg = team_games.copy()
        tg.loc[tg["game_id"].isin(later_ids), ["epa_pass", "epa_rush", "succ"]] *= 3.0
        qg = qb_games.copy()
        alt = build_features(games, tg, qg)
        early_ids = set(games.loc[~later_g, "game_id"])
        a = base[base["game_id"].isin(early_ids)].sort_values("game_id")
        b = alt[alt["game_id"].isin(early_ids)].sort_values("game_id")
        pd.testing.assert_series_equal(
            a["game_id"].reset_index(drop=True), b["game_id"].reset_index(drop=True)
        )
        for col in cols:
            if not np.allclose(a[col].to_numpy(float), b[col].to_numpy(float), equal_nan=True):
                raise SystemExit(f"unit feature leak at cut {cut}: {col}")
        checked += len(a)
    return {
        "cuts": [[2019, 5], [2021, 1], [2023, 10]],
        "rows_compared": int(checked),
        "passed": True,
    }


def verify_pbp_vintage() -> dict:
    manifest = json.loads(MANIFEST.read_text())
    hashes = {}
    mismatches = []
    for row in manifest["seasons"]:
        season = int(row["season"])
        path = C.RAW_DIR / f"pbp_{season}.parquet"
        got = sha256_file(path)
        hashes[season] = got
        if got != row["file_sha256"]:
            mismatches.append(season)
    vintage = pbp_vintage_id(hashes)
    if mismatches or vintage != EXPECTED_VINTAGE or manifest["pbp_vintage_id"] != EXPECTED_VINTAGE:
        raise SystemExit(
            f"PBP vintage mismatch: got {vintage}, expected {EXPECTED_VINTAGE}, "
            f"file mismatches {mismatches}"
        )
    return {
        "pbp_vintage_id": vintage,
        "manifest_pbp_vintage_id": manifest["pbp_vintage_id"],
        "pbp_file_sha256": {str(k): v for k, v in hashes.items()},
        "matches_adopted_manifest": True,
    }


def clean(obj: object) -> object:
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if not math.isfinite(float(obj)) else float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def recommendation(slices: dict, inventory: dict) -> dict:
    stable = slices["qb"]["stable_qb_matchup"]
    change = slices["qb"]["qb_starter_change_either_team"]
    high = slices["stable_unit"]["mismatch_l1_high"]
    low = slices["stable_unit"]["mismatch_l1_low"]
    pr_high = slices["stable_unit"]["pass_rush_gap_high"]
    pr_low = slices["stable_unit"]["pass_rush_gap_low"]
    od_high = slices["stable_unit"]["off_def_rank_div_high"]
    od_low = slices["stable_unit"]["off_def_rank_div_low"]
    concentrated = (
        high["delta_log_loss"] > low["delta_log_loss"] + 0.005
        or pr_high["delta_log_loss"] > pr_low["delta_log_loss"] + 0.005
        or od_high["delta_log_loss"] > od_low["delta_log_loss"] + 0.005
    )
    remaining_material = stable["delta_log_loss"] > 0.010 and (
        stable["ci_95_low"] is not None and stable["ci_95_low"] > 0
    )
    same_family = [
        row["family"] for row in inventory["not_represented"] if row["redundant_with_current_lgbm"]
    ]
    new_family = [
        row["family"]
        for row in inventory["not_represented"]
        if not row["redundant_with_current_lgbm"]
    ]
    if remaining_material and concentrated:
        verdict = "CONDITIONAL_GO_NONREDUNDANT_ONLY"
        reason = (
            "Stable-QB excess remains material and concentrates in at least one unit-mismatch "
            "slice. A P3.2 pre-registration is justified only for families LightGBM does not "
            "already consume. Another copy of pass/rush/success matchup diffs is redundant."
        )
    elif remaining_material and not concentrated:
        verdict = "NO_GO_SAME_UNIT_FAMILY"
        reason = (
            "Stable-QB excess remains material, but it is not concentrated in pass/rush, "
            "mismatch, or offense-defense slices built from ratings LightGBM already sees. "
            "That pattern is saturation of the current unit family, not a missing EPA/SR input. "
            "A later experiment would need a non-redundant family and its own overlap check."
        )
    else:
        verdict = "NO_GO"
        reason = (
            "The remaining stable-QB excess is too small or not distinguishable from zero "
            "to justify a P3.2 unit-strength experiment on this frame."
        )
    return {
        "verdict": verdict,
        "reason": reason,
        "stable_qb_delta_log_loss": stable["delta_log_loss"],
        "qb_change_delta_log_loss": change["delta_log_loss"],
        "stable_excess_concentrated_in_unit_mismatch": concentrated,
        "redundant_families": same_family,
        "nonredundant_candidate_families": new_family,
        "gate_note": (
            "This Entry Gate 2 audit does not authorize a model fit. Any later P3.2 arm still "
            "needs a closed pre-registration and the #43 gate: 95% CI upper bound < 0 and "
            "Holm p < 0.05 on n = 2,133."
        ),
    }


def build_report() -> dict:
    cache_sha = sha256_file(CACHE)
    if cache_sha != EXPECTED_CACHE_SHA256:
        raise SystemExit(f"cache SHA-256 {cache_sha} != adopted {EXPECTED_CACHE_SHA256}")
    vintage = verify_pbp_vintage()
    tables = {
        "schedules": C.RAW_DIR / "schedules.parquet",
        "team_games": C.PROC_DIR / "team_games.parquet",
        "qb_games": C.PROC_DIR / "qb_games.parquet",
    }
    for path in tables.values():
        if not path.is_file():
            raise SystemExit(f"missing {path}: run `ensemblitz update --last 2025` first")

    frame = scoring_frame()
    fr = AUDIT.Frame(frame)
    sched = load.load_schedules()
    sched = sched[sched["season"] >= C.FIRST_SEASON]
    team_games, qb_games = load.load_team_games()
    labels = AUDIT.pregame_labels(sched, qb_games)
    label_check = AUDIT.label_self_check(sched, qb_games, labels)
    change, stable, labeled = qb_masks(frame, labels)

    feats = make_features()
    inventory = inventory_features(list(feats.columns))
    metrics = attach_unit_metrics(labeled, feats)
    feat_check = feature_self_check(
        sched[sched["season"] >= C.FIRST_SEASON].reset_index(drop=True),
        team_games,
        qb_games,
    )

    high_m, low_m, med_m = median_split(metrics["mismatch_l1"].to_numpy(float), stable)
    high_pr, low_pr, med_pr = median_split(metrics["pass_rush_gap"].to_numpy(float), stable)
    high_od, low_od, med_od = median_split(metrics["off_def_rank_div"].to_numpy(float), stable)
    week = metrics["week"].to_numpy(int)

    slices = {
        "overall": fr.stats(np.ones(fr.n, bool)),
        "qb": slice_table(
            fr,
            {
                "qb_starter_change_either_team": change,
                "stable_qb_matchup": stable,
            },
        ),
        "stable_timing": slice_table(
            fr,
            {f"stable_{name}": stable & (week >= lo) & (week <= hi) for name, lo, hi in TIMING},
        ),
        "stable_unit": slice_table(
            fr,
            {
                "mismatch_l1_high": high_m,
                "mismatch_l1_low": low_m,
                "pass_rush_gap_high": high_pr,
                "pass_rush_gap_low": low_pr,
                "off_def_rank_div_high": high_od,
                "off_def_rank_div_low": low_od,
            },
        ),
        "stable_unit_thresholds": {
            "mismatch_l1_median": med_m,
            "pass_rush_gap_median": med_pr,
            "off_def_rank_div_median": med_od,
            "split_rule": "median on the stable-QB slice; high is value >= median",
        },
        "stable_correlations": residual_correlations(fr, metrics, stable),
    }
    rec = recommendation(slices, inventory)
    if sha256_file(CACHE) != cache_sha:
        raise SystemExit("baseline_components.parquet changed during the audit")
    dirty = git(
        "status",
        "--porcelain",
        "--",
        "src",
        "models",
        "predictions",
        "results",
        "reports/baseline_components.parquet",
        "reports/pbp_closed_hashes.json",
        "pit",
    )
    return {
        "provenance": {
            "experiment_id": "P3.2-entry-gate-2",
            "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repository_commit_sha": git("rev-parse", "HEAD"),
            "origin_main_sha": git("rev-parse", "origin/main"),
            "protected_inputs_clean": dirty == "",
            "baseline_components_sha256": cache_sha,
            "pbp_vintage_id": vintage["pbp_vintage_id"],
            "pbp_file_sha256": vintage["pbp_file_sha256"],
            "schedules_sha256": sha256_file(tables["schedules"]),
            "team_games_sha256": sha256_file(tables["team_games"]),
            "qb_games_sha256": sha256_file(tables["qb_games"]),
            "schedules_rows": int(len(pd.read_parquet(tables["schedules"]))),
            "uv_lock_sha256": sha256_file(ROOT / "uv.lock"),
            "bootstrap": {
                "n_reps": N_BOOT,
                "seed": SEED,
                "block_weeks": BLOCK_WEEKS,
                "scheme": "stratified within season, contiguous 2-week blocks, paired differences",
            },
            "qb_label_source": (
                "scripts/audit_model_only_errors.py::pregame_labels, same realized-starter "
                "definition as GitHub #40"
            ),
            "model_only_source": (
                "reports/baseline_components.parquet restacked with walk_forward_model_only; "
                "market columns dropped before the stack"
            ),
            "odds_api_calls": 0,
        },
        "parity": {
            "n": fr.n,
            "model_only_log_loss": float(fr.ll_m.mean()),
            "market_log_loss": float(fr.ll_k.mean()),
            "delta_log_loss": float(fr.diff.mean()),
        },
        "inventory": inventory,
        "label_self_check": label_check,
        "unit_feature_self_check": feat_check,
        "total_excess_ll": fr.total_excess,
        "slices": slices,
        "recommendation": rec,
        "command": "python scripts/diag_p3_2_feature_overlap.py",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    report = clean(build_report())
    text = json.dumps(report, indent=1, allow_nan=False) + "\n"
    if args.no_write:
        print(json.dumps(report["recommendation"], indent=1))
        print(json.dumps(report["parity"], indent=1))
        return
    JSON_OUT.write_text(text)
    rec = report["recommendation"]
    overall = report["slices"]["overall"]
    stable = report["slices"]["qb"]["stable_qb_matchup"]
    change = report["slices"]["qb"]["qb_starter_change_either_team"]
    print(f"wrote {JSON_OUT.relative_to(ROOT)}")
    print(
        f"n={report['parity']['n']} delta={overall['delta_log_loss']:+.4f} "
        f"CI=[{overall['ci_95_low']:+.4f}, {overall['ci_95_high']:+.4f}]"
    )
    print(
        f"qb_change n={change['n']} delta={change['delta_log_loss']:+.4f} "
        f"share={change['share_of_total_excess_ll']:.3f}"
    )
    print(
        f"stable_qb n={stable['n']} delta={stable['delta_log_loss']:+.4f} "
        f"share={stable['share_of_total_excess_ll']:.3f}"
    )
    print(f"verdict={rec['verdict']}")


if __name__ == "__main__":
    main()
