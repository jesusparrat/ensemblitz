# Baseline wild-card 14 audit (read-only)

Read-only reconciliation of the 14 wild-card games that the frozen baseline
scoring frame admits from 2018-2020. Nothing in this file authorizes a cache
rewrite, a gate change, or a merge.

## Verdict

**Keep the frozen baseline untouched.** Schedule a versioned v2 baseline after
the 2026 season if the scoring population should become true regular season only.

The 14 rows are genuine `WC` games (4 in 2018, 4 in 2019, 6 in 2020). They are
not misclassified regular-season games. The scoring frame has no other non-`REG`
rows. Ties in the `week <= 18` window: 8 (all `REG`).

## Why the 14 games enter the cache score

REG_ID is ^\d{4}_\d{2}_ and matches every nflverse game_id. week <= 18 is regular season only from 2021. In 2018-2020 week 18 is WC.

- Cache rows: 2761; unmatched schedules: 0.
- Scoring frame n: 2133 (SHA-256 `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`).
- True regular-season decided games: 2119.
- Non-`REG` rows kept in the cache for training: 122.

## Provenance

- repository commit: `eb3a814b7d858e4b2cf810ab819d6a1811000dd6`
- PBP vintage: `nflverse-pbp-2015-2025-2ba7582de4753104`
- `reports/baseline_components.parquet` SHA-256: `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`
- schedules source: `local_cache`
- schedules SHA-256: `ce8d6a452d0d89848991faf382dca7d0a3c48a85e8d4021086de853625877077` (3300 rows)
- Phase B schedules SHA-256: `8e1e8f0c92348bd0168cd484343c29f883e557aa1a9c4780c98d4e7d76fdf815` (3300 rows)
- Odds API calls: `0`
- protected hashes unchanged: `true`

The schedules bytes on this machine differ from the Phase B pin because 2026
schedule rows moved after that adoption. Historical `game_type` for 2018-2025
is taken from the schedules table used in this run.

## The 14 games

| game_id | season | week | type | away | home | result | model_only | ens | market |
|---|---:|---:|---|---|---|---:|---:|---:|---:|
| `2018_18_IND_HOU` | 2018 | 18 | WC | IND | HOU | -14.0 | 0.5586 | 0.5543 | 0.5399 |
| `2018_18_LAC_BAL` | 2018 | 18 | WC | LAC | BAL | -6.0 | 0.6024 | 0.6089 | 0.5933 |
| `2018_18_PHI_CHI` | 2018 | 18 | WC | PHI | CHI | -1.0 | 0.6479 | 0.7120 | 0.7086 |
| `2018_18_SEA_DAL` | 2018 | 18 | WC | SEA | DAL | 2.0 | 0.5330 | 0.5867 | 0.5844 |
| `2019_18_BUF_HOU` | 2019 | 18 | WC | BUF | HOU | 3.0 | 0.5798 | 0.5814 | 0.5758 |
| `2019_18_MIN_NO` | 2019 | 18 | WC | MIN | NO | -6.0 | 0.7134 | 0.7571 | 0.7573 |
| `2019_18_SEA_PHI` | 2019 | 18 | WC | SEA | PHI | -8.0 | 0.5938 | 0.5399 | 0.5306 |
| `2019_18_TEN_NE` | 2019 | 18 | WC | TEN | NE | -7.0 | 0.6768 | 0.6703 | 0.6640 |
| `2020_18_BAL_TEN` | 2020 | 18 | WC | BAL | TEN | -7.0 | 0.4463 | 0.3796 | 0.3707 |
| `2020_18_CHI_NO` | 2020 | 18 | WC | CHI | NO | 12.0 | 0.8134 | 0.8331 | 0.8216 |
| `2020_18_CLE_PIT` | 2020 | 18 | WC | CLE | PIT | -11.0 | 0.6134 | 0.6693 | 0.6861 |
| `2020_18_IND_BUF` | 2020 | 18 | WC | IND | BUF | 3.0 | 0.6873 | 0.7423 | 0.7425 |
| `2020_18_LA_SEA` | 2020 | 18 | WC | LA | SEA | -10.0 | 0.6474 | 0.6184 | 0.6163 |
| `2020_18_TB_WAS` | 2020 | 18 | WC | TB | WAS | -8.0 | 0.2372 | 0.1817 | 0.2049 |

## Scoring impact: n = 2,133 versus n = 2,119

