# Weather feature ablation (offline)

Read-only measurement of two pre-registered LightGBM weather arms against the adopted
baseline. Nothing in this file authorizes a production code change or `P3.4`.

## Verdict

**NO-GO keep as-is.**

GO for a later production PR only if the arm's paired model_only log-loss delta versus control has a 95% CI strictly below 0 and neither model_only nor ens log loss or Brier worsens beyond the existing gate tolerances (0.0015 / 0.0007).

This PR authorizes ZERO production changes. A GO label would only mean a later src/ PR could be proposed. NO-GO means keep the current weather features.

Measured paired deltas versus control, model_only log loss:

- **arm_a:** +0.0002 [-0.0003, +0.0008]
- **arm_b:** +0.0005 [+0.0001, +0.0008]

## Why this run exists

GitHub **#59** showed that historical nflverse `temp`/`wind` are post-game PFR kickoff
backfills, while live Tuesday inference fills missing outdoor weather with 58 F / 7 mph.
That is train/serve skew and historical lookahead. This run measures two closed
counterfactuals on the adopted vintage. It does not fit a point-in-time weather model.

## Arms

- **Control:** current `feature_columns` (`dome`, `temp`, `wind`) after `features/build.py` fills.
- **Arm A:** drop `temp` and `wind` from LightGBM `feature_columns`; keep `dome`.
- **Arm B:** keep `dome`, `temp`, `wind`, and set every outdoor row to 58 F / 7 mph on
  train and prediction folds. Dome/closed keep 70 F / 0 mph.

## Provenance

