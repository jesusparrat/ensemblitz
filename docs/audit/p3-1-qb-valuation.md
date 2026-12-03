# P3.1 QB valuation: pre-registered offline walk-forward experiment

Offline experiment. No `src/` change, no Odds API call, no new prediction, no existing report touched.
It tests whether better QB valuation (a replacement-level prior, faster adaptation, pre-game starter
continuity features) lowers `MODEL_ONLY` log loss on the 2,133-game 2018 to 2025 scoring frame. Every
number below comes from `scripts/audit_p3_1_qb_valuation.py` and equals `reports/p3_1_qb_valuation.json`
(tables are rendered from that JSON at 4 decimals). Sign convention: `delta = arm minus Control (V0)`,
negative means the arm is better.

## 1. Executive verdict

**All three arms FAIL the global gate. Recommendation: NO-GO for a follow-up `src/` PR.** Nothing is wired.

<!-- BEGIN GENERATED:verdict -->
| arm | Regime 1 gate (n = 2,133) | Regime 1 delta [95% CI] | Holm p | Regime 2 survival | Regime 2 delta [95% CI] |
|---|---|---|---:|---|---|
| Arm A: replacement-level prior, k = 200 | FAIL | +0.0002 [-0.0003, +0.0008] | 1.0000 | DOES NOT SURVIVE | -0.0002 [-0.0004, +0.0000] |
| Arm B: replacement-level prior, k = 100 | FAIL | -0.0001 [-0.0006, +0.0005] | 1.0000 | DOES NOT SURVIVE | -0.0002 [-0.0005, +0.0001] |
| Arm C: Arm A + QB continuity features | FAIL | -0.0002 [-0.0009, +0.0005] | 1.0000 | DOES NOT SURVIVE | -0.0003 [-0.0006, +0.0000] |

Recommendation: **NO-GO**. GO for a follow-up src/ PR only for an arm that passes the Regime 1 adoption gate and survives Regime 2; otherwise NO-GO and nothing is wired. The Regime 1 gate requires, on n = 2,133: (i) the upper bound of the unadjusted 95% CI strictly below 0.0000, and (ii) the Holm-Bonferroni adjusted p-value strictly below 0.05 across the three pre-registered arms. Regime 2 survival uses the same two conditions on the within-regime (R2 arm minus R2 control) delta.
<!-- END GENERATED:verdict -->

- Gate (Regime 1, kickoff starter, n = 2,133): an arm passes only if the unadjusted 95% CI upper bound is strictly below 0.0000 *and* the Holm-Bonferroni adjusted p-value is strictly below 0.05. The upper bounds are +0.0008 (A), +0.0005 (B) and +0.0005 (C). Holm p = 1.0000 for every arm. The best point estimate is Arm C at -0.0002, inside the noise of this frame (a CI half-width of about 0.0007). Neither condition holds for any arm, so the multiplicity correction is now part of the decision rule rather than a footnote.
- Regime 2 (prior-game carry-forward baseline, zero evaluated-game starter lookahead) does not rescue any arm. Against the Regime 2 control the deltas are -0.0002 (A, CI [-0.0004, +0.0000]), -0.0002 (B, CI [-0.0005, +0.0001]) and -0.0003 (C, CI [-0.0006, +0.0000]); Holm p is 0.2572, 0.2572 and 0.2568. Every unadjusted upper bound is still at or above zero.
- The oracle-starter result is already null, so Regime 2 could only weaken it. It is reported because both regimes were fixed before the run, and because this follow-up removes any use of the evaluated game's kickoff starter from the Regime 2 rule.
- Reading: the leak the error audit located (QB-change games lose to the market) is not repaired by changing how a new or backup QB is valued, or how fast the rating adapts. Section 4 shows where the small oracle-regime gains on QB-change games go.

## 2. Pre-registered design and vintage provenance

### 2.1 Arms (closed menu, no sweep)

