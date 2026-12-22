# PBP vintage Phase B prep diagnostic

Read-only attribution prep for Phase B. This page does not regenerate
`reports/baseline_components.parquet`, does not pin `reports/pbp_closed_hashes.json`,
and does not edit `src/`. Phase B is not executed.

## Verdict

**PREP COMPLETE (Phase B not executed)**

Observed byte vintage `nflverse-pbp-2015-2025-2ba7582de4753104`. Population is 2761 component games and 2133 scored ids. `market`/`elo`/`kf` bit parity is `true`. Real `Ensemble` metrics are in the gate table (within origin/main tolerances: `true`). 2015 hash must be pinned: `true`. This verdict does not authorize regenerating the cache or writing the manifest.

## 1. Input provenance snapshot

- `repository_commit_sha`: `78bae3107eda9e60789592262f9cca53e1a99ac2`
- `origin_main_sha`: `78bae3107eda9e60789592262f9cca53e1a99ac2`
- report generated UTC: `2026-12-22T15:39:22Z`
- download started UTC: `2026-12-22T15:37:44Z`
- download finished UTC: `2026-12-22T15:37:51Z`
- odds API calls: 0
- byte `vintage_id`: `nflverse-pbp-2015-2025-2ba7582de4753104`
- `uv.lock` SHA-256: `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b` (e2 `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b`)
- `models/kf_params.json` SHA-256: `dc2c3ee7f46589d37e0ca2538128d2e9b0db4fba00483db4bb4f9a672404a6bd` (e2 `dc2c3ee7f46589d37e0ca2538128d2e9b0db4fba00483db4bb4f9a672404a6bd`)
- `reports/baseline_components.parquet` SHA-256: `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6`
- schedules SHA-256: `59f09b86abb40d043a532ae67ed48a7dbbf4164e6a5edab0b7c0240f2bc627b7` rows 3300
- injuries SHA-256: `560379465fb710a97c5fa937da27d2de991eac68b4cdf503f3d225596186af4c` rows 60788
- schedules match e2: `false`
- schedules match Phase A: `false`
- injuries match e2: `true`
- injuries match Phase A: `true`
- protected files untouched: `true`

Library versions:

- `lightgbm`: `4.7.0`
- `numpy`: `2.5.5`
- `pandas`: `3.1.1`
- `scikit-learn`: `1.9.1`

### PBP 2015-2025

| season | file SHA-256 | e2 SHA-256 | bytes match e2 | schema_hash | season_pbp_hash | rows | bytes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2015 | `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` | `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` | true | `82accb216a792c15` | `cc425bb801a576a0adee6cd5a9c0d919cc8c7343e3ead31e7437f3ccf3b871bc` | 48122 | 631716 |
| 2016 | `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` | `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` | true | `82accb216a792c15` | `b432286790327a7e90d547ba2ebc3df9f274ba24bbddb3b06773c92fe0e9d3a5` | 47651 | 615156 |
| 2017 | `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` | `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` | true | `82accb216a792c15` | `963634488b683124a4763f3c5fc6102c5210721774b52778c647de9bc0436deb` | 47245 | 611853 |
| 2018 | `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` | `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` | true | `82accb216a792c15` | `5d33e1162a436e7d44517706bce30c37347717ed9759d3be2e7091146ef196e6` | 47109 | 608162 |
| 2019 | `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` | `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` | true | `82accb216a792c15` | `e39aa5b0d07704e269cce11356c2ba260e7d76e299fc661d10cb9d5308b03513` | 47260 | 608925 |
| 2020 | `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` | `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` | true | `82accb216a792c15` | `9d4a2f85fffadfe4e51385b27794772ab040d18f40c7728a1b52487cdfb34854` | 47705 | 612019 |
| 2021 | `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` | `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` | true | `82accb216a792c15` | `23991f84dbd4729c74868e1ad5686b1f3ede1b244cefc25a73cb4cbfcd7a7306` | 49922 | 642038 |
| 2022 | `55f6fe611f5dc68f20e22839b3ccfdf7e51e396d271ce7d691d3fb55143d9101` | `5036df4554101ba84ba0e18bc9df3e7369d9f6fec9e48c3a7fcc354b582bcc35` | false | `82accb216a792c15` | `072f1e596f95cbf415b7d9d03fb9d37d4dee514d5246d10030c254338f67c88e` | 49434 | 635325 |
| 2023 | `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` | `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` | true | `82accb216a792c15` | `004f2e37929db32b6ee58d547677c5801d7a8e6b283eb10445100dc8921a4199` | 49665 | 637977 |
| 2024 | `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` | `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` | true | `82accb216a792c15` | `b497a94234088a57528b1ddc5b50e1acc532d31005372fd9d32d0dd4bb34fe5b` | 49492 | 634957 |
| 2025 | `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` | `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` | true | `82accb216a792c15` | `308b376ba9aca897cbf31b84c222a974e3418d94e382778480a272935a3978fa` | 48771 | 638584 |

