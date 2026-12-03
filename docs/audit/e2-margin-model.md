# P3.0b: E2 margin-model audit (offline, walk-forward)

## 1. Executive verdict

**Primary gate (win-probability log loss): FAIL.** Candidate `stern_normal` minus `current_production` (`model_only`), same single PBP vintage, same 2133 games: -0.0005 (95% CI [-0.0034, +0.0023], 2-week block bootstrap, 10,000 reps, seed 20260). The gate passes only if the upper bound is strictly below 0.0000.

Secondary, non-gating (band probabilities cannot be paired against historical production):

- 11 bands: NLL 2.2598 vs empirical reference 2.2953 (difference -0.0355, CI [-0.0686, +0.0109]); RPS 0.1575 vs 0.1728.
- Legacy 7 bands: NLL 1.7188 vs 1.7549 (difference -0.0361, CI [-0.0697, +0.0109]); RPS 0.1708 vs 0.1877.
- Coherence (sums and home-win identity within 1e-12): exact.

## 2. Walk-forward methodology, PBP vintage provenance and distribution specification

### 2.1 Provenance manifest

- Original `reports/baseline_components.parquet` SHA-256: `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6` (unchanged after the run: True).
- Selected PBP vintage identifier: `nflverse-pbp-2015-2025-af7d6ab19259fb2a` (SHA-256 of the per-season hashes below; retrieval times are excluded from it).
- Repository commit at run time: `0367a8ed47e673f0b43763c271289ec482cfb213`; `origin/main`: `857fce646a50d1cb27679f97cd4e46c6b3f71d5f`; `src/` tree: `218ed79027861a1ef24217af2775d789f9cc873c`.
- `uv.lock` SHA-256: `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b`.
- Model version `0.2.0`; libraries {'nflreadpy': '0.1.5', 'lightgbm': '4.7.0'}.
- Other input `schedules` SHA-256: `16b4483493b0060a882ad77e5c4961f4bbe2c46b9b0ad27c529aaae9fdeb7087`.
- Other input `schedules_history` SHA-256: `b81bd16f57e0f6916d6579f14cb10232606dafe529362da5686fd08f7343dfad`.
- Other input `injuries` SHA-256: `560379465fb710a97c5fa937da27d2de991eac68b4cdf503f3d225596186af4c`.
- Other input `kf_params` SHA-256: `dc2c3ee7f46589d37e0ca2538128d2e9b0db4fba00483db4bb4f9a672404a6bd`.
- Processed `team_games.parquet` / `qb_games.parquet`: Not recorded in the original 2026-12-03 run. The script now hashes data/processed/team_games.parquet and data/processed/qb_games.parquet at runtime and writes team_games_sha256 / qb_games_sha256. This follow-up does not invent those hashes: the Dec 3 processed files were not available on the machine that applied the review fixes.

