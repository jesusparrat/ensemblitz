# PBP vintage Phase A diagnostic

Read-only comparison of committed `reports/baseline_components.parquet` against one
in-memory walk-forward recomputation on a single nflverse download in `/tmp/nflverse`.
This file is the only repo output. Phase B is not executed.

## Verdict

**GO (permission to propose Phase B only)**

Limited GO. Observed byte vintage `nflverse-pbp-2015-2025-2ba7582de4753104` does not match reference `af7d6ab19259fb2a`. This download is not that reference. Seasons whose slim-file SHA-256 differs from the e2 manifest: [2022]. Population checks passed, `market`/`elo`/`kf` are bit-equal (`n_diff == 0`, `max_abs == 0.0`), and `ensemble` is `unavailable`. Fresh `model_only` log loss is 0.633668692041; the e2 record of the reference vintage's fresh log loss is 0.633668692041 (absolute gap 0.000e+00). The proposal this GO allows must name the observed id and the mismatched seasons. It must not claim the bytes are the reference vintage. It does not authorize executing Phase B.

A GO line on this page is permission to propose Phase B. It is not permission to
regenerate `reports/`, pin hashes, or edit `src/`.

## Provenance

- `repository_commit_sha`: `4c37c2986bf70424334815ecf5abf94d5feb963d`
- `origin_main_sha`: `56ad744fee30ab29e3740457c8271b95049e74e0`
- `inputs_clean_at_run`: `true`
- download started UTC: `2026-12-17T17:50:50Z`
- download finished UTC: `2026-12-17T17:50:56Z`
- report generated UTC: `2026-12-17T17:57:13Z`
- byte `vintage_id`: `nflverse-pbp-2015-2025-2ba7582de4753104`
- reference byte vintage suffix: `af7d6ab19259fb2a`
- byte vintage matches reference: `false`
- `reports/baseline_components.parquet` SHA-256: `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6`
- cache untouched during the run: `true`
- schedules file SHA-256: `dc3eb6beb3274b84570300d848f9061b7b44ab83b1ea298ac1f526be170f9d61`
- injuries file SHA-256: `560379465fb710a97c5fa937da27d2de991eac68b4cdf503f3d225596186af4c`
- schedules match e2 file hash: `false`
- injuries match e2 file hash: `true`
- odds API calls: 0
- fresh components parquet SHA-256 (`/tmp/nflverse/fresh_components.parquet`): `39049be01ab072ce9912e28dd3dc79fc4c9d20e9bfdec4cf8eb4961156f2e3d7`

Byte vintage id is `nflverse-pbp-2015-2025-` plus the first 16 hex chars of the SHA-256
of `season:file_sha256` lines for the slim `PBP_COLS` parquets (same recipe as
`scripts/audit_e2_margin_model.py` `vintage_id`). Canonical columns are
`scripts/check_baseline.py` `schema_hash` (16 hex chars of sorted name and dtype)
and `season_pbp_hash` (order-independent content hash). The e2 Arrow `schema_hash`
is a third recipe and is shown only as `e2_arrow_schema_hash`.

### Per-season hashes

| season | file SHA-256 | e2 file SHA-256 | bytes match e2 | canonical schema_hash | canonical season_pbp_hash | rows | bytes |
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

## Ensemble provenance

ensemble comparison: unavailable. Cached and fresh ensemble values are not stored as read-only outputs that this script can hash without instantiating or reimplementing Ensemble.

- Cached ensemble status: `unavailable`
- Fresh ensemble status: `unavailable`
- `model_only` is not used as a substitute for `ensemble`.

Cached `ensemble` is produced only inside `src/ensemblitz/baseline.py` `walk_forward`
at the `Ensemble(pool)` call (the published `ens_prob` / `ens_margin` assignment).
Those columns are not stored in `reports/baseline_components.parquet`. Fresh `ensemble`
is produced only by `src/ensemblitz/pipeline.py` `add_ensemble_walk_forward` via
`Ensemble(pool)`. This script does not call either function and does not reconstruct
`Ensemble.predict` (market component weights, margin blend, or total blend).

