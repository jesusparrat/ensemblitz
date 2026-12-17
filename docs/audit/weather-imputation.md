# Weather imputation diagnosis

Read-only measurement of how schedule weather enters `MODEL_ONLY`. Nothing in this file authorizes a production code change or `P3.4`.

## Temporal Validity Restriction

1. **Control (V0) lookahead risk.** Historical nflverse `temp` and `wind` must not be treated as Tuesday pre-game forecasts.
   - Temperature: class **(c) observation with unknown temporal provenance**. The nflverse play-by-play dictionary (nflreadr `dictionary_pbp.csv`, field `temp`) says "The temperature at the stadium only for 'roof' = 'outdoors' or 'open'. (Source: Pro-Football-Reference)". The nfldata `DATASETS.md` games table says "The temperature at the stadium (for `outdoors` and `open` only)". Neither text says the value is a pre-kickoff forecast, and neither stores the clock time of the reading. It is also not proven to be the kickoff observation.
   - Wind: class **(c) observation with unknown temporal provenance**. The same dictionary says "The speed of the wind in miles/hour only for 'roof' = 'outdoors' or 'open'. (Source: Pro-Football-Reference)". `DATASETS.md` says "The speed of the wind in miles/hour (for `outdoors` and `open` only)". Same gap: no forecast label and no observation timestamp.
   - Because both fields are class (c), **V0 log loss on 2018-2025 is potentially contaminated by lookahead** relative to Tuesday live inference. A kickoff reading, or a value filled after the game, was not available on Tuesday.
2. **Arm S** is a train/serve skew diagnostic: LightGBM trains on the historical filled weather and is served the static 2026 defaults at prediction time. It is not an estimate of point-in-time weather performance.
3. **Arm D** is an ablation of the current historical pipeline: `temp` and `wind` are dropped and `dome` is kept in both train and eval. It is not an evaluation of point-in-time weather.
4. **Non-authorization.** This report authorizes neither any production code change nor `P3.4`.

## Code path

Proven by reading the lines below and by `assert_source_contract()` in `scripts/diag_weather_imputation.py` on this run.

- `src/ensemblitz/features/build.py:170` sets dome and closed-roof games to 70 F and outdoor missing temperature to 58 F.
- `src/ensemblitz/features/build.py:171` sets dome and closed-roof wind to 0 mph and outdoor missing wind to 7 mph.
- `src/ensemblitz/features/build.py:173` sets `weather_known` only when raw `temp` and raw `wind` are both non-missing. `feature_columns(False)` does not include `weather_known`. The model-only LightGBM columns that are weather are `dome`, `temp`, `wind` (`features/build.py:256-258`).
- Live 2026 inference: `predict.py:134-136` fits LightGBM with `feature_columns(False)` on the unplayed target. Those rows already carry the fill from `build.py:170-171`. `predict.py:316-317` then stores `temp` and `wind` as null in the published context when `weather_known` is 0, so the snapshot hides a value the model still received.
- `build_frame` (`predict.py:119-126`) never reads `pit/`. PIT weather is a forecast archive (`observation_type` on the stored records) and is not a model input.

## Provenance

- `repository_commit_sha`: `6717a2ddbdfedcdf3674422f1725440b657abb81`
- `inputs_clean_at_run`: `true`
- Download started `2026-12-17T17:47:48Z`, finished `2026-12-17T17:47:55Z`.
- Observed PBP vintage id: `nflverse-pbp-2015-2025-2ba7582de4753104`.
- Reference vintage `af7d6ab19259fb2a` match: `false`.
- `reports/baseline_components.parquet` SHA-256 before and after: `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6`.
- Untouched: `true`.

Per-file SHA-256 of the `/tmp/nflverse` drop (not committed):

