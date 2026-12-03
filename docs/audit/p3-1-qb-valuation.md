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
| Arm A: replacement-level prior, k = 200 | FAIL | +0.0002 [-0.0003, +0.0008] | 1.0000 | DOES NOT SURVIVE | +0.0003 [-0.0001, +0.0006] |
| Arm B: replacement-level prior, k = 100 | FAIL | -0.0001 [-0.0006, +0.0005] | 1.0000 | DOES NOT SURVIVE | +0.0001 [-0.0002, +0.0005] |
| Arm C: Arm A + QB continuity features | FAIL | -0.0002 [-0.0009, +0.0005] | 1.0000 | DOES NOT SURVIVE | +0.0004 [+0.0000, +0.0009] |

Recommendation: **NO-GO**. GO for a follow-up src/ PR only for an arm whose Regime 1 gate passes (upper bound of the 95% CI strictly below 0.0000 on n = 2,133) and whose Regime 2 within-regime delta also has an upper bound strictly below 0.0000; otherwise NO-GO and nothing is wired.
<!-- END GENERATED:verdict -->

- Gate (Regime 1, kickoff starter, n = 2,133): the upper bound of the 95% CI must be strictly below 0.0000. The upper bounds are +0.0008 (A), +0.0005 (B) and +0.0005 (C). The best point estimate is Arm C at -0.0002, inside the noise of this frame (a CI half-width of about 0.0007).
- Multiplicity: the Holm-adjusted p-values are 1.0000 for every arm. No arm would pass even if the gate were a plain significance test, so the correction changes nothing.
- Regime 2 (Tuesday-plausible proxy) does not rescue any arm. Against the Regime 2 control the deltas are +0.0003 (A), +0.0001 (B) and +0.0004 (C, CI [+0.0000, +0.0009], Holm p 0.1032). The sign is the wrong way for every arm.
- The oracle-starter result is already null, so Regime 2 could only weaken it. It is reported because both regimes were fixed before the run.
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
- **Regime 2 (Tuesday-plausible proxy).** Local depth charts cannot give a timestamped version: nflverse 2018 to 2024 weekly charts carry no timestamp and the 2025 file has timestamps but no week, so no pre-Tuesday timestamp exists across 2018 to 2025 and none was invented. The deterministic proxy: a team's first game of a season uses the kickoff starter (offseason and Week 1 decisions). Later, a kickoff starter equal to the previous game's starter changes nothing. A different one is accepted only when he threw at least 10 dropbacks for that team in the previous game (a replacement already seen on Tuesday); otherwise the previous game's starter is kept (a single-game surprise). Only earlier games are read. The proxy changes the assumed starter on 304 of the 4,266 scored team-sides. In Regime 2 the control is V0 under the same proxy, so each delta is within-regime.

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
| repository_commit_sha | `82af831cd0a022a8d2fcfddb8adfbde78ad0d8aa` |
| inputs_clean_at_run | true |
| generated_at_utc | 2026-12-03T21:49:36Z |
| PBP vintage id | `nflverse-pbp-2015-2025-3800339b6ad915fc` |
| team_games SHA-256 | `e8918a5a8dc273606ebef7e0ccfc5d613952a8872089a3c5ff1f93329ffb6195` |
| qb_games SHA-256 | `7fdd4c30df311e12b28dd4f5c06a78ef39cc38d0c3fc2c6660fbd79430dd2594` |
| baseline_components.parquet SHA-256 | `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6` |
| baseline_components.parquet untouched | true |
| src tree SHA | `97f93a044d03307e7fcef3c16508a7d5533657b6` |
| uv.lock SHA-256 | `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b` |
| library versions | nflreadpy 0.1.5, lightgbm 4.7.0 |
| Odds API calls | 0 |

PBP season SHA-256 (slim `download.PBP_COLS` files):

| season | rows | SHA-256 |
|---|---:|---|
| 2015 | 48122 | `bb6d6f4f8dfd52d8506fda36c1c4438ac00f950c55dbb201ae7b17ad8cacf223` |
| 2016 | 47651 | `84835098ab83f7b1d3edaf04678c1c1d3a6a3a4e2a5add08c7a11685a9816f36` |
| 2017 | 47245 | `ada7f6f4f31e5e7d245aab1241eb245117c84e5f1f6448ecbd54d7d1e5d78b69` |
| 2018 | 47109 | `4bd22f7ff5ae590a56f4f795864f06184a3f796659a58b2e0fb15adb0417bb27` |
| 2019 | 47260 | `91fd15f56849f9468ad5116a10f004b68ace23f12f353f222cda6dd1ace2e21a` |
| 2020 | 47705 | `852ef0b1031cdda84871853e2c602c5436b106b6e93c77682fa31b7ca859049c` |
| 2021 | 49922 | `a7ba0997f7a758eab62a02e0d39dd69e647c5d9609238b9e5f93905079cfddf0` |
| 2022 | 49434 | `de59c7849620cbe59eabe3c0c187071b91f9eb31c49bba6ea4218705dfb2afed` |
| 2023 | 49665 | `496694bcfc38cfa99771aac101d3759921ad6e9d5a8c69857ec229e93124b242` |
| 2024 | 49492 | `41294bfa104a93247784837851cd6ff42cf7e5ba4a0ec3c9c6e94857cd450904` |
| 2025 | 48771 | `27f759af4d70aa61a50bb558675cf196ab96c77792a186fe196754987e41589e` |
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
| R2 scored team-sides whose assumed starter differs from the kickoff starter | 304 of 4266 |