PBP schema (first season, `check_baseline.schema_hash` recipe uses sorted name and dtype):

| column | dtype |
| --- | --- |
| `game_id` | `str` |
| `season` | `int32` |
| `week` | `int32` |
| `season_type` | `str` |
| `posteam` | `str` |
| `defteam` | `str` |
| `epa` | `float64` |
| `success` | `float64` |
| `pass` | `float64` |
| `rush` | `float64` |
| `qb_dropback` | `float64` |
| `qb_kneel` | `float64` |
| `qb_spike` | `float64` |
| `special` | `float64` |
| `play_type` | `str` |
| `passer_player_id` | `str` |
| `drive` | `float64` |
| `fixed_drive` | `float64` |
| `fixed_drive_result` | `str` |
| `sack` | `float64` |

Schedules schema:

| column | dtype |
| --- | --- |
| `game_id` | `str` |
| `season` | `int32` |
| `game_type` | `str` |
| `week` | `int32` |
| `gameday` | `str` |
| `weekday` | `str` |
| `gametime` | `str` |
| `away_team` | `str` |
| `away_score` | `float64` |
| `home_team` | `str` |
| `home_score` | `float64` |
| `location` | `str` |
| `result` | `float64` |
| `total` | `float64` |
| `overtime` | `float64` |
| `old_game_id` | `str` |
| `gsis` | `float64` |
| `nfl_detail_id` | `str` |
| `pfr` | `str` |
| `pff` | `float64` |
| `espn` | `str` |
| `ftn` | `float64` |
| `away_rest` | `int32` |
| `home_rest` | `int32` |
| `away_moneyline` | `float64` |
| `home_moneyline` | `float64` |
| `spread_line` | `float64` |
| `away_spread_odds` | `float64` |
| `home_spread_odds` | `float64` |
| `total_line` | `float64` |
| `under_odds` | `float64` |
| `over_odds` | `float64` |
| `div_game` | `int32` |
| `roof` | `str` |
| `surface` | `str` |
| `temp` | `float64` |
| `wind` | `float64` |
| `away_qb_id` | `str` |
| `home_qb_id` | `str` |
| `away_qb_name` | `str` |
| `home_qb_name` | `str` |
| `away_coach` | `str` |
| `home_coach` | `str` |
| `referee` | `str` |
| `stadium_id` | `str` |
| `stadium` | `str` |

Injuries schema:

| column | dtype |
| --- | --- |
| `season` | `float64` |
| `week` | `float64` |
| `team` | `str` |
| `gsis_id` | `str` |
| `position` | `str` |
| `report_status` | `str` |
| `practice_status` | `str` |
| `date_modified` | `datetime64[us, UTC]` |

## 2. 2015 warm-up check

- `config.FIRST_SEASON`: 2015
- `config.WARMUP_SEASON`: 2016
- `check_baseline.closed_seasons()`: [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]
- closed seasons start at: 2016
- 2015 schedule games loaded by `make_features`: 267
- 2015 played games: 267
- 2015 team-game PBP aggregates: 534
- 2016+ games compared: 3033
- ratings move when 2015 is dropped: `true`
- Kalman `kf_margin` 2016+ `n_diff` without 2015: 3033
- Kalman `kf_margin` 2016+ `max_abs` without 2015: 8.394943712796408
- LightGBM train rows from 2015 in the 2016 week 1 fold: 267
- 2015 hash must be pinned: `true`
- cache `elo_prob`/`elo_margin` bit-equal to fresh: `true`