| arm | QB prior mean | k (pseudo dropbacks) | extra LightGBM features |
|---|---|---:|---|
| Control (V0) | 0.0 (current production) | 200 | none |
| A | walk-forward replacement-level EPA per dropback | 200 | none |
| B | same as A | 100 | none |
| C | same as A | 200 | `qb_starter_changed`, `qb_log_eff_dropbacks` (home and away) |

Definitions fixed in the script before any result was read:

- **V0** is the production QB pipeline: `DecayedMean` with decay 0.97, prior 200 and prior mean 0.0, season carry-over 0.8, `qb_rate = (swx + k * 0) / (sw + k)`. An independent pass (`qb_state_pass`) reproduces it, and the script checks that it equals the columns of `build_features` bit for bit before anything else runs.
- **Replacement prior (A, B, C).** The prior mean of every QB becomes the replacement-level EPA per dropback `r_S`. The shrinkage weight `k / (sw + k)` already concentrates the prior on low-sample QBs, so established QBs move little. `r_S` is the dropback-weighted mean EPA per dropback over starter-games of seasons strictly before `S` (2016 onward) in which the starter had fewer than 100 pre-game effective (decayed) dropbacks, or was not the team's previous starter. 2015 is burn-in for the QB state and is not in the pool. With an empty pool (S = 2016) the prior is the neutral 0.0.
- **Arm C features.** `qb_starter_changed` is 1 when the starter differs from the team's previous game or, for a team's first game of a season, from the prior season's primary starter (most starts, ties to the most recent). `qb_log_eff_dropbacks` is `log1p(sw)` of the starter, `sw` being the pre-game decayed dropbacks. Both enter the market-free LightGBM; the stack inputs stay `elo`, `kf`, `lgbm`.
- Everything else is shared by every arm: team ratings, Elo, Kalman (stored per-season hyper-parameters), LightGBM parameters and the `fit_stack` stack. The market stack is never instantiated and no `spread_line` or `market_*` column reaches a model (the script asserts it on every input and output).
- **Redundancy in Arm C, noted before reading the result.** `qb_log_eff_dropbacks` is a monotone transform of the existing `*_qb_exp` feature, so a tree model gains nothing from it. `qb_starter_changed` equals the existing `*_qb_change` except in a team's first game of a season (prior-season primary starter instead of last starter). Arm C is a small test by construction.

### 2.2 Starter-identity regimes

- **Regime 1 (oracle-starter upper bound).** `home_qb_id` and `away_qb_id` from the nflverse schedule, the same identity input as V0. It is certain only at kickoff, so it includes Thursday to Sunday changes a Tuesday model cannot see. The paired delta isolates the QB valuation formula.
- **Regime 2 (prior-game carry-forward baseline).** Local depth charts cannot give a timestamped version: nflverse 2018 to 2024 weekly charts carry no timestamp and the 2025 file has timestamps but no week, so no pre-Tuesday timestamp exists across 2018 to 2025 and none was invented. The rule never consults `home_qb_id` or `away_qb_id` of the evaluated game, not even as a candidate. If the team already has a completed game in season `S` in a strictly earlier week, Regime 2 carries forward that previous game's kickoff starter. If it has no prior completed game in `S` (Week 1, or a later first game after a week-1 bye), it uses the team's primary starter from season `S - 1` (most starts, ties to the most recent), or unknown if that is unavailable. If that most recent completed game in `S` has no identifiable starter, Regime 2 assigns unknown (`None`) rather than reusing an older starter from earlier in `S` or from `S - 1`. This isolates Tuesday-available continuity against Regime 1 (the oracle kickoff-starter upper bound). A self-test blanks or scrambles the evaluated week's kickoff IDs and requires Regime 2 assignments and predictions for that week to stay bit-for-bit identical; Regime 1 assignments for the same week move, so the check is not vacuous. A second self-test nulls the kick of a mid-season prior game and of a season opener and requires the next game's R2 starter to be `None`, not an older QB. In this vintage, 0 of 6,056 completed team-games in the loaded dataset and 0 of 4,282 in the 2018-2025 regular-season window (weeks 1-18, including 8 ties that the 2,133-game scoring frame drops) have a missing kick, so the gate numbers are unchanged by this rule. The carry-forward baseline changes the assumed starter on 518 of the 4,266 scored team-sides. In Regime 2 the control is V0 under the same rule, so each delta is within-regime.