`model_only` uses `fit_stack(pool, MODEL_COMPONENTS)` from `src/ensemblitz/models/ensemble.py`
(`fit_stack`, the function `Ensemble.no_market` calls). Market columns are dropped
before that call. The production `baseline.walk_forward` pool also drops rows that are
missing market component probabilities before it fits `no_market`. This diagnostic does
not apply that market-side row filter.

## Population

- `n_cached`: 2761
- `n_fresh`: 2761
- `dup_cached`: 0
- `dup_fresh`: 0
- `only_in_cached`: []
- `only_in_fresh`: []
- merge `validate`: `one_to_one` on `game_id` (`n_merged` 2761)
- model_only scoring games, cached: 2133
- model_only scoring games, fresh: 2133
- scoring `game_id` set equal: `true`
- scoring id SHA-256: `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- baseline JSON `population.scored_game_ids_sha256`: `6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- scoring id SHA matches baseline JSON: `true`

The baseline JSON hash is of the published scoring ids (ties out, 2,133 games). It is a
read-only check. This script does not recompute that hash by calling `walk_forward`.

## Per-column diff

A cell counts as a difference when the values are not bit-equal. Paired NaNs count as
equal. `max_abs` is 0.0 when `n_diff` is 0.

| column | n_diff | max_abs | worst_game_id | cached | fresh |
| --- | --- | --- | --- | --- | --- |
| `market_prob` | 0 | 0.0 | None | null | null |
| `market_margin` | 0 | 0.0 | None | null | null |
| `elo_prob` | 0 | 0.0 | None | null | null |
| `elo_margin` | 0 | 0.0 | None | null | null |
| `kf_prob` | 0 | 0.0 | None | null | null |
| `kf_margin` | 0 | 0.0 | None | null | null |
| `model_only_prob` | 2141 | 0.056750405946566274 | 2023_03_PHI_TB | 0.3550589653553217 | 0.411809371301888 |
| `model_only_margin` | 2141 | 2.03679062300418 | 2020_15_CLE_NYG | -5.010428382102203 | -2.973637759098023 |
| `lgbm_margin` | 2761 | 5.612767234028303 | 2020_15_CLE_NYG | -10.943548596304902 | -5.330781362276599 |
| `lgbm_prob` | 2761 | 0.15528352165633041 | 2019_07_LAC_TEN | 0.46415961746387635 | 0.6194431391202068 |

Hard parity (`market` / `elo` / `kf` prob and margin, `n_diff == 0` and `max_abs == 0.0`): `true`.

## Metric deltas on the shared scoring games

Delta is fresh minus cached. Paired 2-week block bootstrap, 10,000 reps, seed 20260,
via `baseline._stratified_block_bootstrap_plan` (blocks stay inside a season).
`ensemble` is `unavailable` and has no row here.

Shared scoring `n`: 2133.

### `model_only_prob`

| metric | cached | fresh | delta | 95% CI |
| --- | --- | --- | --- | --- |
| log_loss | 0.6343967426 | 0.6336686920 | -0.0007280506 | [-0.0014428327, +0.0000015298] |
| brier | 0.2216782478 | 0.2213412176 | -0.0003370301 | [-0.0006461787, -0.0000275967] |
| accuracy | 0.6479137365 | 0.6465072668 | -0.0014064698 | [-0.0056259450, +0.0028129395] |

| season | n | log loss cached | log loss fresh | log loss delta | brier delta | acc cached | acc fresh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2018 | 258 | 0.631781 | 0.632737 | +0.000955 | +0.000447 | 0.6357 | 0.6318 |
| 2019 | 259 | 0.643274 | 0.642378 | -0.000895 | -0.000456 | 0.6486 | 0.6371 |
| 2020 | 261 | 0.617444 | 0.616599 | -0.000845 | -0.000281 | 0.6667 | 0.6667 |
| 2021 | 271 | 0.645921 | 0.643586 | -0.002335 | -0.001058 | 0.6310 | 0.6347 |
| 2022 | 269 | 0.637932 | 0.637590 | -0.000342 | -0.000109 | 0.6283 | 0.6320 |
| 2023 | 272 | 0.653849 | 0.653999 | +0.000150 | -0.000029 | 0.6507 | 0.6434 |
| 2024 | 272 | 0.606205 | 0.605521 | -0.000685 | -0.000320 | 0.6765 | 0.6728 |
| 2025 | 271 | 0.638468 | 0.636709 | -0.001759 | -0.000856 | 0.6458 | 0.6531 |