| population | source | n | accuracy | Brier | log loss | intercept | slope |
|---|---|---:|---:|---:|---:|---:|---:|
| full 2133 | model_only | 2133 | 0.6465 | 0.2213 | 0.6337 | -0.0501 | 0.9332 |
| full 2133 | ens | 2133 | 0.6634 | 0.2116 | 0.6111 | -0.0363 | 0.9914 |
| full 2133 | market | 2133 | 0.6643 | 0.2111 | 0.6097 | -0.0641 | 1.0564 |
| REG only 2119 | model_only | 2119 | 0.6479 | 0.2209 | 0.6328 | -0.0420 | 0.9364 |
| REG only 2119 | ens | 2119 | 0.6649 | 0.2111 | 0.6101 | -0.0274 | 0.9955 |
| REG only 2119 | market | 2119 | 0.6659 | 0.2106 | 0.6087 | -0.0553 | 1.0607 |
| WC only 14 | model_only | 14 | 0.4286 | 0.2852 | 0.7625 | -1.7053 | 1.5582 |
| WC only 14 | ens | 14 | 0.4286 | 0.2819 | 0.7570 | -1.8986 | 1.6481 |
| WC only 14 | market | 14 | 0.4286 | 0.2802 | 0.7546 | -1.8431 | 1.6088 |

Delta is regular-season only minus the full 2,133-game frame.

| source | Δ accuracy | Δ Brier | Δ log loss | Δ intercept | Δ slope |
|---|---:|---:|---:|---:|---:|
| model_only | +0.0014 | -0.0004 | -0.0009 | +0.0081 | +0.0032 |
| ens | +0.0016 | -0.0005 | -0.0010 | +0.0089 | +0.0041 |
| market | +0.0016 | -0.0005 | -0.0010 | +0.0088 | +0.0043 |

## Deltas versus closing market

Paired 2-week block bootstrap within season, 10,000 reps, seed 20260.
A zero empirical exceedance count is written `p < 0.0001`.

| population | source minus market | Δ log loss | 95% CI | p | Δ Brier | 95% CI | p |
|---|---|---:|---|---|---:|---|---|
| full 2133 | model_only | +0.0240 | [+0.0166, +0.0316] | <0.0001 | +0.0103 | [+0.0069, +0.0137] | <0.0001 |
| full 2133 | ens | +0.0014 | [-0.0001, +0.0029] | 0.0748 | +0.0005 | [-0.0002, +0.0011] | 0.1330 |
| REG only 2119 | model_only | +0.0241 | [+0.0167, +0.0318] | <0.0001 | +0.0103 | [+0.0070, +0.0137] | <0.0001 |
| REG only 2119 | ens | +0.0014 | [-0.0001, +0.0029] | 0.0774 | +0.0005 | [-0.0002, +0.0011] | 0.1394 |

## Per-season differences, 2018-2020

| season | n full | n REG | model_only LL full | model_only LL REG | ens LL full | ens LL REG | market LL full | market LL REG |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2018 | 258 | 254 | 0.6327 | 0.6293 | 0.6184 | 0.6142 | 0.6150 | 0.6111 |
| 2019 | 259 | 255 | 0.6424 | 0.6375 | 0.6230 | 0.6177 | 0.6189 | 0.6136 |
| 2020 | 261 | 255 | 0.6166 | 0.6176 | 0.5882 | 0.5894 | 0.5891 | 0.5901 |

## Training versus scoring

The 14 games are scored and they also enter later walk-forward pools. This is not a scoring-only leak.

- Cache keeps playoff rows: `true`.
- Walk-forward pool filters `game_type`: `false`.
- Component training filters `game_type`: `false`.
- Later scored regular-season games after the 2018 wild-card week: 1865.
- Restack that drops the 14 rows from the cache changes `model_only` on 1865 later regular-season games (max abs 0.005602).
- Same restack changes `ens` on 1865 games (max abs 0.005188).
- 2018 regular-season predictions stay unchanged when the 14 rows leave the stacker: 254 games.

Dropping the 14 rows removes them from later stacker pools. Component columns stay at cached values, so this isolates stacker consumption, not a full Elo/Kalman/LightGBM refit.

## Filter hits (`week <= 18`, `REG_ID`, similar proxies)

