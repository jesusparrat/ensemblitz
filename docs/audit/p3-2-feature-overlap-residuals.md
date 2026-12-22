# P3.2 Entry Gate 2: LightGBM unit-feature overlap and residual audit

Offline, read-only audit. No `src/` change, no Odds API call, no model fit, no new prediction.
It records which team-unit EPA and success-rate features LightGBM already consumes, then
measures remaining `MODEL_ONLY` versus market excess log loss on the adopted `main` cache
(`n = 2,133`, 2018 to 2025, vintage `nflverse-pbp-2015-2025-2ba7582de4753104`). Every number
below comes from `scripts/diag_p3_2_feature_overlap.py` and equals
`reports/p3_2_feature_overlap_residuals.json`.

Sign convention: `delta LL = mean(ll_model_only - ll_market)`. Positive means `MODEL_ONLY` loses.
Bootstrap: paired per-game differences, stratified within season, contiguous 2-week blocks,
10,000 reps, seed 20260. QB labels reuse `scripts/audit_model_only_errors.py::pregame_labels`
from GitHub **#40** (realized starter versus previous starter, or prior-season primary starter).

## 1. Verdict

**NO-GO for a P3.2 experiment that adds more of the current pass, rush, or success-rate unit family.**

On this cache, `MODEL_ONLY` still loses `+0.0240` log loss to the market
(`[+0.0166, +0.0316]`). Realized QB-change games (`n = 467`) carry `43.5%` of that excess
(`+0.0477`). The remaining stable-QB slice (`n = 1,666`) still loses `+0.0174`
(`[+0.0100, +0.0247]`) and carries `56.5%` of the excess. That leftover loss is real.

It is not organized by the unit mismatches LightGBM already sees. Inside the stable-QB slice,
high-mismatch games lose less than balanced games, and Spearman correlations of excess log loss
with `|net_pass|`, `|net_rush|`, `|net_sr|`, pass-rush gap, and offense-defense rank divergence
all sit between `-0.032` and `+0.009`. Adding another copy of the same opponent-adjusted
`DecayedMean` pass, rush, or success matchups is redundant. Raw offense and defense ratings are
computed and then dropped from `feature_columns`; they are algebraically unavailable to
LightGBM, but Elo and Kalman already carry team strength, and the residual slices do not show
unused unit-mismatch signal.

This gate does not authorize a model fit. A later P3.2 arm would still need a closed
pre-registration and the **#43** rule: 95% CI upper bound strictly below `0.0000` and Holm
`p < 0.05` on `n = 2,133`.

## 2. What LightGBM already consumes

Market-free LightGBM columns are `feature_columns(include_market=False)` in
`src/ensemblitz/features/build.py`. Unit inputs are three matchup columns per unit:

| unit | LightGBM columns | construction |
|---|---|---|
| pass EPA | `h_vs_a_pass`, `a_vs_h_pass`, `net_pass` | opponent-adjusted `DecayedMean` |
| rush EPA | `h_vs_a_rush`, `a_vs_h_rush`, `net_rush` | same |
| success rate | `h_vs_a_sr`, `a_vs_h_sr`, `net_sr` | same, success centred by subtracting `0.45` |

Lookback and decay, from `FeatureParams`:

| parameter | value |
|---|---|
| per-game decay | `0.92` |
| season keep | `0.55` |
| pass prior | `150` pseudo plays |
| rush prior | `100` pseudo plays |
| success prior | `150` pseudo plays |
| horizons | one decayed state per team and unit |
| home/away split | none |

`h_vs_a_u = h_off_u - a_def_u`, `a_vs_h_u = a_off_u - h_def_u`, and
`net_u = h_vs_a_u - a_vs_h_u`. `net_u` is a linear function of the two matchup diffs.
Offense updates subtract the opponent defense rating from before the game; defense updates
subtract the opponent offense rating. State is read before each `(season, week)` batch.