Fresh Elo matches the cache, and dropping 2015 moves 2016+ Elo, so the committed
cache was built with 2015 in the feature path. Pinning only `closed_seasons()`
would leave that warm-up season unpinned.

`make_features()` keeps `season >= FIRST_SEASON` (2015). `closed_seasons()` starts at
`WARMUP_SEASON` (2016). Feature state is updated after each week, and `new_season`
keeps a share of 2015 evidence. LightGBM `_train_mask` has no warm-up floor, so 2015
played games enter later training folds.

| column | n_diff | n_total | max_abs | worst_game_id |
| --- | --- | --- | --- | --- |
| `elo_diff` | 3033 | 3033 | 199.704487606459 | 2016_02_SF_CAR |
| `elo_prob` | 3033 | 3033 | 0.2538347301279753 | 2016_02_SF_CAR |
| `elo_margin` | 3033 | 3033 | 7.98817950425836 | 2016_02_SF_CAR |
| `h_off_pass` | 3033 | 3033 | 0.12732116324604192 | 2016_01_MIA_SEA |
| `a_off_pass` | 3033 | 3033 | 0.09422486633077867 | 2016_02_SEA_LA |
| `h_def_pass` | 3033 | 3033 | 0.15724918524354836 | 2016_01_OAK_NO |
| `a_def_pass` | 3033 | 3033 | 0.11628025634875455 | 2016_02_SF_CAR |
| `h_off_rush` | 3033 | 3033 | 0.09034545353870849 | 2016_01_GB_JAX |
| `a_off_rush` | 3033 | 3033 | 0.07236574070259016 | 2016_04_KC_PIT |
| `h_qb_rate` | 1247 | 3033 | 0.13680579209472551 | 2016_09_JAX_KC |
| `a_qb_rate` | 1263 | 3033 | 0.14220672367124632 | 2016_01_CIN_NYJ |
| `h_qb_exp` | 1247 | 3033 | 461.36884665371144 | 2016_06_CIN_NE |
| `a_qb_exp` | 1263 | 3033 | 475.63798624093965 | 2016_05_NE_CLE |

## 3. Schedules isolation and code lineage

- schedules file SHA-256: `59f09b86abb40d043a532ae67ed48a7dbbf4164e6a5edab0b7c0240f2bc627b7`
- schedules rows: 3300
- match e2 file hash: `false` (`16b4483493b0060a882ad77e5c4961f4bbe2c46b9b0ad27c529aaae9fdeb7087`)
- match Phase A file hash: `false` (`dc3eb6beb3274b84570300d848f9061b7b44ab83b1ea298ac1f526be170f9d61`)
- consumed-column content hash: `ed0eeb07e61808339bd45fd8d0bc17996fa6aa3dadc4487e7d581d89153089bf`
- hard-parity column content hash: `64f060c6794a6a6d381093911b6599ab2277dcc07daf271b472cdd45ac8f2cb7`
- consumed columns missing from file: []

Consumed schedule columns (clean_schedules, market, features, Kalman):

`game_id`, `season`, `week`, `gameday`, `gametime`, `home_team`, `away_team`, `location`, `result`, `home_score`, `away_score`, `home_moneyline`, `away_moneyline`, `spread_line`, `total_line`, `total`, `div_game`, `home_qb_id`, `away_qb_id`, `home_rest`, `away_rest`, `stadium_id`, `roof`, `temp`, `wind`, `surface`

Hard-parity subset (market / Elo / Kalman inputs):

`game_id`, `season`, `week`, `gameday`, `gametime`, `home_team`, `away_team`, `location`, `result`, `home_score`, `away_score`, `home_moneyline`, `away_moneyline`, `spread_line`

Unconsumed columns present in the downloaded file: 20.

The e2 and Phase A schedule files are not in git, so this run cannot cell-diff those
bytes. File-hash mismatch plus later bit-equal `market`/`elo`/`kf` means the hard-parity
fields of cached games did not move, while other schedule columns or parquet metadata may
still differ.

### Cache lineage

- cache commit: `5c91f79df0e3b2660bb5b00d512f58628bed445f`
- `git log --follow reports/baseline_components.parquet`:
  - `5c91f79df0e3b2660bb5b00d512f58628bed445f 2026-11-18 22:00:52 +0100 feat(baseline): fase 0, auditoría walk-forward 2018-2025, barrera de CI, AGENTS.md y tests`