- schedules: `9bf5008d54550e6672e1d8f4c653fb9435b6fb1e997b3916edf3588961e942c1`
- injuries: `83ac7f07f0ed518cd4487636dc5a7fe0a62d8049e7011e209ac2ec36dbc57938`
- pbp 2015: `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` (48122 rows)
- pbp 2016: `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` (47651 rows)
- pbp 2017: `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` (47245 rows)
- pbp 2018: `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` (47109 rows)
- pbp 2019: `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` (47260 rows)
- pbp 2020: `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` (47705 rows)
- pbp 2021: `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` (49922 rows)
- pbp 2022: `55f6fe611f5dc68f20e22839b3ccfdf7e51e396d271ce7d691d3fb55143d9101` (49434 rows)
- pbp 2023: `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` (49665 rows)
- pbp 2024: `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` (49492 rows)
- pbp 2025: `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` (48771 rows)

Assumptions checked in code on this run:

- Fill counts use raw `temp`/`wind` before `build.py:170`. A missing raw value is never counted as observed.
- Dome follows `roof in ('dome', 'closed')`. A missing `roof` is outdoor in that function. Those rows are counted inside the outdoor-missing class and also listed as `roof_missing`.
- Arm S replaces weather only on the LightGBM test batch, from the 2016 warmup fold through 2025. Training rows keep historical filled weather. The stack is then `walk_forward_model_only` on that frame.
- Arm D uses `feature_columns(False)` minus `temp` and `wind`.
- No `Ensemble` object is constructed. `spread_line` and `market_*` are absent from the stack frame.
- Kalman hyperparameters are the checked-in `models/kf_params.json` (read, not rewritten).
- Extreme weather reuses `odds/report.py:75-84`: outdoor and (observed temp <= 32 F or observed wind >= 15 mph). A missing field does not trip its threshold.
- Holm-Bonferroni uses m = 2 inside each reported family (Arm S vs V0 and Arm D vs V0). The global family is the only gating comparison this diagnosis defines, and it does not authorize a model change. Slice families are labelled non-gating.
- Paired delta is arm log loss minus V0 log loss. A negative delta is a lower log loss than V0. Intervals are the 2.5 and 97.5 percentiles of 10,000 stratified 2-week block bootstrap means, seed 20260. The two-sided p-value is the p3.1 bootstrap p (`(count + 1) / (reps + 1)`, doubled, capped at 1).

## Raw fill accounting

Counts are games after `clean_schedules` (0 rows dropped on this drop). Rates are the count divided by the season's games. Partial missingness (temp missing XOR wind missing), all seasons: **0**.

| season | n | dome/closed -> 70 F / 0 mph | outdoor both missing -> 58 F / 7 mph | outdoor both observed | temp missing only | wind missing only | roof missing | outdoor raw temp = 58 | outdoor raw wind = 7 | both raw = 58 and 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2015 | 267 | 62 (0.232) | 4 (0.015) | 201 (0.753) | 0 (0.000) | 0 (0.000) | 0 | 6 | 13 | 1 |
| 2016 | 267 | 67 (0.251) | 2 (0.007) | 198 (0.742) | 0 (0.000) | 0 (0.000) | 0 | 6 | 22 | 1 |
| 2017 | 267 | 62 (0.232) | 5 (0.019) | 200 (0.749) | 0 (0.000) | 0 (0.000) | 0 | 1 | 18 | 0 |
| 2018 | 267 | 65 (0.243) | 5 (0.019) | 197 (0.738) | 0 (0.000) | 0 (0.000) | 0 | 3 | 14 | 0 |
| 2019 | 267 | 61 (0.228) | 10 (0.037) | 196 (0.734) | 0 (0.000) | 0 (0.000) | 0 | 6 | 21 | 0 |
| 2020 | 269 | 93 (0.346) | 0 (0.000) | 176 (0.654) | 0 (0.000) | 0 (0.000) | 0 | 1 | 17 | 1 |
| 2021 | 285 | 83 (0.291) | 11 (0.039) | 191 (0.670) | 0 (0.000) | 0 (0.000) | 0 | 2 | 11 | 0 |
| 2022 | 284 | 86 (0.303) | 91 (0.320) | 107 (0.377) | 0 (0.000) | 0 (0.000) | 0 | 2 | 8 | 0 |
| 2023 | 285 | 86 (0.302) | 41 (0.144) | 158 (0.554) | 0 (0.000) | 0 (0.000) | 0 | 3 | 15 | 1 |
| 2024 | 285 | 98 (0.344) | 5 (0.018) | 182 (0.639) | 0 (0.000) | 0 (0.000) | 0 | 3 | 15 | 0 |
| 2025 | 285 | 92 (0.323) | 4 (0.014) | 189 (0.663) | 0 (0.000) | 0 (0.000) | 0 | 2 | 20 | 0 |
| 2026 | 272 | 74 (0.272) | 154 (0.566) | 44 (0.162) | 0 (0.000) | 0 (0.000) | 11 | 0 | 9 | 0 |