### `lgbm_prob`

| metric | cached | fresh | delta | 95% CI |
| --- | --- | --- | --- | --- |
| log_loss | 0.6340434348 | 0.6323966758 | -0.0016467590 | [-0.0035914761, +0.0002599619] |
| brier | 0.2217020276 | 0.2209510153 | -0.0007510123 | [-0.0015962742, +0.0000797125] |
| accuracy | 0.6502578528 | 0.6582278481 | +0.0079699953 | [+0.0018779343, +0.0140646976] |

| season | n | log loss cached | log loss fresh | log loss delta | brier delta | acc cached | acc fresh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2018 | 258 | 0.635349 | 0.640494 | +0.005145 | +0.002348 | 0.6628 | 0.6589 |
| 2019 | 259 | 0.644331 | 0.639115 | -0.005216 | -0.002329 | 0.6255 | 0.6448 |
| 2020 | 261 | 0.615174 | 0.612640 | -0.002534 | -0.001114 | 0.6667 | 0.6667 |
| 2021 | 271 | 0.636826 | 0.632078 | -0.004748 | -0.002033 | 0.6384 | 0.6494 |
| 2022 | 269 | 0.638361 | 0.637491 | -0.000870 | -0.000296 | 0.6506 | 0.6617 |
| 2023 | 272 | 0.650464 | 0.650908 | +0.000444 | +0.000101 | 0.6507 | 0.6507 |
| 2024 | 272 | 0.607146 | 0.606315 | -0.000831 | -0.000426 | 0.6875 | 0.6949 |
| 2025 | 271 | 0.644590 | 0.640155 | -0.004434 | -0.002195 | 0.6199 | 0.6384 |

## Where `lgbm_margin` moved

- games with `lgbm_margin` not bit-equal: 2761
- seasons touched: [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]
- SHA-256 of sorted changed `game_id`s: `71bb978ee7c63c354a5ee03a3bc8cbe473df27e0bc59e8251d53802e3031cff9`

Per season:

| season | n_diff |
| --- | --- |
| 2016 | 267 |
| 2017 | 267 |
| 2018 | 267 |
| 2019 | 267 |
| 2020 | 269 |
| 2021 | 285 |
| 2022 | 284 |
| 2023 | 285 |
| 2024 | 285 |
| 2025 | 285 |

Largest absolute `lgbm_margin` gaps (cached vs fresh):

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
| `2016_13_IND_NYJ` | 2016 | 13 | 0.8738461136158082 | 3.775664080794051 | 2.9018179671782427 |
| `2017_10_HOU_LA` | 2017 | 10 | 8.462785144849718 | 5.630129561280805 | 2.832655583568913 |
| `2024_13_LAC_ATL` | 2024 | 13 | -0.07153492309345398 | -2.9026298726580175 | 2.8310949495645636 |
| `2021_17_LA_BAL` | 2021 | 17 | -5.618322399300534 | -8.430427136170184 | 2.8121047368696503 |
| `2021_02_LA_IND` | 2021 | 2 | -0.2898530097596934 | -3.0949346890280167 | 2.8050816792683233 |
| `2021_01_JAX_HOU` | 2021 | 1 | 0.2048985096459638 | 2.913870671748025 | 2.7089721621020613 |
| `2022_18_LAC_DEN` | 2022 | 18 | -5.834065279189589 | -8.511482731308803 | 2.6774174521192142 |
| `2016_01_BUF_BAL` | 2016 | 1 | -1.7293511459146649 | -4.391982242299357 | 2.6626310963846924 |
| `2020_11_PIT_JAX` | 2020 | 11 | -11.702507299265127 | -9.078933381020358 | 2.6235739182447695 |
| `2019_07_HOU_IND` | 2019 | 7 | 0.8556196692156444 | 3.4761458266978034 | 2.620526157482159 |