Layer leakage check (QB state, identities, priors): rows compared 10088, passed true.
End-to-end leakage check (arm C, R2, cut 2023 week 10): 1454 earlier predictions identical, 667 later predictions moved, passed true.
<!-- END GENERATED:parity -->

Reading of the checks:

- V0 on this vintage equals the E2 audit's `current_production` log loss to the last bit although the PBP vintage id differs from the E2 id (`nflverse-pbp-2015-2025-af7d6ab19259fb2a`). The values that reach `MODEL_ONLY` are the same; why the file hashes differ was not investigated.
- The cache-only value (0.6344) shows the earlier vintage effect and is for information only.
- The layer check perturbs results, starters, team EPA and QB dropbacks from three cuts on and requires that nothing before the cut moves. It was broken on purpose once, by adding the next week's dropbacks to the QB state: the check went red (`DataFrame.iloc[:, 2] (column name="h_sw") are different`).
- The end-to-end check reruns Arm C under Regime 2 (features, Kalman, LightGBM, stack) on inputs perturbed from 2023 week 10 on: all 1,454 earlier predictions are identical and 667 later ones move, so the check is not vacuous.
- Reproducibility is not point-in-time fidelity. nflverse files are retrospective and may have been corrected after each game.

## 3. Global gate results (n = 2,133)

Paired log-loss difference, 2-week block bootstrap stratified by season, 10,000 reps, seed 20260, percentile CI. The p-value is two-sided from the same replicates. Holm adjusts the three arms. The Bonferroni interval is the 98.33% interval (95% divided by three arms) and only makes multiplicity visible; the gate uses the raw 95% CI.

<!-- BEGIN GENERATED:gate -->
**Regime 1: kickoff starter (oracle-starter upper bound), GATING** (n = 2133)

| arm | log loss | delta vs control | 95% CI | p (two-sided) | Holm p | Bonferroni 98.33% CI | upper bound < 0 |
|---|---:|---:|---|---:|---:|---|---|
| Control (V0) | 0.6337 | 0 | | | | | |
| Arm A: replacement-level prior, k = 200 | 0.6339 | +0.0002 | [-0.0003, +0.0008] | 0.3788 | 1.0000 | [-0.0004, +0.0009] | FAIL |
| Arm B: replacement-level prior, k = 100 | 0.6336 | -0.0001 | [-0.0006, +0.0005] | 0.8317 | 1.0000 | [-0.0007, +0.0006] | FAIL |
| Arm C: Arm A + QB continuity features | 0.6334 | -0.0002 | [-0.0009, +0.0005] | 0.5355 | 1.0000 | [-0.0010, +0.0006] | FAIL |

**Regime 2: Tuesday-plausible proxy, within-regime control, stress test** (n = 2133)

| arm | log loss | delta vs control | 95% CI | p (two-sided) | Holm p | Bonferroni 98.33% CI | upper bound < 0 |
|---|---:|---:|---|---:|---:|---|---|
| Control (V0) | 0.6362 | 0 | | | | | |
| Arm A: replacement-level prior, k = 200 | 0.6364 | +0.0003 | [-0.0001, +0.0006] | 0.1548 | 0.3096 | [-0.0002, +0.0007] | FAIL |
| Arm B: replacement-level prior, k = 100 | 0.6363 | +0.0001 | [-0.0002, +0.0005] | 0.4790 | 0.4790 | [-0.0003, +0.0006] | FAIL |
| Arm C: Arm A + QB continuity features | 0.6366 | +0.0004 | [+0.0000, +0.0009] | 0.0344 | 0.1032 | [-0.0001, +0.0009] | FAIL |

Supplementary: Regime 2 arms against the Regime 1 oracle control (V0 with the kickoff starter):

| arm (R2) | delta vs V0 (R1) | 95% CI |
|---|---:|---|
| Control (V0) | +0.0025 | [+0.0012, +0.0039] |
| Arm A: replacement-level prior, k = 200 | +0.0027 | [+0.0013, +0.0042] |
| Arm B: replacement-level prior, k = 100 | +0.0026 | [+0.0012, +0.0041] |
| Arm C: Arm A + QB continuity features | +0.0029 | [+0.0015, +0.0044] |
<!-- END GENERATED:gate -->

Findings:

- Regime 1: the deltas are +0.0002, -0.0001 and -0.0002, every CI contains zero. An improvement of the size the error audit sketched (about 0.003 if a quarter of the QB-change excess were recovered) is excluded for every arm; the lowest lower bound is -0.0009.
- Regime 2: the control itself is worse than the oracle control by +0.0025 [+0.0012, +0.0039]. That gap is the cost of not knowing late-week starter changes and it is larger than any arm effect. Arm C is the worst arm in Regime 2 (+0.0004, raw p 0.0344, Holm 0.1032).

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
| Realized QB-change games | 467 | A | +0.0004 | [-0.0004, +0.0012] |
| Realized QB-change games | 467 | B | +0.0002 | [-0.0006, +0.0009] |
| Realized QB-change games | 467 | C | +0.0005 | [-0.0006, +0.0015] |
| QB-change and >= 10 pp discrepancy games | 181 | A | -0.0000 | [-0.0012, +0.0011] |
| QB-change and >= 10 pp discrepancy games | 181 | B | -0.0004 | [-0.0013, +0.0003] |
| QB-change and >= 10 pp discrepancy games | 181 | C | -0.0002 | [-0.0017, +0.0012] |
| Stable-QB games (regression check) | 1666 | A | +0.0002 | [-0.0002, +0.0006] |
| Stable-QB games (regression check) | 1666 | B | +0.0001 | [-0.0002, +0.0005] |
| Stable-QB games (regression check) | 1666 | C | +0.0004 | [-0.0000, +0.0009] |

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
| 2018 | 258 | -0.0003 [-0.0010, +0.0001] | -0.0003 [-0.0009, +0.0001] | -0.0002 [-0.0008, +0.0001] |
| 2019 | 259 | -0.0000 [-0.0003, +0.0004] | -0.0000 [-0.0003, +0.0004] | -0.0000 [-0.0003, +0.0004] |
| 2020 | 261 | +0.0020 [+0.0006, +0.0031] | +0.0010 [+0.0002, +0.0018] | +0.0023 [+0.0007, +0.0038] |
| 2021 | 271 | +0.0001 [-0.0013, +0.0019] | +0.0002 [-0.0017, +0.0022] | +0.0012 [-0.0005, +0.0030] |
| 2022 | 269 | +0.0002 [-0.0006, +0.0009] | -0.0001 [-0.0008, +0.0005] | -0.0001 [-0.0012, +0.0008] |
| 2023 | 272 | +0.0001 [-0.0006, +0.0007] | +0.0005 [-0.0003, +0.0013] | +0.0003 [-0.0010, +0.0013] |
| 2024 | 272 | +0.0005 [-0.0005, +0.0016] | +0.0004 [-0.0002, +0.0010] | +0.0008 [+0.0000, +0.0016] |
| 2025 | 271 | -0.0004 [-0.0018, +0.0008] | -0.0007 [-0.0019, +0.0005] | -0.0006 [-0.0020, +0.0009] |

<!-- END GENERATED:diagnostics -->

Reading:

- QB-change games (Regime 1): all three arms improve (-0.0012, -0.0014, -0.0015). Only Arm B's CI excludes zero ([-0.0028, -0.0001]). In the QB-change and >= 10 pp slice the gains are larger (-0.0023, -0.0031, -0.0040; B and C exclude zero). These are oracle-starter slices, and they are small next to the QB-change excess versus the market of +0.0483 per game found by the error audit.
- Stable-QB games (regression check): Arm A is worse (+0.0006 [+0.0001, +0.0012]), Arm B is +0.0003 and Arm C is flat (+0.0001). The QB-change gain is not free, and weighted by the 467 and 1,666 games the two effects cancel in the global delta.
- Regime 2: the QB-change gains disappear (+0.0004, +0.0002, +0.0005) and the stable-QB slice does not improve. Without late-week starter information the replacement prior has nothing to correct.
- Seasons: no arm improves consistently. In Regime 1 Arm A is worse in 2019 and 2023 (CIs above zero) and better in 2022 by a noise-sized amount; no season CI excludes zero for Arms B and C. In Regime 2 Arm C is worse in 2020 and 2024 (lower bounds +0.0007 and +0.0000), Arm A and Arm B in 2020 as well.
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
uv run --frozen python scripts/audit_p3_1_qb_valuation.py --expect-vintage nflverse-pbp-2015-2025-3800339b6ad915fc
```

`--expect-vintage` stops the run if the local PBP files differ from the vintage used here. nflverse revises files in place; a different vintage is a different experiment and must be recomputed in full, not spliced. The run takes about two minutes on four cores.

Boundary:

- **NO-GO.** No arm passes the Regime 1 gate and none survives Regime 2. A `src/` PR implementing any arm is not warranted.
- Adopting a future QB-valuation arm needs its own `src/` PR that implements only the passing arm, carries a test that changes results and inputs from week W on and checks that earlier predictions do not move, and passes the baseline gate again with its CI.
- What the data say about the next lever, without authorizing it: the 0.0025 gap between the oracle and the Tuesday-plausible control is larger than every arm effect, so what limits the QB-change leak is knowing who starts, not how a known starter is valued. A starter-identity input that exists on Tuesday belongs to P2c. It is not tested here.