The rest of the market-free matrix is QB (`h_qb_rate`, `a_qb_rate`, `qb_diff`, `h_qb_exp`,
`a_qb_exp`, `h_qb_change`, `a_qb_change`), Elo (`elo_diff`, `elo_prob`), Kalman
(`kf_margin`, `kf_total`), rest and travel, weather, lagged Out/Doubtful counts, and `week`.

Computed by `build_features` and not passed to LightGBM:

- raw ratings `h_off_*`, `a_off_*`, `h_def_*`, `a_def_*` for pass, rush, and success
- league ranks of those ratings
- `elo_h`, `elo_a`, `elo_margin`, `h_short`, `a_short`, `h_tz_shift`

`aggregate_pbp` also stores `drives`, `td_drives`, and `fg_drives`. `build_features` does not
read them. Downloaded PBP columns `sack`, `play_type`, and `qb_dropback` are unused by the
unit ratings.

Not represented at all: special-teams EPA, explosive plays, pressure, third down, red zone,
pace, pass rate, sack rate as a rating, a second lookback, and home/away unit splits.

## 3. Overall excess and the #40 QB split on the adopted cache

`MODEL_ONLY` is restacked from `reports/baseline_components.parquet`
(SHA-256 `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`) with market
columns dropped before the stack. Restacked `MODEL_ONLY` log loss is `0.633668692040869`,
matching `reports/BASELINE.md` on this vintage. Market log loss is `0.609681478773615`.
Total excess sums to `51.1647`.

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | share of excess | share of games |
|---|---:|---:|---:|---:|---|---:|---:|
| `all_2018_2025` | 2133 | 0.6337 | 0.6097 | +0.0240 | [+0.0166, +0.0316] | 100.0% | 100.0% |
| `qb_starter_change_either_team` | 467 | 0.6435 | 0.5958 | +0.0477 | [+0.0216, +0.0745] | 43.5% | 21.9% |
| `stable_qb_matchup` | 1666 | 0.6309 | 0.6136 | +0.0174 | [+0.0100, +0.0247] | 56.5% | 78.1% |

The **#40** sample sizes reproduce exactly (`467` and `1,666`). Point estimates moved with the
adopted vintage: **#40** reported overall `+0.0247`, QB-change `+0.0483` and `42.8%` of excess,
stable-QB `+0.0181`. The ranking is unchanged. GitHub **#43** already closed QB valuation as
NO-GO, so this leftover QB-change excess is not a new P3.2 target.

QB starter-change labels remain realized-starter / retrospective slices, as in **#40**. They
diagnose where the closing market beats `MODEL_ONLY`. They are not a claim that every starter
identity was known on Tuesday.

## 4. Residual patterns inside the stable-QB slice

Median splits use the stable-QB feature distribution only. High means value `>=` median.

| slice | n | delta LL | 95% CI | share of total excess |
|---|---:|---:|---|---:|
| `stable_weeks_1_4` | 376 | +0.0243 | [+0.0173, +0.0321] | 17.9% |
| `stable_weeks_5_12` | 752 | +0.0160 | [+0.0059, +0.0259] | 23.5% |
| `stable_weeks_13_18` | 538 | +0.0144 | [+0.0014, +0.0265] | 15.1% |
| `mismatch_l1_high` | 833 | +0.0162 | [+0.0064, +0.0261] | 26.3% |
| `mismatch_l1_low` | 833 | +0.0185 | [+0.0078, +0.0296] | 30.2% |
| `pass_rush_gap_high` | 833 | +0.0140 | [+0.0038, +0.0240] | 22.7% |
| `pass_rush_gap_low` | 833 | +0.0208 | [+0.0102, +0.0315] | 33.8% |
| `off_def_rank_div_high` | 850 | +0.0147 | [+0.0049, +0.0241] | 24.5% |
| `off_def_rank_div_low` | 816 | +0.0201 | [+0.0095, +0.0310] | 32.0% |