### 2.3 Walk-forward training seasons

All fitted objects are refitted before each (season, week) on strictly earlier games. The rows give the seasons behind each evaluated season `S`; the replacement prior uses seasons `< S` only.

<!-- BEGIN GENERATED:training -->
| evaluated season S | replacement-prior seasons (< S) | starter-games | dropbacks | replacement EPA/dropback | LightGBM training seasons | stack pool seasons |
|---:|---|---:|---:|---:|---|---|
| 2016 | none (neutral 0.0) | 0 | 0 | +0.0000 | 2015 to 2015, plus weeks before the evaluated week of 2016 | weeks before the evaluated week of 2016 (pool needs 150 games) |
| 2017 | 2016 to 2016 | 81 | 2804 | +0.0251 | 2015 to 2016, plus weeks before the evaluated week of 2017 | 2016 to 2016, plus weeks before the evaluated week of 2017 |
| 2018 | 2016 to 2017 | 157 | 5461 | -0.0522 | 2015 to 2017, plus weeks before the evaluated week of 2018 | 2016 to 2017, plus weeks before the evaluated week of 2018 |
| 2019 | 2016 to 2018 | 228 | 7874 | -0.0571 | 2015 to 2018, plus weeks before the evaluated week of 2019 | 2016 to 2018, plus weeks before the evaluated week of 2019 |
| 2020 | 2016 to 2019 | 310 | 10764 | -0.0536 | 2015 to 2019, plus weeks before the evaluated week of 2020 | 2016 to 2019, plus weeks before the evaluated week of 2020 |
| 2021 | 2016 to 2020 | 389 | 13500 | -0.0492 | 2015 to 2020, plus weeks before the evaluated week of 2021 | 2016 to 2020, plus weeks before the evaluated week of 2021 |
| 2022 | 2016 to 2021 | 486 | 16892 | -0.0505 | 2015 to 2021, plus weeks before the evaluated week of 2022 | 2016 to 2021, plus weeks before the evaluated week of 2022 |
| 2023 | 2016 to 2022 | 578 | 19788 | -0.0531 | 2015 to 2022, plus weeks before the evaluated week of 2023 | 2016 to 2022, plus weeks before the evaluated week of 2023 |
| 2024 | 2016 to 2023 | 681 | 23234 | -0.0542 | 2015 to 2023, plus weeks before the evaluated week of 2024 | 2016 to 2023, plus weeks before the evaluated week of 2024 |
| 2025 | 2016 to 2024 | 762 | 25824 | -0.0575 | 2015 to 2024, plus weeks before the evaluated week of 2025 | 2016 to 2024, plus weeks before the evaluated week of 2025 |
<!-- END GENERATED:training -->

### 2.4 Vintage and provenance

Control, every arm and both regimes run in one harness on one local PBP vintage (single-vintage rule). The cached `baseline_components.parquet` is not an input to any paired statistic. Its `market_prob` column only labels the >= 10 pp discrepancy slice, and its hash is unchanged.