| Season | Source | Schema hash | SHA-256 | Retrieved (UTC) | File size | Rows |
|---|---|---|---|---|---|---|
| 2015 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` | 2026-12-03T17:41:14Z | 631,716 | 48,122 |
| 2016 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` | 2026-12-03T17:41:14Z | 615,156 | 47,651 |
| 2017 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` | 2026-12-03T17:41:14Z | 611,853 | 47,245 |
| 2018 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` | 2026-12-03T17:41:15Z | 608,162 | 47,109 |
| 2019 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` | 2026-12-03T17:41:15Z | 608,925 | 47,260 |
| 2020 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` | 2026-12-03T17:41:16Z | 612,019 | 47,705 |
| 2021 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` | 2026-12-03T17:41:16Z | 642,038 | 49,922 |
| 2022 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `5036df4554101ba84ba0e18bc9df3e7369d9f6fec9e48c3a7fcc354b582bcc35` | 2026-12-03T17:41:17Z | 635,325 | 49,434 |
| 2023 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` | 2026-12-03T17:41:17Z | 637,977 | 49,665 |
| 2024 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` | 2026-12-03T17:41:18Z | 634,957 | 49,492 |
| 2025 | nflverse `pbp` release via nflreadpy | `ba5748794d754f1c` | `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` | 2026-12-03T17:41:18Z | 638,584 | 48,771 |

`retrieved_at_utc` is the modification time of the local file written at download. Schema hashes are SHA-256 of the parquet column names and types. The full values are in `reports/e2_margin_model_summary.json`.

Model configuration (full detail in the JSON):

- Production `model_only` stack over ['elo', 'kf', 'lgbm'], minimum pool 150 games, probability clip 0.0001, `walk_forward_model_only(first=2017)` (no Ensemble, no ALL_COMPONENTS), warm-up season 2016.
- LightGBM parameters: `{'objective': 'regression', 'n_estimators': 220, 'learning_rate': 0.03, 'num_leaves': 5, 'max_depth': 3, 'min_child_samples': 40, 'subsample': 0.8, 'subsample_freq': 1, 'colsample_bytree': 0.7, 'reg_lambda': 15.0, 'verbose': -1, 'n_jobs': 4, 'random_state': 7}`. Kalman hyper-parameters: stored per season in `models/kf_params.json`.
- Feature generation: `FeatureParams` {'decay': 0.92, 'season_keep': 0.55, 'prior_pass': 150.0, 'prior_rush': 100.0, 'prior_sr': 150.0, 'qb_decay': 0.97, 'qb_prior': 200.0, 'qb_keep': 0.8}; 37 market-free GBM feature columns; PBP columns `download.PBP_COLS` (hash `8b4a0377557e1fdb`).

### 2.2 Single vintage and its limits

Both `current_production` and the candidate come from one `walk_forward_model_only()` call on features rebuilt from the vintage above (market-free LightGBM plus `fit_stack` over `MODEL_COMPONENTS` only; the full market stack is never instantiated). The cached `baseline_components.parquet` was produced earlier and its PBP vintage was not recorded; mixing its predictions with fresh EPA features would put an upstream data revision inside the paired difference. The cache is hashed before and after the run and is never an input to the primary gate or any paired statistic. One clearly labelled, non-gating diagnostic restacks `model_only` from the cache alone with `walk_forward_model_only()` (never `B.gate_metrics` or `B.walk_forward`) to show the size of the upstream vintage effect.

**Reproducibility is not point-in-time fidelity.** Reproducible against the selected frozen retrospective vintage: the hashes above identify the exact bytes. This is NOT historical point-in-time fidelity. nflverse play-by-play, schedules and injury files are retrospective and may have been corrected after each game; no archived point-in-time capture exists for 2015-2025, so no PIT claim is made.

### 2.3 Distribution specification

- **mu**: model_only_margin from walk_forward_model_only(first=2017), fit_stack over MODEL_COMPONENTS only; the ALL_COMPONENTS market stack is never instantiated.
- **mu_mapping**: OLS result ~ a + b * mu on seasons < S (regular season, ties included).
- **sigma**: residual sd (ddof 2) of that mapping on seasons < S; one value per evaluated season.
- **tie_mass**: share of regular-season ties (margin 0) in seasons 2017..S-1; unconditional P(margin = 0).
- **stern_normal**: raw P(M<=x) = Phi((x + 0.5 - mu') / sigma) at integer x; margin 0 replaced by tie_mass and the other bands rescaled by (1 - tie_mass) / (1 - raw P(M=0)).
- **win_probability_unconditional**: P(M > 0) including tie mass in the denominator of 1.
- **win_probability_conditional**: P(M > 0 | M != 0) = P(M > 0) / (1 - tie_mass); the quantity scored against ties-excluded outcomes.
- **skellam**: home/away points lambda_h,a = (kf_total +/- model_only_margin) / 2 (Kalman total, market free), clipped at 0.5; same tie replacement as stern_normal; no fitted dispersion.
- **band_reference**: empirical 11-band frequencies of regular-season margins in seasons 2017..S-1, additive smoothing 0.5; legacy 7 bands by the same merge.
- **band_metrics**: NLL = -ln p(realized band); RPS = sum over k<K of (F_pred,k - F_obs,k)^2 / (K - 1), bands ordered away_22p .. home_22p.
- **ece**: 10 equal-width probability bins.

The 7-from-11 merge follows `docs/CONTRACT.md:137-155`: `away_15` = `away_22p` + `away_15_21`; `away_1_7` = `away_4_7` + `away_1_3`; `home_1_7` = `home_1_3` + `home_4_7`; `home_15` = `home_15_21` + `home_22p`; `away_8_14`, `tie` and `home_8_14` are unchanged. The script asserts the merge against `outcome_bands.band_for_margin` with the stored seven-band ids for every realized margin.

Forbidden as `mu` or as any margin-model input: `market_margin`, `spread_line`, `market_prob`, `total_line`, `market_total`. Those columns, and `lgbm_mkt_*`, are dropped after feature generation and are never passed to the stack. The script reads only `model_only_margin`, `model_only_prob`, `kf_total` (Skellam only), `result` and identifiers.

src/ensemblitz/margin.py is not used: it estimates a key-number tilt w(|k|) on earlier games with the closing spread as the expected margin, which is a market-anchored route. E2 uses a market-free Stern normal (and an exploratory Skellam) with walk-forward sigma and tie_mass only.

The primary gate scores 2133 regular-season games from 2018-2025; 2017 is used only as the first training season for 2018 and is excluded from the scored population.

`walk_forward_model_only(first=2017)` and `first=2018` were compared on 2018-2025: `model_only_prob` and `model_only_margin` are bit-identical (zero cross-fold state leak: 2018-2025 current_production does not depend on whether 2017 folds are scored).

### 2.4 Training seasons for every evaluated season S

| S | mu mapping and sigma seasons | tie mass and band reference seasons | a | b | sigma | tie mass (ties / games) |
|---|---|---|---|---|---|---|
| 2018 | 2017-2017 (260 games) | 2017-2017 (260 games) | 0.501 | 0.823 | 13.855 | 0.0000 (0/260) |
| 2019 | 2017-2018 (520 games) | 2017-2018 (520 games) | 0.286 | 0.846 | 13.627 | 0.0038 (2/520) |
| 2020 | 2017-2019 (780 games) | 2017-2019 (780 games) | -0.834 | 0.945 | 13.550 | 0.0038 (3/780) |
| 2021 | 2017-2020 (1042 games) | 2017-2020 (1042 games) | -1.116 | 0.974 | 13.350 | 0.0038 (4/1042) |
| 2022 | 2017-2021 (1314 games) | 2017-2021 (1314 games) | -0.865 | 0.982 | 13.508 | 0.0038 (5/1314) |
| 2023 | 2017-2022 (1585 games) | 2017-2022 (1585 games) | -0.588 | 0.948 | 13.228 | 0.0044 (7/1585) |
| 2024 | 2017-2023 (1857 games) | 2017-2023 (1857 games) | -0.346 | 0.945 | 13.282 | 0.0038 (7/1857) |
| 2025 | 2017-2024 (2129 games) | 2017-2024 (2129 games) | -0.355 | 0.976 | 13.235 | 0.0033 (7/2129) |

Every fit for season S uses seasons strictly below S; no global residual calibration is used.

## 3. Primary gate results: win probability

Population: 2133 regular-season games 2018-2025, ties excluded, 2017 strictly excluded (SHA-256 of game ids `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`, equal to the production scoring frame: True).

| Source | Log loss | Brier | ECE | Accuracy |
|---|---|---|---|---|
| current_production (model_only) | 0.6337 | 0.2213 | 0.0312 | 0.6465 |
| candidate stern_normal | 0.6332 | 0.2212 | 0.0327 | 0.6535 |
| skellam (exploratory) | 0.6880 | 0.2343 | 0.1070 | 0.6474 |

Paired log loss difference (candidate - current_production): **-0.0005**, 95% CI [-0.0034, +0.0023]; share of replicates below zero 0.631. Verdict: **FAIL**.
Brier difference: -0.0002, 95% CI [-0.0013, +0.0009] (descriptive).
Exploratory sensitivity, seasons 2019-2025 only (1875 games, non-gating): -0.0003, CI [-0.0031, +0.0025].
Exploratory, non-gating, Skellam minus production: +0.0543, CI [+0.0390, +0.0698].
Exploratory, non-gating, Stern minus Skellam: -0.0548, CI [-0.0723, -0.0372].

By season (log loss / Brier / ECE):

| Season | n | production | stern_normal | skellam |
|---|---|---|---|---|
| 2018 | 258 | 0.6327 / 0.2222 / 0.0484 | 0.6307 / 0.2206 / 0.0378 | 0.6859 / 0.2372 / 0.1293 |
| 2019 | 259 | 0.6424 / 0.2248 / 0.0662 | 0.6396 / 0.2241 / 0.0782 | 0.7109 / 0.2411 / 0.1412 |
| 2020 | 261 | 0.6166 / 0.2128 / 0.0631 | 0.6157 / 0.2127 / 0.0703 | 0.6625 / 0.2214 / 0.1195 |
| 2021 | 271 | 0.6436 / 0.2249 / 0.0684 | 0.6423 / 0.2243 / 0.0457 | 0.7179 / 0.2413 / 0.1327 |
| 2022 | 269 | 0.6376 / 0.2236 / 0.0894 | 0.6397 / 0.2244 / 0.0654 | 0.6816 / 0.2353 / 0.0983 |
| 2023 | 272 | 0.6540 / 0.2306 / 0.0738 | 0.6519 / 0.2300 / 0.0807 | 0.7179 / 0.2470 / 0.1165 |
| 2024 | 272 | 0.6055 / 0.2085 / 0.0483 | 0.6101 / 0.2105 / 0.0667 | 0.6295 / 0.2127 / 0.0890 |
| 2025 | 271 | 0.6367 / 0.2232 / 0.0435 | 0.6350 / 0.2224 / 0.0431 | 0.6977 / 0.2385 / 0.1425 |

## 4. Secondary non-gating results: 11-band and legacy 7-band NLL and RPS

Population: 2141 played regular-season games 2018-2025 (8 ties included). Historical production stores no per-game band probabilities, so these are not paired against it. The reference is the walk-forward empirical band frequency fit on seasons < S. Difference = distribution minus reference (negative favours the distribution); CI from the same 2-week block bootstrap.

| Distribution | Bands | NLL | Reference NLL | NLL diff [95% CI] | RPS | Reference RPS | RPS diff [95% CI] |
|---|---|---|---|---|---|---|---|
| stern_normal | 11 | 2.2598 | 2.2953 | -0.0355 [-0.0686, +0.0109] | 0.1575 | 0.1728 | -0.0153 [-0.0183, -0.0124] |
| stern_normal | 7 legacy | 1.7188 | 1.7549 | -0.0361 [-0.0697, +0.0109] | 0.1708 | 0.1877 | -0.0169 [-0.0205, -0.0135] |
| skellam | 11 | 2.7213 | 2.2953 | +0.4260 [+0.3498, +0.5059] | 0.1660 | 0.1728 | -0.0068 [-0.0110, -0.0026] |
| skellam | 7 legacy | 2.0145 | 1.7549 | +0.2596 [+0.1967, +0.3268] | 0.1796 | 0.1877 | -0.0081 [-0.0130, -0.0033] |

Stern normal, by season (11 bands NLL / RPS, reference in brackets):

| Season | 11-band NLL | 11-band RPS | 7-band NLL | 7-band RPS |
|---|---|---|---|---|
| 2018 | 2.4312 (2.3029) | 0.1565 (0.1673) | 1.9001 (1.7828) | 0.1699 (0.1816) |
| 2019 | 2.2357 (2.3242) | 0.1595 (0.1777) | 1.6975 (1.7676) | 0.1740 (0.1940) |
| 2020 | 2.2135 (2.2927) | 0.1549 (0.1741) | 1.6965 (1.7775) | 0.1668 (0.1893) |
| 2021 | 2.2410 (2.3188) | 0.1654 (0.1832) | 1.6994 (1.7880) | 0.1784 (0.1987) |
| 2022 | 2.2487 (2.2672) | 0.1526 (0.1613) | 1.7351 (1.7569) | 0.1666 (0.1761) |
| 2023 | 2.2485 (2.2826) | 0.1606 (0.1712) | 1.6970 (1.7244) | 0.1752 (0.1864) |
| 2024 | 2.2220 (2.2843) | 0.1529 (0.1732) | 1.6479 (1.7100) | 0.1647 (0.1875) |
| 2025 | 2.2430 (2.2912) | 0.1576 (0.1747) | 1.6833 (1.7348) | 0.1708 (0.1885) |

## 5. Key-number and coherence diagnostics

### 5.1 Coherence

| Check | Max absolute error |
|---|---|
| stern_win_population: sum of 11 bands - 1 | 2.22e-16 |
| stern_win_population: sum of 7 bands - 1 | 2.22e-16 |
| stern_win_population: home-win bands - P(home win) | 0.00e+00 |
| stern_win_population: conditional - unconditional / (1 - tie mass) | 2.22e-16 |
| stern_band_population: sum of 11 bands - 1 | 2.22e-16 |
| stern_band_population: sum of 7 bands - 1 | 2.22e-16 |
| stern_band_population: home-win bands - P(home win) | 0.00e+00 |
| stern_band_population: conditional - unconditional / (1 - tie mass) | 2.22e-16 |
| skellam_win_population: sum of 11 bands - 1 | 3.33e-16 |
| skellam_win_population: sum of 7 bands - 1 | 2.22e-16 |
| skellam_win_population: home-win bands - P(home win) | 0.00e+00 |
| skellam_win_population: conditional - unconditional / (1 - tie mass) | 3.33e-16 |
| skellam_band_population: sum of 11 bands - 1 | 3.33e-16 |
| skellam_band_population: sum of 7 bands - 1 | 2.22e-16 |
| skellam_band_population: home-win bands - P(home win) | 0.00e+00 |
| skellam_band_population: conditional - unconditional / (1 - tie mass) | 3.33e-16 |

### 5.2 Eleven-band calibration (mean predicted vs realized frequency)

| Band | Realized | Stern normal | Stern / realized | Skellam | Skellam / realized | Empirical reference |
|---|---|---|---|---|---|---|
| `away_22p` | 0.0546 | 0.0587 | 1.07 | 0.0042 | 0.08 | 0.0566 |
| `away_15_21` | 0.0668 | 0.0816 | 1.22 | 0.0289 | 0.43 | 0.0676 |
| `away_8_14` | 0.0986 | 0.1370 | 1.39 | 0.1162 | 1.18 | 0.1001 |
| `away_4_7` | 0.1247 | 0.1007 | 0.81 | 0.1318 | 1.06 | 0.1180 |
| `away_1_3` | 0.1149 | 0.0823 | 0.72 | 0.1277 | 1.11 | 0.1052 |
| `tie` | 0.0037 | 0.0034 | 0.90 | 0.0034 | 0.90 | 0.0040 |
| `home_1_3` | 0.1284 | 0.0845 | 0.66 | 0.1414 | 1.10 | 0.1259 |
| `home_4_7` | 0.1168 | 0.1081 | 0.93 | 0.1734 | 1.48 | 0.1146 |
| `home_8_14` | 0.1196 | 0.1575 | 1.32 | 0.1944 | 1.63 | 0.1383 |
| `home_15_21` | 0.0822 | 0.1024 | 1.25 | 0.0654 | 0.80 | 0.0831 |
| `home_22p` | 0.0897 | 0.0839 | 0.94 | 0.0133 | 0.15 | 0.0866 |

### 5.3 Key numbers 3 and 7 (|margin|)

| Quantity | Realized | Stern normal | Skellam |
|---|---|---|---|
| P(|margin| = 3) | 0.1443 | 0.0537 | 0.0834 |
| P(|margin| = 7) | 0.0855 | 0.0488 | 0.0654 |
| P(|margin| = 3 or 7) | 0.2298 | 0.1025 | 0.1488 |

Skellam raw P(margin = 0) before the tie replacement averages 0.0440; the Stern continuity-corrected value averages 0.0274; the realized rate in the pooled seasons is below 0.01.

Reading (descriptive, same games as section 4):

- Both distributions are smooth in the margin, so both under-predict the 3 and 7 spikes: for |margin| equal to 3 or 7 the Stern normal predicts 0.1025 and the Skellam 0.1488 against 0.2298 realized. The NFL 3 and 7 scoring structure therefore does distort both; it is the reason the 1-3 band is under-predicted (Stern predicted / realized 0.66 home, 0.72 away) while 8-14 is over-predicted (1.32 home, 1.39 away).
- The Skellam looks closer on the spikes only because it is under-dispersed: its mean standard deviation is 6.75 points (square root of an expected total near 45.7) against a realized margin standard deviation of 14.28. Its tails collapse (`away_22p` predicted / realized 0.08, `home_22p` 0.15), which is why its win-probability and band NLL are far worse. The fitted Stern sigma averages 13.45, which fixes the dispersion but not the key numbers.
- A fitted dispersion for the Skellam, or an explicit key-number mixture, were not tried: both would be variants chosen after seeing these results and would be exploratory.


## 6. Reproducible command and recommendation

Fill `data/` with nflverse files for 2015-2025 only (schedules, PBP, injuries, pre-2015 history; no Odds API), then run the audit. `ensemblitz update` would also fetch 2026 and change the schedules file, so use:

```bash
uv run --frozen python - <<'PY'
from ensemblitz.data import download, load
seasons = list(range(2015, 2026))
download.update_schedules(seasons)
download.update_pbp(seasons)
download.update_injuries(seasons)
download.update_history()
load.build_processed()
PY
uv run --frozen python scripts/audit_e2_margin_model.py --expect-vintage nflverse-pbp-2015-2025-af7d6ab19259fb2a
```

`--expect-vintage` stops the run if the local PBP files differ from the selected vintage. nflverse revises files in place, so a fresh `update` may produce a different vintage; in that case the result is a different experiment.

The primary gate fails: the upper bound of the 95% CI is not below zero, so E2 does not replace the current production win probability. No `src/` PR is warranted on win probability grounds. The band results are secondary: versus the empirical reference the 11-band NLL difference is -0.0355 (CI [-0.0686, +0.0109]). They can justify a separate, band-only discussion but cannot override the gate. Any future vintage change requires a new experiment identifier, a complete recomputation of both arms and a documented comparison; results must not be spliced across vintages.