2015-2025 pooled: n=3028, dome/closed filled 855 (0.2824), outdoor both missing 178 (0.0588), outdoor both observed 1995 (0.6589).
2026 raw schedules: n=272, played 208, dome/closed filled 74 (0.2721), outdoor both missing 154 (0.5662), outdoor both observed 44 (0.1618), roof missing (counted outdoor by `build.py`) 11.

Outdoor games whose raw reading is exactly 58 F or exactly 7 mph are observed, not fills. 2015-2026: temp = 58 on 35 outdoor games, wind = 7 on 183 outdoor games, both on 4 outdoor games. After `build.py`, `weather_known` stays 1 on those rows, so the site can tell them from a fill, and the model still sees the same 58 / 7 numbers.

Dome or closed-roof games are forced to 70 F / 0 mph even if a raw reading exists. Raw temp was present on 2 such games in this drop.

### 2026 published snapshots and PIT

Snapshot files: 21. Game rows across files (a game can appear in more than one snapshot): 312. Dome 65, outdoor with `weather_known` 0, outdoor with `weather_known` false 247. On the unknown outdoor rows the published `temp_f` / `wind_mph` are null (`predict.py:316-317`) while LightGBM was served 58 F / 7 mph.

PIT weather JSONL records under `pit/2026`: 44. observation_type values: ['forecast']. `predict.py` `build_frame` does not read them.

| snapshot | week | n | dome | outdoor known | outdoor unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| `predictions/2026/week11/20261117T204559Z.json` | 11 | 13 | 2 | 0 | 11 |
| `predictions/2026/week11/20261117T212330Z-cca816c5.json` | 11 | 13 | 2 | 0 | 11 |
| `predictions/2026/week11/20261117T212330Z.json` | 11 | 13 | 2 | 0 | 11 |
| `predictions/2026/week11/20261118T214136Z.json` | 11 | 13 | 2 | 0 | 11 |
| `predictions/2026/week11.json` | 11 | 13 | 2 | 0 | 11 |
| `predictions/2026/week12/20261117T204559Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261117T212330Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261117T220700Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261118T214136Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261124T182645Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261128T105756Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261128T121758Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12/20261128T124938Z.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week12.json` | 12 | 16 | 4 | 0 | 12 |
| `predictions/2026/week13/20261202T034349Z.json` | 13 | 14 | 3 | 0 | 11 |
| `predictions/2026/week13/20261205T031536Z.json` | 13 | 14 | 3 | 0 | 11 |
| `predictions/2026/week13/20261205T165645Z.json` | 13 | 14 | 3 | 0 | 11 |
| `predictions/2026/week14/20261208T191002Z.json` | 14 | 15 | 2 | 0 | 13 |
| `predictions/2026/week14/20261212T114014Z.json` | 14 | 15 | 2 | 0 | 13 |
| `predictions/2026/week14/20261212T235413Z.json` | 14 | 15 | 2 | 0 | 13 |
| `predictions/2026/week15/20261216T024149Z.json` | 15 | 16 | 4 | 0 | 12 |

## Delete-and-measure (`MODEL_ONLY`)

One PBP vintage, scoring frame n = 2133. V0 log loss 0.633669. Arm S log loss 0.633521. Arm D log loss 0.633917.

Global Holm is over the two comparisons against V0 (m = 2). A slice Holm is the same formula on that slice only and is not a gate.