<!-- BEGIN GENERATED:provenance -->
| item | value |
|---|---|
| repository_commit_sha | `a09009024419894b93f33680b4206d64e9c785f0` |
| inputs_clean_at_run | true |
| generated_at_utc | 2026-12-03T22:36:02Z |
| PBP vintage id | `nflverse-pbp-2015-2025-af7d6ab19259fb2a` |
| E2 audit vintage id (PR #38) | `nflverse-pbp-2015-2025-af7d6ab19259fb2a` |
| pbp_to_processed_verified | true |
| on-disk processed matched rebuild | true |
| team_games SHA-256 (on-disk) | `8bc718456054cf8d67f6cc7d2dc4ba2d65ddebb61f80bbe7ca5a9d919e4fc8b9` |
| qb_games SHA-256 (on-disk) | `5c4c9cd9c9e54625fb1616c29ef1e49ee3d0c5e8e7055f0381b2c1c8b04a1f93` |
| team_games SHA-256 (rebuilt Parquet) | `8bc718456054cf8d67f6cc7d2dc4ba2d65ddebb61f80bbe7ca5a9d919e4fc8b9` |
| qb_games SHA-256 (rebuilt Parquet) | `5c4c9cd9c9e54625fb1616c29ef1e49ee3d0c5e8e7055f0381b2c1c8b04a1f93` |
| team_games content SHA-256 (rebuild used in run) | `ffd44f85ef4e45d131248ffe3e76fc1d81c6195cdce2cc315980ac8958b7697f` |
| qb_games content SHA-256 (rebuild used in run) | `1080567fd311743fe2cbd06038f6947cc85d78e99bc10a77c6b8acf486883b04` |
| baseline_components.parquet SHA-256 | `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6` |
| baseline_components.parquet untouched | true |
| src tree SHA | `97f93a044d03307e7fcef3c16508a7d5533657b6` |
| uv.lock SHA-256 | `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b` |
| library versions | nflreadpy 0.1.5, lightgbm 4.7.0 |
| Odds API calls | 0 |

PBP season SHA-256 (slim `download.PBP_COLS` files):

| season | rows | SHA-256 |
|---|---:|---|
| 2015 | 48122 | `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` |
| 2016 | 47651 | `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` |
| 2017 | 47245 | `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` |
| 2018 | 47109 | `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` |
| 2019 | 47260 | `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` |
| 2020 | 47705 | `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` |
| 2021 | 49922 | `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` |
| 2022 | 49434 | `5036df4554101ba84ba0e18bc9df3e7369d9f6fec9e48c3a7fcc354b582bcc35` |
| 2023 | 49665 | `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` |
| 2024 | 49492 | `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` |
| 2025 | 48771 | `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` |
<!-- END GENERATED:provenance -->

Parity and leakage checks:

<!-- BEGIN GENERATED:parity -->
| check | value |
|---|---|
| frame size n | 2133 |
| V0 (R1) MODEL_ONLY log loss, this vintage | `0.633668692040869` |
| QB columns of V0 reproduce `build_features` bit for bit | true |
| `qb_starter_changed` (R1) equals the error-audit change label | true |
| E2 audit `current_production` log loss (same harness, other vintage id) | `0.633668692040869` |
| V0 equals the E2 `current_production` value bit for bit | true |
| cache-only MODEL_ONLY log loss (informational, other vintage) | `0.6343967426111006` |
| R2 scored team-sides whose assumed starter differs from the kickoff starter | 518 of 4266 |
| completed team-games with missing/null kick (dataset) | 0 of 6056 |
| completed team-games with missing/null kick (2018-2025 regular window) | 0 of 4282 |
| missing-kick team-games with a later game in the same season | 0 |

Layer leakage check (QB state, identities, priors): rows compared 10088, passed true.
End-to-end leakage check (arm C, R2, cut 2023 week 10): 1454 earlier predictions identical, 665 later predictions moved, passed true.
Regime 2 no-lookahead layer check (blank and scramble home_qb_id / away_qb_id on weeks [[2019, 5], [2021, 1], [2023, 10]]): 90 R2 week-W rows identical, R1 moved in 6 masked weeks, passed true.
Regime 2 no-lookahead prediction check (arm C, blank 2023 week 10): 14 week-W predictions identical, passed true.
Regime 2 null-prior-kick check (mid_season, season_opener): next-game R2 starter is None after a missing kick in the previous completed game of the same season, passed true.
<!-- END GENERATED:parity -->

Reading of the checks:

- V0 on this vintage equals the E2 audit's `current_production` log loss to the last bit. The PBP vintage id is now `nflverse-pbp-2015-2025-af7d6ab19259fb2a`, the same as PR #38 (E2). The earlier P3.1 head recorded a different id (`nflverse-pbp-2015-2025-3800339b6ad915fc`) with the same row counts, the same byte sizes, and already bit-exact V0 versus the fresh-PBP #38 harness; that id difference is consistent with a different on-disk serialization or hash-recipe scope, not with an nflverse EPA revision of the values that reach `MODEL_ONLY`. V0's bit-exact parity is against that fresh-PBP control harness (as in #38), not against the old cached `baseline_components.parquet` of #40 (the cache-only log loss 0.6344 is informational only).
- `pbp_to_processed_verified` is true: before scoring, the script rebuilds `team_games` and `qb_games` in memory with `load.aggregate_pbp` from the exact raw PBP files whose SHA-256 hashes are recorded, uses those rebuilt frames, and confirms that the on-disk processed Parquet files match the rebuild exactly. Nothing under `data/processed/` is overwritten.
- The layer check perturbs results, starters, team EPA and QB dropbacks from three cuts on and requires that nothing before the cut moves. It was broken on purpose once, by adding the next week's dropbacks to the QB state: the check went red (`DataFrame.iloc[:, 2] (column name="h_sw") are different`).
- The end-to-end check reruns Arm C under Regime 2 (features, Kalman, LightGBM, stack) on inputs perturbed from 2023 week 10 on: all 1,454 earlier predictions are identical and 665 later ones move, so the check is not vacuous.
- The Regime 2 no-lookahead checks blank or scramble `home_qb_id` and `away_qb_id` on the evaluated week W. R2 starter assignments for those weeks stay bit-for-bit identical (90 rows across three cuts and two modes) while R1 assignments move; Arm C R2 predictions for 2023 week 10 stay identical after blanking that week's kickoff IDs (14 games).
- The Regime 2 null-prior-kick check nulls the kickoff starter of a mid-season prior game (2023 week 5 WAS) and of a season opener (2021 week 1 TB). In both cases the next game's R2 starter becomes `None` rather than an older QB (including the `S-1` primary after a null opener). The invariant count is 0 missing kicks among 6,056 completed team-games in the dataset and 0 among 4,282 in the 2018-2025 regular-season window, and 0 of those have a later game in the same season.
- Reproducibility is not point-in-time fidelity. nflverse files are retrospective and may have been corrected after each game.

## 3. Global gate results (n = 2,133)

Paired log-loss difference, 2-week block bootstrap stratified by season, 10,000 reps, seed 20260, percentile CI. The p-value is two-sided from the same replicates. The adoption gate (and Regime 2 survival) requires both (i) an unadjusted 95% CI upper bound strictly below 0.0000 on n = 2,133 and (ii) a Holm-Bonferroni adjusted p-value strictly below 0.05 across the three pre-registered arms. The Bonferroni interval is the 98.33% interval (95% divided by three arms) and is reported only; it is not the decision criterion.

<!-- BEGIN GENERATED:gate -->
**Regime 1: kickoff starter (oracle-starter upper bound), GATING** (n = 2133)

| arm | log loss | delta vs control | 95% CI | p (two-sided) | Holm p | Bonferroni 98.33% CI | unadjusted 95% CI < 0 | Holm p < 0.05 | passes gate |
|---|---:|---:|---|---:|---:|---|---|---|---|
| Control (V0) | 0.6337 | 0 | | | | | |
| Arm A: replacement-level prior, k = 200 | 0.6339 | +0.0002 | [-0.0003, +0.0008] | 0.3788 | 1.0000 | [-0.0004, +0.0009] | FAIL | FAIL | FAIL |
| Arm B: replacement-level prior, k = 100 | 0.6336 | -0.0001 | [-0.0006, +0.0005] | 0.8317 | 1.0000 | [-0.0007, +0.0006] | FAIL | FAIL | FAIL |
| Arm C: Arm A + QB continuity features | 0.6334 | -0.0002 | [-0.0009, +0.0005] | 0.5355 | 1.0000 | [-0.0010, +0.0006] | FAIL | FAIL | FAIL |

**Regime 2: prior-game carry-forward baseline, within-regime control, stress test** (n = 2133)

| arm | log loss | delta vs control | 95% CI | p (two-sided) | Holm p | Bonferroni 98.33% CI | unadjusted 95% CI < 0 | Holm p < 0.05 | passes gate |
|---|---:|---:|---|---:|---:|---|---|---|---|
| Control (V0) | 0.6372 | 0 | | | | | |
| Arm A: replacement-level prior, k = 200 | 0.6370 | -0.0002 | [-0.0004, +0.0000] | 0.1298 | 0.2572 | [-0.0004, +0.0001] | FAIL | FAIL | FAIL |
| Arm B: replacement-level prior, k = 100 | 0.6370 | -0.0002 | [-0.0005, +0.0001] | 0.1286 | 0.2572 | [-0.0005, +0.0001] | FAIL | FAIL | FAIL |
| Arm C: Arm A + QB continuity features | 0.6369 | -0.0003 | [-0.0006, +0.0000] | 0.0856 | 0.2568 | [-0.0006, +0.0001] | FAIL | FAIL | FAIL |

Supplementary: Regime 2 arms against the Regime 1 oracle control (V0 with the kickoff starter):

| arm (R2) | delta vs V0 (R1) | 95% CI |
|---|---:|---|
| Control (V0) | +0.0035 | [+0.0020, +0.0051] |
| Arm A: replacement-level prior, k = 200 | +0.0034 | [+0.0018, +0.0050] |
| Arm B: replacement-level prior, k = 100 | +0.0033 | [+0.0017, +0.0049] |
| Arm C: Arm A + QB continuity features | +0.0033 | [+0.0018, +0.0048] |
<!-- END GENERATED:gate -->

Findings:

- Regime 1: the deltas are +0.0002, -0.0001 and -0.0002, every CI contains zero, and every Holm p is 1.0000. An improvement of the size the error audit sketched (about 0.003 if a quarter of the QB-change excess were recovered) is excluded for every arm; the lowest lower bound is -0.0009.
- Regime 2: the carry-forward control itself is worse than the oracle control by +0.0035 [+0.0020, +0.0051]. That gap is the cost of not knowing late-week starter changes and it is larger than any arm effect. The within-regime arm deltas now point in the better direction (-0.0002, -0.0002, -0.0003) but every unadjusted upper bound is still at or above zero and every Holm p is about 0.26, so none survives.

## 4. Mechanism and regression diagnostics (non-gating)

Slices are realized-starter and retrospective, defined as in `docs/audit/model-only-error-decomposition.md`, and fixed by the control and the stored market benchmark. Their sizes here are 467, 181 and 1,666, against about 468, 183 and 1,665 quoted in the task from the cached frame; the discrepancy slice differs by two games because the control probabilities come from this vintage. None of them is a gate.

<!-- BEGIN GENERATED:diagnostics -->
**R1**

| slice | n | arm | delta vs control | 95% CI |
|---|---:|---|---:|---|
| Realized QB-change games | 467 | A | -0.0012 | [-0.0026, +0.0001] |
| Realized QB-change games | 467 | B | -0.0014 | [-0.0028, -0.0001] |
| Realized QB-change games | 467 | C | -0.0015 | [-0.0033, +0.0003] |
| QB-change and >= 10 pp discrepancy games | 181 | A | -0.0023 | [-0.0047, +0.0002] |
| QB-change and >= 10 pp discrepancy games | 181 | B | -0.0031 | [-0.0054, -0.0008] |
| QB-change and >= 10 pp discrepancy games | 181 | C | -0.0040 | [-0.0074, -0.0007] |
| Stable-QB games (regression check) | 1666 | A | +0.0006 | [+0.0001, +0.0012] |
| Stable-QB games (regression check) | 1666 | B | +0.0003 | [-0.0002, +0.0009] |
| Stable-QB games (regression check) | 1666 | C | +0.0001 | [-0.0006, +0.0008] |

**R2**

| slice | n | arm | delta vs control | 95% CI |
|---|---:|---|---:|---|
| Realized QB-change games | 467 | A | -0.0003 | [-0.0007, +0.0001] |
| Realized QB-change games | 467 | B | -0.0003 | [-0.0009, +0.0003] |
| Realized QB-change games | 467 | C | -0.0008 | [-0.0013, -0.0003] |
| QB-change and >= 10 pp discrepancy games | 181 | A | -0.0003 | [-0.0010, +0.0003] |
| QB-change and >= 10 pp discrepancy games | 181 | B | -0.0003 | [-0.0012, +0.0007] |
| QB-change and >= 10 pp discrepancy games | 181 | C | -0.0002 | [-0.0011, +0.0006] |
| Stable-QB games (regression check) | 1666 | A | -0.0001 | [-0.0004, +0.0001] |
| Stable-QB games (regression check) | 1666 | B | -0.0002 | [-0.0005, +0.0001] |
| Stable-QB games (regression check) | 1666 | C | -0.0001 | [-0.0004, +0.0002] |

**Season by season (delta vs control, 95% CI)**

R1:

| season | n | A | B | C |
|---:|---:|---|---|---|
| 2018 | 258 | -0.0001 [-0.0007, +0.0005] | -0.0001 [-0.0011, +0.0010] | +0.0005 [-0.0009, +0.0021] |
| 2019 | 259 | +0.0010 [+0.0001, +0.0022] | -0.0001 [-0.0012, +0.0008] | +0.0008 [-0.0000, +0.0016] |
| 2020 | 261 | -0.0001 [-0.0012, +0.0009] | -0.0002 [-0.0022, +0.0015] | -0.0001 [-0.0010, +0.0010] |
| 2021 | 271 | -0.0001 [-0.0014, +0.0013] | +0.0003 [-0.0010, +0.0016] | -0.0005 [-0.0027, +0.0018] |
| 2022 | 269 | -0.0012 [-0.0028, +0.0005] | -0.0007 [-0.0023, +0.0011] | -0.0019 [-0.0041, +0.0005] |
| 2023 | 272 | +0.0017 [+0.0001, +0.0032] | +0.0001 [-0.0014, +0.0017] | -0.0002 [-0.0024, +0.0019] |
| 2024 | 272 | +0.0017 [-0.0003, +0.0038] | +0.0008 [-0.0006, +0.0023] | +0.0008 [-0.0019, +0.0035] |
| 2025 | 271 | -0.0009 [-0.0030, +0.0009] | -0.0007 [-0.0023, +0.0010] | -0.0012 [-0.0028, +0.0005] |

R2:

| season | n | A | B | C |
|---:|---:|---|---|---|
| 2018 | 258 | -0.0002 [-0.0005, -0.0000] | -0.0001 [-0.0003, -0.0000] | -0.0001 [-0.0004, +0.0000] |
| 2019 | 259 | +0.0000 [-0.0000, +0.0000] | +0.0000 [-0.0000, +0.0000] | +0.0000 [-0.0000, +0.0000] |
| 2020 | 261 | -0.0001 [-0.0004, +0.0001] | -0.0004 [-0.0010, -0.0000] | -0.0005 [-0.0013, -0.0000] |
| 2021 | 271 | -0.0002 [-0.0010, +0.0005] | -0.0006 [-0.0023, +0.0010] | -0.0006 [-0.0013, +0.0002] |
| 2022 | 269 | +0.0000 [-0.0006, +0.0008] | +0.0002 [-0.0002, +0.0008] | -0.0000 [-0.0009, +0.0010] |
| 2023 | 272 | -0.0003 [-0.0012, +0.0005] | -0.0003 [-0.0008, +0.0003] | +0.0000 [-0.0011, +0.0011] |
| 2024 | 272 | -0.0002 [-0.0008, +0.0003] | -0.0003 [-0.0011, +0.0004] | -0.0002 [-0.0009, +0.0005] |
| 2025 | 271 | -0.0002 [-0.0007, +0.0003] | -0.0002 [-0.0008, +0.0006] | -0.0006 [-0.0018, +0.0007] |

<!-- END GENERATED:diagnostics -->

Reading:

- QB-change games (Regime 1): all three arms improve (-0.0012, -0.0014, -0.0015). Only Arm B's CI excludes zero ([-0.0028, -0.0001]). In the QB-change and >= 10 pp slice the gains are larger (-0.0023, -0.0031, -0.0040; B and C exclude zero). These are oracle-starter slices, and they are small next to the QB-change excess versus the market of +0.0483 per game found by the error audit.
- Stable-QB games (regression check): Arm A is worse (+0.0006 [+0.0001, +0.0012]), Arm B is +0.0003 and Arm C is flat (+0.0001). The QB-change gain is not free, and weighted by the 467 and 1,666 games the two effects cancel in the global delta.
- Regime 2: the QB-change gains shrink (-0.0003, -0.0003, -0.0008; only Arm C's CI excludes zero) and the stable-QB slice is essentially flat. Without late-week starter information the replacement prior has little to correct, and the global R2 deltas remain inside the gate's noise.
- Seasons: no arm improves consistently. In Regime 1 Arm A is worse in 2019 and 2023 (CIs above zero) and better in 2022 by a noise-sized amount; no season CI excludes zero for Arms B and C. In Regime 2 a few season CIs just exclude zero in the better direction (A and B in 2018, B and C in 2020) but the effects are a few ten-thousandths and do not repeat.
- The replacement-level EPA per dropback is about -0.05 from 2018 on (table 2.3), so the prior pulls low-sample QBs down by up to 0.05 times `k / (sw + k)`. That is a real change in the feature, but LightGBM and the stack turn it into a few ten-thousandths of log loss.

## 5. Reproducible command and next-step boundary

No file in `src/`, `models/`, `schemas/`, `predictions/`, `results/` or `.github/workflows/` was changed, and `reports/baseline_components.parquet` is byte-identical (hash above). The experiment is the script, its JSON and this report.

Fill `data/` with nflverse files for 2015 to 2025 only (schedules, PBP, injuries, old schedules; no Odds API call), then run the script from a clean commit so `inputs_clean_at_run` is true:

```bash
uv run --frozen python - <<'PYEOF'
from ensemblitz.data import download, load
seasons = list(range(2015, 2026))
download.update_schedules(seasons)
download.update_pbp(seasons)
download.update_injuries(seasons)
download.update_history()
load.build_processed()
PYEOF
uv run --frozen python scripts/audit_p3_1_qb_valuation.py --expect-vintage nflverse-pbp-2015-2025-af7d6ab19259fb2a
```

`--expect-vintage` stops the run if the local PBP files differ from the vintage used here. The script itself rebuilds `team_games` and `qb_games` in memory from those hashed raw PBP files and will refuse to run if an on-disk processed cache does not match that rebuild; `load.build_processed()` above only prepares the optional on-disk copy. nflverse revises files in place; a different vintage is a different experiment and must be recomputed in full, not spliced. The run takes about three minutes on four cores, including the leakage and no-lookahead self-tests.

Boundary:

- **NO-GO.** No arm passes the Regime 1 gate and none survives Regime 2. A `src/` PR implementing any arm is not warranted.
- Adopting a future QB-valuation arm needs its own `src/` PR that implements only the passing arm, carries a test that changes results and inputs from week W on and checks that earlier predictions do not move, and passes the baseline gate again with its CI.
- What the data say about the next lever, without authorizing it: the 0.0035 gap between the oracle and the prior-game carry-forward control is larger than every arm effect, so what limits the QB-change leak is knowing who starts, not how a known starter is valued. A starter-identity input that exists on Tuesday belongs to P2c. It is not tested here.