### Attribution

`market`, `elo`, and `kf` are bit-equal to the cache, so the schedule fields those columns read did not move. Injury file bytes match the e2 record. PBP seasons whose file SHA-256 differs from that record: [2022]. Every other 2015-2025 slim PBP file matches the e2 bytes. `lgbm_margin` differs on every cached game, including seasons whose PBP bytes match the e2 files, so the gap versus the unpinned cache is not the 2022 file alone. The fresh `model_only` log loss is compared with the e2 fresh figure in the verdict. Schedules file bytes differ from the e2 record; that file is not identified as the cause of the `market`/`elo`/`kf` columns, which did not move.

## Phase B dry-run manifest preview

Not written to `reports/pbp_closed_hashes.json`. Canonical hashes of the slim files in
`/tmp/nflverse/raw` for 2015-2025. `check_baseline.closed_seasons()` is warmup 2016
through 2025; 2015 is included because the vintage id covers it.

| season | canonical schema_hash | canonical season_pbp_hash |
| --- | --- | --- |
| 2015 | `82accb216a792c15` | `cc425bb801a576a0adee6cd5a9c0d919cc8c7343e3ead31e7437f3ccf3b871bc` |
| 2016 | `82accb216a792c15` | `b432286790327a7e90d547ba2ebc3df9f274ba24bbddb3b06773c92fe0e9d3a5` |
| 2017 | `82accb216a792c15` | `963634488b683124a4763f3c5fc6102c5210721774b52778c647de9bc0436deb` |
| 2018 | `82accb216a792c15` | `5d33e1162a436e7d44517706bce30c37347717ed9759d3be2e7091146ef196e6` |
| 2019 | `82accb216a792c15` | `e39aa5b0d07704e269cce11356c2ba260e7d76e299fc661d10cb9d5308b03513` |
| 2020 | `82accb216a792c15` | `9d4a2f85fffadfe4e51385b27794772ab040d18f40c7728a1b52487cdfb34854` |
| 2021 | `82accb216a792c15` | `23991f84dbd4729c74868e1ad5686b1f3ede1b244cefc25a73cb4cbfcd7a7306` |
| 2022 | `82accb216a792c15` | `072f1e596f95cbf415b7d9d03fb9d37d4dee514d5246d10030c254338f67c88e` |
| 2023 | `82accb216a792c15` | `004f2e37929db32b6ee58d547677c5801d7a8e6b283eb10445100dc8921a4199` |
| 2024 | `82accb216a792c15` | `b497a94234088a57528b1ddc5b50e1acc532d31005372fd9d32d0dd4bb34fe5b` |
| 2025 | `82accb216a792c15` | `308b376ba9aca897cbf31b84c222a974e3418d94e382778480a272935a3978fa` |

## Assumptions

- The one authorized download is slimmed with `download.PBP_COLS` before it is hashed,
  matching `update_pbp`. Schedules are 2015-2026 and injuries are 2015-2025, same column
  list as `update_injuries`. Nothing is written under `data/` or `reports/`.
- `components_from_pipeline` is the fresh component path (`make_features`, stored Kalman
  parameters, `add_components_static`, `add_gbm_components`). `RAW_DIR` and `PROC_DIR`
  are redirected to `/tmp/nflverse` for that call.
- `lgbm_mkt_*` is fit inside `add_gbm_components` and then dropped before `model_only`.
- Kalman hyperparameters stay the committed `models/kf_params.json` (read-only).

## Proven vs guessed

Proven by this run: file hashes, canonical hashes, population counts, the diff table,
scoring-id SHA-256, and the bootstrap deltas on the shared ids.

Guessed, not proven: which play-level EPA cells nflverse edited. This run sees season file hashes and component outputs, not a cell-level diff against the parquet that built the committed cache. The cache vintage was never pinned (`reports/pbp_closed_hashes.json` has an empty season list; that file was not modified).