| slice | gating | n | Arm S delta LL (95% CI) | Arm S p | Arm S Holm m=2 | Arm D delta LL (95% CI) | Arm D p | Arm D Holm m=2 |
| --- | --- | ---: | --- | ---: | ---: | --- | ---: | ---: |
| global | true | 2133 | -0.0001 [-0.0004, +0.0001] | 0.2328 | 0.4656 | +0.0002 [-0.0003, +0.0008] | 0.3752 | 0.4656 |
| outdoor_observed | false | 1327 | -0.0001 [-0.0004, +0.0003] | 0.7843 | 0.7843 | +0.0004 [-0.0003, +0.0010] | 0.2704 | 0.5407 |
| outdoor_missing_filled | false | 164 | -0.0000 [-0.0004, +0.0003] | 0.8433 | 0.8433 | +0.0021 [+0.0001, +0.0038] | 0.0362 | 0.0724 |
| dome | false | 642 | -0.0004 [-0.0006, -0.0002] | 0.0002 | 0.0004 | -0.0004 [-0.0013, +0.0004] | 0.2936 | 0.2936 |
| extreme_weather | false | 216 | +0.0001 [-0.0009, +0.0009] | 0.9221 | 1.0000 | +0.0003 [-0.0012, +0.0018] | 0.7421 | 1.0000 |
| season_2018 | false | 258 | -0.0001 [-0.0006, +0.0004] | 0.6015 | 0.8815 | -0.0006 [-0.0021, +0.0011] | 0.4408 | 0.8815 |
| season_2019 | false | 259 | -0.0003 [-0.0012, +0.0005] | 0.5021 | 1.0000 | +0.0003 [-0.0013, +0.0017] | 0.6487 | 1.0000 |
| season_2020 | false | 261 | -0.0006 [-0.0015, +0.0002] | 0.1662 | 0.3324 | +0.0001 [-0.0011, +0.0014] | 0.8769 | 0.8769 |
| season_2021 | false | 271 | +0.0003 [-0.0008, +0.0013] | 0.5715 | 1.0000 | +0.0003 [-0.0015, +0.0021] | 0.7495 | 1.0000 |
| season_2022 | false | 269 | -0.0004 [-0.0010, +0.0001] | 0.1332 | 0.2664 | +0.0010 [-0.0007, +0.0029] | 0.2762 | 0.2762 |
| season_2023 | false | 272 | +0.0003 [-0.0002, +0.0008] | 0.3192 | 0.6383 | +0.0008 [-0.0009, +0.0027] | 0.3778 | 0.6383 |
| season_2024 | false | 272 | -0.0003 [-0.0010, +0.0004] | 0.4616 | 0.9231 | -0.0002 [-0.0012, +0.0007] | 0.7101 | 0.9231 |
| season_2025 | false | 271 | -0.0001 [-0.0003, +0.0002] | 0.4958 | 0.9915 | +0.0002 [-0.0012, +0.0016] | 0.8217 | 0.9915 |

Scored-game class counts (raw, before fill), which are the slice denominators:

- `outdoor_observed`: 1327
- `dome_closed_filled_70_0`: 642
- `outdoor_both_missing_filled_58_7`: 164
- `extreme_weather`: 216

On dome games the served defaults match the historical fill (70 F / 0 mph), so the Arm S dome delta is the stack seeing other games' default-weather LightGBM probabilities, not a different dome feature. On outdoor games that were already filled 58 F / 7 mph, Arm S changes the feature only through that same stack path. The outdoor-missing Arm D interval sits above zero on 164 games and its slice Holm is 0.0724. That slice is not a gate.

## Intentional-break proof

Before the clean commit, one in-memory raw 2026 outdoor row (`2026_03_HOU_IND`, previously missing `temp` and `wind`) was set to `temp = 20.0`, `wind = 25.0` after load and before the fill classifier. The script exited 1. stderr was exactly:

```
FAIL synthetic non-missing outdoor reading temp=20.0 wind=25.0 on [2026_03_HOU_IND] before fill. The raw-missing detector would count it as observed outdoor instead of missing-outdoor-filled. Non-zero exit.
```

That edit was reverted. This report was written by the committed script at `6717a2ddbdfedcdf3674422f1725440b657abb81` with `inputs_clean_at_run: true`.

## What this does not say

Arm S does not estimate a point-in-time weather model. Arm D does not either. V0 is the historical pipeline, with the lookahead restriction above. No production change and no `P3.4` follow from these deltas.