Thresholds: `mismatch_l1` median `0.1735` (`|net_pass| + |net_rush| + |net_sr|`),
`pass_rush_gap` median `0.0780` (`|net_pass - net_rush|`), offense-defense pass-rank
divergence median `9.5`.

Balanced games lose more than high-mismatch games on all three unit splits. Early-season
stable-QB games lose more than late-season stable-QB games. That is the opposite of a missing
unit-strength leak: if LightGBM were blind to pass versus rush or to offense versus defense,
the high-mismatch slices would carry the extra loss.

Spearman correlation of per-game excess log loss with unit metrics on the `1,666` stable-QB
games:

| metric | Spearman vs excess LL |
|---|---:|
| `pass_rush_gap` | -0.0259 |
| `mismatch_l1` | -0.0242 |
| `off_def_rank_div` | -0.0324 |
| `|net_pass|` | -0.0283 |
| `|net_rush|` | +0.0088 |
| `|net_sr|` | -0.0299 |
| `net_pass` | -0.0124 |
| `net_rush` | -0.0179 |
| `net_sr` | -0.0125 |

## 5. Redundant versus non-redundant families

| family | status versus current LightGBM | residual support on this audit |
|---|---|---|
| pass EPA matchups | already consumed | saturated: leftover loss is not larger in high `|net_pass|` games |
| rush EPA matchups | already consumed | saturated: Spearman `+0.0088` |
| success-rate matchups | already consumed as `sr` | saturated |
| raw `off_*` / `def_*` ratings and ranks | computed, not consumed; not recoverable from the two matchup diffs | no residual concentration that would justify opening P3.2 on this family alone |
| special teams, explosives, pressure, third down, red zone, pace, pass rate, sack rate, drive rates | not represented | not measured here; would need a separate overlap audit and a data-source check |
| second lookback or home/away unit split | not represented | not measured here |

A pre-registered P3.2 experiment on the current EPA and success-rate unit family is not
justified. The remaining stable-QB excess is real, and it sits in balanced and early-season
games rather than in unit mismatches the model already prices.

## 6. Provenance and checks

| item | value |
|---|---|
| repository commit at run | `d2a3da4c5c8e4fb09af3b257fca50ee8f4592317` (`origin/main`) |
| generated_at_utc | `2026-12-22T18:17:38Z` |
| baseline_components.parquet SHA-256 | `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a` |
| PBP vintage | `nflverse-pbp-2015-2025-2ba7582de4753104` |
| PBP file hashes | match `reports/pbp_closed_hashes.json` for 2015 to 2025 |
| schedules SHA-256 | `4064e83c007a32cb0153ad003c81b76aadddf7a528902927b82f0af73f578755` (`3,028` rows, 2015 to 2025) |
| team_games SHA-256 | `49a45569b50496e7b3c7fce3583eeb2f112d069af1215d186e0376c0c4eb38f8` |
| qb_games SHA-256 | `bcc35eb5c9bf95f7f00ca1f47c7ec9ea3baaac9cd5ca6949bf2e86fd8986e161` |
| Odds API calls | `0` |
| QB label self-check | passed, `5,044` rows, cuts 2019 W5, 2021 W1, 2023 W10 |
| unit-feature self-check | passed, `5,044` rows, same cuts |

The Phase B adoption note recorded schedules SHA-256
`8e1e8f0c92348bd0168cd484343c29f883e557aa1a9c4780c98d4e7d76fdf815` on `3,300` rows that
included 2026. This audit downloaded 2015 to 2025 only, which is the window the scoring frame
needs. PBP bytes match the adopted vintage.

Reproduce:

```bash
make install
uv run --frozen ensemblitz update --last 2025
uv run --frozen python scripts/diag_p3_2_feature_overlap.py
```

The script refuses a cache or PBP vintage that does not match the adopted hashes, restacks
`MODEL_ONLY` without market columns, and writes only
`reports/p3_2_feature_overlap_residuals.json`.