- `git log reports/baseline_2018_2025.json`:
  - `1f9cf3139eb30db7318c4a461f054c9346129cb7 2026-11-27 00:06:32 +0100 fix(audit): stratified 2-week block bootstrap, generated PR2 report, and validator hardening`
  - `8adb32181c24b26102e20af40c1247822d4df77c 2026-11-26 00:40:49 +0100 PR2: complete source separation and supersede legacy reports`
  - `5c91f79df0e3b2660bb5b00d512f58628bed445f 2026-11-18 22:00:52 +0100 feat(baseline): fase 0, auditoría walk-forward 2018-2025, barrera de CI, AGENTS.md y tests`
- `src/` tree now: `a14a6a0fa873c939caaf892df6ad7ad801dc44ae`
- `src/` tree at cache commit: `7764b96a669f028bb3f700ef8f21df7bc988065b`
- `src/` tree changed: `true`
- `features/build.py` changed: `true`
- `models/gbm.py` changed: `true`
- `pipeline.py` changed: `true`
- `data/load.py` changed: `false`
- `feature_columns()` unchanged since cache commit: `true`
- `uv.lock` existed at cache commit: `false`
- requires-python at cache commit: `requires-python = ">=3.11"`
- requires-python now: `requires-python = ">=3.12"`

Commits touching feature/GBM/pipeline/load/baseline after the cache commit:

- `c777fdc feat(explain): PR 5 separated model explanations, descriptive EPA matchups, and >=10pp signal`
- `1f9cf31 fix(audit): stratified 2-week block bootstrap, generated PR2 report, and validator hardening`
- `2f9eddf PR2: format statistical audit and regression tests`
- `591e281 PR2: fix audit implementation lint blockers`
- `23fd02b PR2: statistical audit, temporal validation and odds governance`

GBM inputs (`feature_columns(False)`) did not change after the cache commit. Rank
columns added later are stored on the feature frame and are not in that list.
`lgbm_margin` moved on cache seasons whose Phase A PBP bytes matched e2, so the
2016-2021 gap versus the unpinned cache is not explained by a 2022-only PBP edit.
The cache vintage itself was never recorded. Code after `5c91f79` changed `src/`,
and the cache commit predates `uv.lock` and the Python 3.12 pin. That is code and
environment drift sitting next to unpinned data, not a 2022-only explanation.

## 4. Full baseline path including real ensemble

- component rows cached / fresh: 2761 / 2761
- duplicate `game_id` cached / fresh: 0 / 0
- merge `one_to_one` rows: 2761
- scored games cached / fresh: 2133 / 2133
- scoring `game_id` sets equal: `true`
- scoring id SHA-256: `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- origin/main scoring id SHA-256: `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- stacking path: `ensemblitz.baseline.walk_forward` then `ensemblitz.baseline.gate_metrics`
- real `Ensemble` called: `true`
- hard parity (`market`/`elo`/`kf`): `true`

A cell counts as a difference when the values are not bit-equal. Paired NaNs count as equal.

| column | n_diff | max_abs | worst_game_id | cached | fresh |
| --- | --- | --- | --- | --- | --- |
| `market_prob` | 0 | 0.0 | None | null | null |
| `market_margin` | 0 | 0.0 | None | null | null |
| `elo_prob` | 0 | 0.0 | None | null | null |
| `elo_margin` | 0 | 0.0 | None | null | null |
| `kf_prob` | 0 | 0.0 | None | null | null |
| `kf_margin` | 0 | 0.0 | None | null | null |
| `lgbm_margin` | 2761 | 5.612767234028303 | 2020_15_CLE_NYG | -10.943548596304902 | -5.330781362276599 |
| `lgbm_prob` | 2761 | 0.15528352165633041 | 2019_07_LAC_TEN | 0.46415961746387635 | 0.6194431391202068 |
| `model_only_prob` | 2141 | 0.056750405946566274 | 2023_03_PHI_TB | 0.3550589653553217 | 0.411809371301888 |
| `model_only_margin` | 2141 | 2.03679062300418 | 2020_15_CLE_NYG | -5.010428382102203 | -2.973637759098023 |
| `ens_prob` | 2141 | 0.03961275126499764 | 2025_16_LA_SEA | 0.5279345069671978 | 0.5675472582321954 |
| `ens_margin` | 800 | 0.27312870977891457 | 2021_10_BAL_MIA | -7.843316920097902 | -8.116445629876816 |