- `repository_commit_sha`: `7b221851dcdf29c961bcc3cf29cf4b435c8d3dcf`
- PBP vintage: `nflverse-pbp-2015-2025-2ba7582de4753104`
- adopted vintage match: `true`
- `reports/baseline_components.parquet` SHA-256: `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`
- control components match cache: `true`
- scored n: `2133`
- scored game id SHA-256: `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- Odds API calls: `0`
- download inside this script: `false`
- schedules SHA-256 on this machine: `50cab39a5b440708c610029a4510f7d8d0613730c7fa43a694646593cd086363`
- injuries SHA-256 on this machine: `761182bd9ba7875b47a2ccb051d140c1045fe0ff957dbb7c5891f248d816b5d2`
- protected hashes unchanged: `true`

The adopted Phase B pin recorded a different schedules SHA-256 because that drop is not
on this machine. Control LightGBM, Elo, Kalman and market columns still match the
adopted cache bit-exactly on 2,761 component rows, and the restacked gate metrics match
`reports/baseline_2018_2025.json`.

## Overall gate metrics

| arm | model_only log loss | model_only Brier | ens log loss | ens Brier | gate vs adopted |
| --- | ---: | ---: | ---: | ---: | --- |
| control | 0.633669 | 0.221341 | 0.611081 | 0.211564 | pass |
| arm_a | 0.633916 | 0.221453 | 0.610955 | 0.211512 | pass |
| arm_b | 0.634126 | 0.221552 | 0.611017 | 0.211535 | pass |

Existing gate tolerances: log loss `0.0015`, Brier `0.0007`. A fail is a worsening
beyond those tolerances versus the adopted baseline. Deltas below are arm minus reference.

## Paired bootstrap

2-week block bootstrap stratified by season, 10,000 replicates, seed 20260, percentile 95% CI.

| comparison | source | delta log loss (95% CI) | delta Brier (95% CI) | n |
| --- | --- | --- | --- | ---: |
| arm_a minus control | model_only | +0.0002 [-0.0003, +0.0008] | +0.0001 [-0.0001, +0.0004] | 2133 |
| arm_a minus control | ens | -0.0001 [-0.0004, +0.0001] | -0.0001 [-0.0002, +0.0000] | 2133 |
| arm_b minus control | model_only | +0.0005 [+0.0001, +0.0008] | +0.0002 [+0.0000, +0.0004] | 2133 |
| arm_b minus control | ens | -0.0001 [-0.0002, +0.0001] | -0.0000 [-0.0001, +0.0000] | 2133 |
| arm_a minus arm_b | model_only | -0.0002 [-0.0007, +0.0003] | -0.0001 [-0.0003, +0.0001] | 2133 |
| arm_a minus arm_b | ens | -0.0001 [-0.0003, +0.0002] | -0.0000 [-0.0001, +0.0001] | 2133 |

## Outdoor vs dome/closed

| slice | n | arm | model_only log loss | model_only Brier | ens log loss | ens Brier |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| outdoor | 1491 | control | 0.633638 | 0.221488 | 0.613705 | 0.212978 |
| outdoor | 1491 | arm_a | 0.634185 | 0.221710 | 0.613521 | 0.212899 |
| outdoor | 1491 | arm_b | 0.634308 | 0.221779 | 0.613680 | 0.212962 |
| dome_closed | 642 | control | 0.633741 | 0.221001 | 0.604987 | 0.208279 |
| dome_closed | 642 | arm_a | 0.633292 | 0.220856 | 0.604996 | 0.208289 |
| dome_closed | 642 | arm_b | 0.633705 | 0.221025 | 0.604833 | 0.208221 |

Slice paired deltas are descriptive. They are not a gate.

| slice | comparison | source | delta log loss (95% CI) | delta Brier (95% CI) |
| --- | --- | --- | --- | --- |
| outdoor | arm_a minus control | model_only | +0.0005 [-0.0001, +0.0012] | +0.0002 [-0.0000, +0.0005] |
| outdoor | arm_a minus control | ens | -0.0002 [-0.0004, +0.0001] | -0.0001 [-0.0002, +0.0000] |
| outdoor | arm_b minus control | model_only | +0.0007 [+0.0002, +0.0012] | +0.0003 [+0.0001, +0.0005] |
| outdoor | arm_b minus control | ens | -0.0000 [-0.0002, +0.0001] | -0.0000 [-0.0001, +0.0000] |
| outdoor | arm_a minus arm_b | model_only | -0.0001 [-0.0007, +0.0004] | -0.0001 [-0.0003, +0.0002] |
| outdoor | arm_a minus arm_b | ens | -0.0002 [-0.0004, +0.0001] | -0.0001 [-0.0002, +0.0000] |
| dome_closed | arm_a minus control | model_only | -0.0004 [-0.0013, +0.0004] | -0.0001 [-0.0005, +0.0002] |
| dome_closed | arm_a minus control | ens | +0.0000 [-0.0005, +0.0005] | +0.0000 [-0.0002, +0.0002] |
| dome_closed | arm_b minus control | model_only | -0.0000 [-0.0005, +0.0004] | +0.0000 [-0.0002, +0.0002] |
| dome_closed | arm_b minus control | ens | -0.0002 [-0.0004, +0.0001] | -0.0001 [-0.0002, +0.0000] |
| dome_closed | arm_a minus arm_b | model_only | -0.0004 [-0.0012, +0.0004] | -0.0002 [-0.0006, +0.0002] |
| dome_closed | arm_a minus arm_b | ens | +0.0002 [-0.0002, +0.0006] | +0.0001 [-0.0001, +0.0003] |

## By season

| season | n | arm | model_only log loss | model_only Brier | ens log loss | ens Brier |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| 2018 | 258 | control | 0.632737 | 0.222228 | 0.618368 | 0.214836 |
| 2018 | 258 | arm_a | 0.632110 | 0.221898 | 0.618323 | 0.214820 |
| 2018 | 258 | arm_b | 0.632730 | 0.222178 | 0.618364 | 0.214834 |
| 2019 | 259 | control | 0.642378 | 0.224849 | 0.622953 | 0.216845 |
| 2019 | 259 | arm_a | 0.642718 | 0.225074 | 0.622879 | 0.216813 |
| 2019 | 259 | arm_b | 0.642769 | 0.225051 | 0.622972 | 0.216856 |
| 2020 | 261 | control | 0.616599 | 0.212805 | 0.588198 | 0.200805 |
| 2020 | 261 | arm_a | 0.616712 | 0.212846 | 0.588342 | 0.200868 |
| 2020 | 261 | arm_b | 0.617073 | 0.213025 | 0.588341 | 0.200849 |
| 2021 | 271 | control | 0.643586 | 0.224903 | 0.623147 | 0.216865 |
| 2021 | 271 | arm_a | 0.643887 | 0.225119 | 0.623690 | 0.217126 |
| 2021 | 271 | arm_b | 0.644525 | 0.225339 | 0.623378 | 0.216983 |
| 2022 | 269 | control | 0.637590 | 0.223555 | 0.610389 | 0.211546 |
| 2022 | 269 | arm_a | 0.638605 | 0.223992 | 0.609837 | 0.211325 |
| 2022 | 269 | arm_b | 0.637908 | 0.223680 | 0.610150 | 0.211442 |
| 2023 | 272 | control | 0.653999 | 0.230580 | 0.628091 | 0.218852 |
| 2023 | 272 | arm_a | 0.654815 | 0.230979 | 0.628073 | 0.218805 |
| 2023 | 272 | arm_b | 0.654642 | 0.230946 | 0.627933 | 0.218773 |
| 2024 | 272 | control | 0.605521 | 0.208510 | 0.586327 | 0.199734 |
| 2024 | 272 | arm_a | 0.605333 | 0.208329 | 0.585528 | 0.199365 |
| 2024 | 272 | arm_b | 0.605843 | 0.208626 | 0.586199 | 0.199675 |
| 2025 | 271 | control | 0.636709 | 0.223213 | 0.611229 | 0.213041 |
| 2025 | 271 | arm_a | 0.636883 | 0.223282 | 0.611037 | 0.212988 |
| 2025 | 271 | arm_b | 0.637261 | 0.223471 | 0.610868 | 0.212885 |

Season paired deltas are descriptive. They are not a gate.

| season | comparison | source | delta log loss (95% CI) | delta Brier (95% CI) |
| --- | --- | --- | --- | --- |
| 2018 | arm_a minus control | model_only | -0.0006 [-0.0021, +0.0011] | -0.0003 [-0.0010, +0.0004] |
| 2018 | arm_a minus control | ens | -0.0000 [-0.0001, +0.0000] | -0.0000 [-0.0001, +0.0000] |
| 2018 | arm_b minus control | model_only | -0.0000 [-0.0012, +0.0014] | -0.0001 [-0.0006, +0.0006] |
| 2018 | arm_b minus control | ens | -0.0000 [-0.0001, +0.0001] | -0.0000 [-0.0000, +0.0000] |
| 2018 | arm_a minus arm_b | model_only | -0.0006 [-0.0010, -0.0002] | -0.0003 [-0.0005, -0.0001] |
| 2018 | arm_a minus arm_b | ens | -0.0000 [-0.0001, +0.0000] | -0.0000 [-0.0000, +0.0000] |
| 2019 | arm_a minus control | model_only | +0.0003 [-0.0013, +0.0017] | +0.0002 [-0.0005, +0.0008] |
| 2019 | arm_a minus control | ens | -0.0001 [-0.0002, +0.0000] | -0.0000 [-0.0001, +0.0000] |
| 2019 | arm_b minus control | model_only | +0.0004 [-0.0006, +0.0017] | +0.0002 [-0.0002, +0.0007] |
| 2019 | arm_b minus control | ens | +0.0000 [-0.0000, +0.0001] | +0.0000 [-0.0000, +0.0000] |
| 2019 | arm_a minus arm_b | model_only | -0.0001 [-0.0011, +0.0009] | +0.0000 [-0.0005, +0.0004] |
| 2019 | arm_a minus arm_b | ens | -0.0001 [-0.0002, +0.0000] | -0.0000 [-0.0001, -0.0000] |
| 2020 | arm_a minus control | model_only | +0.0001 [-0.0011, +0.0014] | +0.0000 [-0.0005, +0.0006] |
| 2020 | arm_a minus control | ens | +0.0001 [-0.0001, +0.0004] | +0.0001 [-0.0000, +0.0002] |
| 2020 | arm_b minus control | model_only | +0.0005 [-0.0006, +0.0013] | +0.0002 [-0.0002, +0.0006] |
| 2020 | arm_b minus control | ens | +0.0001 [-0.0000, +0.0004] | +0.0000 [-0.0000, +0.0001] |
| 2020 | arm_a minus arm_b | model_only | -0.0004 [-0.0016, +0.0009] | -0.0002 [-0.0007, +0.0004] |
| 2020 | arm_a minus arm_b | ens | +0.0000 [-0.0002, +0.0002] | +0.0000 [-0.0001, +0.0001] |
| 2021 | arm_a minus control | model_only | +0.0003 [-0.0015, +0.0021] | +0.0002 [-0.0005, +0.0010] |
| 2021 | arm_a minus control | ens | +0.0005 [+0.0000, +0.0011] | +0.0003 [+0.0001, +0.0005] |
| 2021 | arm_b minus control | model_only | +0.0009 [-0.0001, +0.0016] | +0.0004 [-0.0000, +0.0007] |
| 2021 | arm_b minus control | ens | +0.0002 [-0.0003, +0.0008] | +0.0001 [-0.0001, +0.0004] |
| 2021 | arm_a minus arm_b | model_only | -0.0006 [-0.0021, +0.0009] | -0.0002 [-0.0009, +0.0005] |
| 2021 | arm_a minus arm_b | ens | +0.0003 [-0.0002, +0.0007] | +0.0001 [-0.0000, +0.0003] |
| 2022 | arm_a minus control | model_only | +0.0010 [-0.0007, +0.0029] | +0.0004 [-0.0003, +0.0013] |
| 2022 | arm_a minus control | ens | -0.0006 [-0.0013, +0.0002] | -0.0002 [-0.0005, +0.0001] |
| 2022 | arm_b minus control | model_only | +0.0003 [-0.0006, +0.0012] | +0.0001 [-0.0003, +0.0005] |
| 2022 | arm_b minus control | ens | -0.0002 [-0.0007, +0.0002] | -0.0001 [-0.0003, +0.0001] |
| 2022 | arm_a minus arm_b | model_only | +0.0007 [-0.0008, +0.0024] | +0.0003 [-0.0004, +0.0011] |
| 2022 | arm_a minus arm_b | ens | -0.0003 [-0.0009, +0.0003] | -0.0001 [-0.0004, +0.0001] |
| 2023 | arm_a minus control | model_only | +0.0008 [-0.0009, +0.0027] | +0.0004 [-0.0005, +0.0013] |
| 2023 | arm_a minus control | ens | -0.0000 [-0.0005, +0.0004] | -0.0000 [-0.0003, +0.0002] |
| 2023 | arm_b minus control | model_only | +0.0006 [-0.0006, +0.0019] | +0.0004 [-0.0002, +0.0009] |
| 2023 | arm_b minus control | ens | -0.0002 [-0.0005, +0.0002] | -0.0001 [-0.0002, +0.0001] |
| 2023 | arm_a minus arm_b | model_only | +0.0002 [-0.0018, +0.0026] | +0.0000 [-0.0009, +0.0011] |
| 2023 | arm_a minus arm_b | ens | +0.0001 [-0.0002, +0.0004] | +0.0000 [-0.0001, +0.0002] |
| 2024 | arm_a minus control | model_only | -0.0002 [-0.0012, +0.0007] | -0.0002 [-0.0006, +0.0002] |
| 2024 | arm_a minus control | ens | -0.0008 [-0.0019, +0.0002] | -0.0004 [-0.0009, +0.0001] |
| 2024 | arm_b minus control | model_only | +0.0003 [-0.0007, +0.0014] | +0.0001 [-0.0004, +0.0006] |
| 2024 | arm_b minus control | ens | -0.0001 [-0.0005, +0.0002] | -0.0001 [-0.0002, +0.0001] |
| 2024 | arm_a minus arm_b | model_only | -0.0005 [-0.0020, +0.0010] | -0.0003 [-0.0010, +0.0004] |
| 2024 | arm_a minus arm_b | ens | -0.0007 [-0.0019, +0.0004] | -0.0003 [-0.0009, +0.0002] |
| 2025 | arm_a minus control | model_only | +0.0002 [-0.0012, +0.0016] | +0.0001 [-0.0006, +0.0007] |
| 2025 | arm_a minus control | ens | -0.0002 [-0.0013, +0.0010] | -0.0001 [-0.0005, +0.0005] |
| 2025 | arm_b minus control | model_only | +0.0006 [-0.0002, +0.0015] | +0.0003 [-0.0001, +0.0007] |
| 2025 | arm_b minus control | ens | -0.0004 [-0.0007, +0.0000] | -0.0002 [-0.0003, +0.0000] |
| 2025 | arm_a minus arm_b | model_only | -0.0004 [-0.0020, +0.0010] | -0.0002 [-0.0009, +0.0005] |
| 2025 | arm_a minus arm_b | ens | +0.0002 [-0.0008, +0.0014] | +0.0001 [-0.0003, +0.0007] |

## Gate deltas versus the adopted baseline

| arm | source | metric | delta | beyond tolerance |
| --- | --- | --- | ---: | --- |
| control | model_only | log_loss | +0.0000 | no |
| control | model_only | brier | +0.0000 | no |
| control | ens | log_loss | +0.0000 | no |
| control | ens | brier | +0.0000 | no |
| arm_a | model_only | log_loss | +0.0002 | no |
| arm_a | model_only | brier | +0.0001 | no |
| arm_a | ens | log_loss | -0.0001 | no |
| arm_a | ens | brier | -0.0001 | no |
| arm_b | model_only | log_loss | +0.0005 | no |
| arm_b | model_only | brier | +0.0002 | no |
| arm_b | ens | log_loss | -0.0001 | no |
| arm_b | ens | brier | -0.0000 | no |

## What this does not say

Arm A and Arm B are historical counterfactuals. Neither estimates a point-in-time
weather model. Control still trains on post-game nflverse weather. This report
authorizes zero production changes, including if a later reader treats a GO label
as a proposal for a separate `src/` PR.