| path | line | class | text |
|---|---:|---|---|
| `src/ensemblitz/backtest.py` | 70 | evaluation | `reg = test[test["week"] <= 18]` |
| `src/ensemblitz/baseline.py` | 36 | labeling | `REG_ID = r"^\d{4}_\d{2}_"` |
| `src/ensemblitz/baseline.py` | 143 | evaluation | `if season < first or week > 18:` |
| `src/ensemblitz/baseline.py` | 197 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(REG_ID)].dropna(` |
| `src/ensemblitz/baseline.py` | 209 | evaluation | `target = target[target["week"].le(18) & target["game_id"].str.contains(REG_ID)].copy()` |
| `src/ensemblitz/baseline.py` | 707 | evaluation | `d = scoring_frame(wf)` |
| `src/ensemblitz/baseline.py` | 923 | evaluation | `d = scoring_frame(wf)` |
| `src/ensemblitz/impact.py` | 27 | harmless | `WEEKS_PER_SEASON = 18` |
| `src/ensemblitz/impact.py` | 73 | harmless | `return (season - SEASON0) * WEEKS_PER_SEASON + week` |
| `src/ensemblitz/impact.py` | 158 | evaluation | `d = inj[inj["week"] <= WEEKS_PER_SEASON].copy()` |
| `src/ensemblitz/impact.py` | 224 | evaluation | `if season < first_season or season > last_season or week > WEEKS_PER_SEASON:` |
| `src/ensemblitz/phase1.py` | 121 | evaluation | `if season < FIRST_FIT or week > 18:` |
| `src/ensemblitz/phase1.py` | 301 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]` |
| `src/ensemblitz/sim/pbp_eval.py` | 144 | evaluation | `games = games[games["week"] <= 18].dropna(` |
| `scripts/audit_e2_margin_model.py` | 258 | evaluation | `d = wf[wf["played"] & wf["result"].notna() & (wf["week"] <= 18)]` |
| `scripts/audit_e2_margin_model.py` | 259 | labeling | `return d[d["game_id"].str.contains(B.REG_ID)]` |
| `scripts/audit_e2_margin_model.py` | 439 | evaluation | `if season < first or week > 18:` |
| `scripts/audit_e2_margin_model.py` | 466 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)].dropna(` |
| `scripts/audit_model_only_errors.py` | 172 | evaluation | `if season < first or week > 18:` |
| `scripts/audit_model_only_errors.py` | 193 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]` |
| `scripts/audit_model_only_errors.py` | 921 | evaluation | `frame = scoring_frame()` |
| `scripts/audit_p3_1_qb_valuation.py` | 525 | evaluation | `if season < first or week > 18:` |
| `scripts/audit_p3_1_qb_valuation.py` | 541 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)].dropna(` |
| `scripts/audit_p3_1_qb_valuation.py` | 564 | evaluation | `return scoring_frame(walk_forward_model_only(d))` |
| `scripts/audit_p3_1_qb_valuation.py` | 806 | evaluation | `& (sides["week"] <= 18)` |
| `scripts/audit_p3_1_qb_valuation.py` | 807 | labeling | `& sides["game_id"].str.contains(B.REG_ID)` |
| `scripts/audit_p3_1_qb_valuation.py` | 829 | labeling | `"(same REG_ID filter as the scoring frame). That window includes tied games "` |
| `scripts/audit_p3_1_qb_valuation.py` | 1392 | evaluation | `cache_frame = lab_mod.scoring_frame()` |
| `scripts/audit_pr5b_calibration.py` | 143 | evaluation | `ev = B.scoring_frame(df).copy()` |
| `scripts/diag_matchup_signals_audit.py` | 1184 | evaluation | `frame = P32.scoring_frame()` |
| `scripts/diag_p3_2_feature_overlap.py` | 264 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]` |
| `scripts/diag_p3_2_feature_overlap.py` | 505 | evaluation | `frame = scoring_frame()` |
| `scripts/diag_pbp_vintage_phase_a.py` | 271 | evaluation | `if season < C.FIRST_BACKTEST_SEASON or week > 18:` |
| `scripts/diag_pbp_vintage_phase_a.py` | 292 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]` |
| `scripts/diag_pbp_vintage_phase_b_prep.py` | 649 | evaluation | `c_score = B.scoring_frame(cached_wf)` |
| `scripts/diag_pbp_vintage_phase_b_prep.py` | 650 | evaluation | `f_score = B.scoring_frame(fresh_wf)` |
| `scripts/diag_weather_ablation.py` | 276 | evaluation | `scored = B.scoring_frame(walked)` |
| `scripts/diag_weather_imputation.py` | 363 | evaluation | `if season < C.FIRST_BACKTEST_SEASON or week > 18:` |
| `scripts/diag_weather_imputation.py` | 381 | evaluation | `d = d[d["played"] & (d["week"] <= 18) & d["game_id"].str.contains(B.REG_ID)]` |
| `scripts/diag_weather_imputation.py` | 459 | evaluation | `base = scoring_frame(control)[cols].rename(columns={"model_only_prob": "p_v0"})` |
| `scripts/diag_weather_imputation.py` | 460 | evaluation | `s = scoring_frame(arm_s)[cols].rename(columns={"model_only_prob": "p_s"})` |
| `scripts/diag_weather_imputation.py` | 461 | evaluation | `d = scoring_frame(arm_d)[cols].rename(columns={"model_only_prob": "p_d"})` |
| `tests/test_baseline.py` | 64 | evaluation | `assert folds and all(f["season"] >= 2018 and f["week"] <= 18 for f in folds)` |
| `tests/test_baseline.py` | 120 | evaluation | `d = B.scoring_frame(wf)` |
| `tests/test_baseline.py` | 160 | evaluation | `d = B.scoring_frame(wf)` |
| `tests/test_baseline.py` | 242 | evaluation | `d = wf[(wf["season"] >= 2018) & (wf["week"] <= 18)].copy()` |

## Readers of `reports/baseline_components.parquet`

| path | kind |
|---|---|
| `AGENTS.md` | other |
| `docs/ROADMAP.md` | report |
| `docs/audit/e2-margin-model.md` | report |
| `docs/audit/matchup-signals-audit.md` | report |
| `docs/audit/model-only-error-decomposition.md` | report |
| `docs/audit/p3-1-qb-valuation.md` | report |
| `docs/audit/p3-2-feature-overlap-residuals.md` | report |
| `docs/audit/pbp-vintage-phase-a.md` | report |
| `docs/audit/pbp-vintage-phase-b-prep.md` | report |
| `docs/audit/pbp-vintage-phase-b.md` | report |
| `docs/audit/pr2-statistical-audit.md` | report |
| `docs/audit/pr5b-calibration-experiment.md` | report |
| `docs/audit/weather-ablation.md` | report |
| `docs/audit/weather-imputation.md` | report |
| `docs/audit/weather-temporal-validity.md` | report |
| `reports/BASELINE.md` | report |
| `reports/e2_margin_model_summary.json` | report |
| `reports/matchup_signals_audit.json` | report |
| `reports/model_only_error_decomposition.json` | report |
| `reports/p3_1_qb_valuation.json` | report |
| `reports/p3_2_feature_overlap_residuals.json` | report |
| `reports/pbp_closed_hashes.json` | report |
| `reports/weather_ablation.json` | report |
| `reports/weather_temporal_validity.json` | report |
| `scripts/audit_e2_margin_model.py` | script |
| `scripts/audit_model_only_errors.py` | script |
| `scripts/audit_p3_1_qb_valuation.py` | script |
| `scripts/audit_pr2.py` | script |
| `scripts/audit_pr5b_calibration.py` | script |
| `scripts/check_baseline.py` | script |
| `scripts/diag_matchup_signals_audit.py` | script |
| `scripts/diag_p3_2_feature_overlap.py` | script |
| `scripts/diag_pbp_vintage_phase_a.py` | script |
| `scripts/diag_pbp_vintage_phase_b_prep.py` | script |
| `scripts/diag_weather_ablation.py` | script |
| `scripts/diag_weather_imputation.py` | script |
| `scripts/diag_weather_temporal_validity.py` | script |
| `src/ensemblitz/baseline.py` | src |
| `src/ensemblitz/baseline_report.py` | src |
| `src/ensemblitz/cli.py` | src |
| `src/ensemblitz/phase1.py` | src |
| `src/ensemblitz/sim/pbp_eval.py` | src |
| `tests/test_baseline.py` | test |
| `tests/test_check_baseline.py` | test |
| `tests/test_diag_pbp_vintage_phase_b_prep.py` | test |
| `tests/test_phase1.py` | test |
| `tests/test_pr5b_calibration.py` | test |

## Recommendation

Keep the frozen baseline untouched. Do not regenerate
`reports/baseline_components.parquet`, `reports/baseline_2018_2025.json` or
`reports/BASELINE.md` in this diagnostic. After the 2026 season, a versioned v2
baseline can score `game_type == "REG"` only, pin a new scored-id SHA-256, and
update the gate constants in the same change.

Exact reconciliation wording for `README.md`:

Strict walk-forward over 2,133 decided games in the frozen 2018-2025 baseline score. The scoring filter is week <= 18 plus a game_id regex, so the 2,133 rows include 14 wild-card games from 2018-2020 (4, 4 and 6). True regular-season decided games are 2,119 (2,127 regular-season games played; 8 ties excluded). The frozen cache and gate stay on the 2,133-game population until a versioned v2 baseline after the 2026 season.

Exact reconciliation wording for `reports/BASELINE.md`:

2133 partidos puntuados con el filtro week <= 18 (2018 a 2025, empates fuera). Ese filtro incluye 14 wild-card de 2018-2020 (4, 4 y 6). Temporada regular decidida: 2119 (2127 jugados, 8 empates). El cache y la barrera congelados siguen en n = 2133 hasta una línea base v2 versionada después de la temporada 2026.

This diagnostic does not edit those two files.