### Gate versus origin/main cached baseline

Delta is fresh minus origin/main. Tolerances are `check_baseline.py` defaults:
log loss 0.0015, Brier 0.0007. The gate fails only when the fresh metric is worse
than origin/main by more than the tolerance.

Cached restack is `gate_metrics` on the committed parquet with current
`baseline.walk_forward`. Origin/main stores the published JSON gate. Those two
cached figures can differ in the last digits; the gate comparison uses origin/main.

| source | metric | origin/main | cached restack | fresh | delta | tol | within |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `model_only` | log_loss | 0.6343967389 | 0.6343967426 | 0.6336686920 | -0.0007280469 | 0.0015 | true |
| `model_only` | brier | 0.2216782466 | 0.2216782478 | 0.2213412176 | -0.0003370290 | 0.0007 | true |
| `ens` | log_loss | 0.6112502607 | 0.6112502591 | 0.6110811041 | -0.0001691566 | 0.0015 | true |
| `ens` | brier | 0.2116532888 | 0.2116532878 | 0.2115640273 | -0.0000892615 | 0.0007 | true |

### `lgbm_margin` by season

- games with `lgbm_margin` not bit-equal: 2761

| season | n_diff | max_abs | worst_game_id |
| --- | --- | --- | --- |
| 2016 | 267 | 3.7882800797480147 | `2016_15_OAK_SD` |
| 2017 | 267 | 2.832655583568913 | `2017_10_HOU_LA` |
| 2018 | 267 | 3.0124280108600665 | `2018_15_HOU_NYJ` |
| 2019 | 267 | 5.3187071117960585 | `2019_07_LAC_TEN` |
| 2020 | 269 | 5.612767234028303 | `2020_15_CLE_NYG` |
| 2021 | 285 | 3.5346991836179895 | `2021_10_BAL_MIA` |
| 2022 | 284 | 4.028637154540673 | `2022_19_LAC_JAX` |
| 2023 | 285 | 4.483992688680021 | `2023_03_PHI_TB` |
| 2024 | 285 | 2.8310949495645636 | `2024_13_LAC_ATL` |
| 2025 | 285 | 3.6651446497185955 | `2025_15_BUF_NE` |

Worst `lgbm_margin` gaps:

| game_id | season | week | cached | fresh | abs |
| --- | --- | --- | --- | --- | --- |
| `2020_15_CLE_NYG` | 2020 | 15 | -10.943548596304902 | -5.330781362276599 | 5.612767234028303 |
| `2019_07_LAC_TEN` | 2019 | 7 | -1.214456030599439 | 4.10425108119662 | 5.3187071117960585 |
| `2023_03_PHI_TB` | 2023 | 3 | -5.925410723495255 | -1.4414180348152341 | 4.483992688680021 |
| `2022_19_LAC_JAX` | 2022 | 19 | 1.2253958343800768 | 5.25403298892075 | 4.028637154540673 |
| `2016_15_OAK_SD` | 2016 | 15 | -4.844331147926472 | -1.0560510681784578 | 3.7882800797480147 |
| `2025_15_BUF_NE` | 2025 | 15 | -3.2418706225989133 | 0.42327402711968204 | 3.6651446497185955 |
| `2020_13_NE_LAC` | 2020 | 13 | 0.6666192716013218 | -2.8790297481023948 | 3.5456490197037165 |
| `2021_10_BAL_MIA` | 2021 | 10 | -2.112676150345195 | -5.6473753339631845 | 3.5346991836179895 |
| `2019_12_OAK_NYJ` | 2019 | 12 | 0.9098582209277462 | 4.224851158253848 | 3.3149929373261022 |
| `2016_07_NO_KC` | 2016 | 7 | 5.851561019034901 | 9.045326913435035 | 3.1937658944001344 |
| `2018_15_HOU_NYJ` | 2018 | 15 | -4.12269273792298 | -7.135120748783047 | 3.0124280108600665 |
| `2022_05_DAL_LA` | 2022 | 5 | 1.195390117782353 | -1.7880357734062802 | 2.983425891188633 |
| `2016_16_DEN_KC` | 2016 | 16 | 8.043005866830379 | 5.074831472914298 | 2.9681743939160814 |
| `2025_16_LA_SEA` | 2025 | 16 | 2.934082852284143 | 5.87772784236485 | 2.943644990080707 |
| `2020_11_GB_IND` | 2020 | 11 | 0.4152469297933866 | -2.4983652085319643 | 2.913612138325351 |

## 5. Manifest write-order pitfall

- `write_pbp_manifest` call line: 309
- `full_diagnostics` call line: 321
- `gate_metrics` call line: 324
- writes manifest before diagnostics: `true`
- writes manifest before gate: `true`
- `closed_seasons()` omits 2015: `true`
- `--full` hashes the current cache parquet, not a rewritten cache: `true`
- `--full` does not rewrite `reports/baseline_components.parquet`: `true`

Exact defect: `scripts/check_baseline.py` `main()` with `--full --write-pbp-manifest`
calls `write_pbp_manifest` and prints `manifest written` before `full_diagnostics`
and before `gate_metrics`. A failed diagnostic still leaves the new pin on disk.
The hash stored as `baseline_components_sha256` is the parquet already on disk,
which `--full` does not replace. `closed_seasons()` starts at 2016.

Source order:

```
303:         mp = ROOT / MANIFEST_REL
304:         manifest = json.loads(mp.read_text()) if mp.is_file() else None
305:         hashes = compute_closed_hashes(C.RAW_DIR, closed_seasons())
306:         if a.write_pbp_manifest:
307:             note = "pinned from the local data/raw cache; verify it matches the cache vintage"
308:             try:
309:                 manifest = write_pbp_manifest(
310:                     mp,
311:                     hashes,
312:                     file_sha256(ROOT / "reports/baseline_components.parquet"),
313:                     file_sha256(ROOT / "uv.lock"),
314:                     note,
315:                     closed_seasons(),
316:                 )
317:             except IncompleteClosedSeasonsError as e:
318:                 print(str(e), file=sys.stderr)
319:                 return 1
320:             print(f"manifest written: {MANIFEST_REL} ({len(hashes)} seasons)")
321:         lines, full_errors = full_diagnostics(cache, fresh, manifest, hashes)
322:         errors.extend(full_errors)
323:         print("\n".join(lines))
324:         new = B.gate_metrics(fresh)
325:     else:
```

Remediation checklist for the Phase B execution PR:

1. Regenerate reports/baseline_components.parquet from the adopted vintage before any pin.
2. Re-run full_diagnostics on the NEW cache versus a fresh recompute; require zero unexplained component drift.
3. Run gate_metrics on the NEW cache; require model_only and ens log loss and Brier within 0.0015 and 0.0007 of origin/main.
4. Only after those checks pass, write reports/pbp_closed_hashes.json.
5. Pin every season whose PBP or games feed 2016+ features. This prep run records whether 2015 must be included.
6. Hash the NEW baseline_components.parquet in the manifest, not the pre-adoption cache.
7. If diagnostics or the gate fail, leave the previous manifest bytes unchanged.
8. Do not call --write-pbp-manifest on the current check_baseline.py main() order: it writes the manifest before full_diagnostics and before gate_metrics.

## Assumptions

- nflverse files are slimmed with `download.PBP_COLS` and the injury column list used
  by `update_injuries`, then stored under `/tmp/nflverse`. Nothing is written under `data/`.
- Fresh components come from `baseline.components_from_pipeline` after redirecting
  `RAW_DIR` and `PROC_DIR` to `/tmp/nflverse`.
- Ensemble metrics come from `baseline.walk_forward` / `baseline.gate_metrics`.
  Ensemble formulas are not reimplemented.
- Kalman hyperparameters stay the committed `models/kf_params.json`.

## Proven vs guessed

Proven by this run: input hashes, schemas, row counts, library versions, git commit,
the 2015 drop comparison, schedules column inventory, cache git lineage, bit diffs,
scored-id SHA-256, `model_only` and `ens` gate metrics, and the write-order line numbers.

Guessed, not proven: which schedule cells differ from the e2 or Phase A files, because those parquet bytes are not in the repository. Guessed, not proven: the exact PBP bytes that built the November 2025 cache, because that vintage was never pinned.
