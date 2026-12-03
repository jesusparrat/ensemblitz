# MODEL_ONLY error decomposition versus the closing market (2018 to 2025)

Offline, read-only audit. No `src/` change, no Odds API call, no new prediction. It locates where
`MODEL_ONLY` loses log loss to the closing market over the 2,133-game baseline frame, with a
deep dive on P3.1 (QB valuation and starter continuity). Every number below comes from
`scripts/audit_model_only_errors.py` and equals `reports/model_only_error_decomposition.json`
(tables are rendered from that JSON at 4 decimals).

Sign convention: `delta LL = mean(ll_model_only - ll_market)`. Positive means `MODEL_ONLY` loses.
Overall it loses by +0.0247 (95% CI [+0.0173, +0.0324], 2-week block bootstrap, 10,000 reps, seed
20260). Summed over the frame that is 52.7177 excess log-loss units, the denominator of every
"share of excess".

## 1. Executive summary and ranked error leaks

`MODEL_ONLY` is worse than the market in every season, every timing bucket and every probability
bucket. The loss is not uniform. It concentrates where the market knows something the model does
not, and the clearest such regime is a quarterback change.

Ranked regimes (share of total excess log loss; regimes overlap, so shares do not add up):

1. **Large model-market disagreement (gap >= 10 pp, 506 games, 23.7% of games): 63.6% of the
   excess**, delta +0.0663 [+0.0382, +0.0949]. This reproduces `DISCREPANCY_10PP_HISTORY` exactly
   (n 506, accuracy 59.9% vs 66.0%, log loss 0.6732 vs 0.6069, same CI). It is a symptom, not a
   cause: the market is right more often when the two disagree. 36.2% of these games (183) are QB
   changes.
2. **QB starter change, either team (467 games, 21.9%): 42.8% of the excess**, delta +0.0483
   [+0.0219, +0.0755]. Inside the 183 games that are both a QB change and a >= 10 pp gap
   (8.6% of games) the delta is +0.1062 [+0.0449, +0.1658] and they carry 36.9% of all excess.
3. **Weeks 13 to 18 (714 games, 33.5%): 51.9% of the excess**, delta +0.0383 [+0.0246, +0.0518].
   This is mostly the QB leak in a late-season wrapper: QB-change games in weeks 13 to 18 (8.3% of
   games) carry 35.4% of the total excess (delta +0.1060 [+0.0638, +0.1457]), while stable-QB games
   in the same weeks lose only +0.0162, the same as weeks 5 to 12.
4. **Road favorites by `MODEL_ONLY` (803 games, 37.6%): 59.6% of the excess**, delta +0.0392
   [+0.0279, +0.0508] (home favorites +0.0160). A QB change doubles the road-favorite loss
   (+0.0619 vs +0.0327 with a stable QB). Divisional games (+0.0367, 53.4% of the excess on 36.0% of
   games) are the next broad regime; their overlap with QB changes was not decomposed here.
5. **Low-sample QBs (< 100 prior dropbacks, 265 games, 12.4%): 23.2% of the excess**, delta +0.0462
   [+0.0184, +0.0747]. Combined with a QB change: 141 games, delta +0.0837 [+0.0369, +0.1296].

QB starter-change and low-sample-QB slices in this audit are **realized-starter /
retrospective slices** (definitions in section 3). They diagnose where the closing market
beats `MODEL_ONLY`; they are not a claim that every input to those labels was available at a
Tuesday or Friday publication.

What is not a leak:

- **Weeks 1 to 4** carry 19.1% of the excess on 23.6% of games (concentration 0.81). Early-season
  priors and shrinkage are not where `MODEL_ONLY` bleeds. QB changes in weeks 1 to 4 are
  nearly neutral (delta +0.0056, CI spans zero), and Week 1 new starters versus the prior-season
  primary starter favor the model (delta -0.0228 on 77 games; the block bootstrap has one block per
  season there, so no CI is defined).
- **Uniform miscalibration.** The 60 to 75% bucket by model probability is calibrated
  (-0.5 pp [-3.3, +2.3]); the 50 to 60% bucket too (-0.6 pp). The 75%+ bucket by `MODEL_ONLY` is
  overconfident (+4.3 pp [+0.6, +8.1], n 396) but the same bucket by market probability is not
  (-1.4 pp [-5.2, +2.3], n 470), so the overconfidence comes from games where the model is more
  extreme than the market, not from a uniform scale error. Recalibration (E3) is already dropped.
- **Rest.** Short-week games (138) lose +0.0342 but carry only 9.0% of the excess; rest advantage
  groups are not distinguishable from the overall loss.

Direct evidence of the mechanism: when exactly one team starts a QB with fewer prior dropbacks than
the starter it replaces (279 games), `MODEL_ONLY` gives that team a mean win probability of 43.3%,
the market 35.9%, and it won 35.1% of the time. The market is within +0.75 pp of the outcome;
`MODEL_ONLY` is +8.20 pp too high.

## 2. P3.1 go / defer recommendation

**GO to prioritize opening a pre-registered P3.1 experiment.** This GO is a prioritization,
not authorization to implement or deploy a model change. P3.1 (QB valuation and starter
continuity) should be the first pre-registered `src/` experiment. Formal pre-registration, an
anti-leakage starter-identity guard, and the global n = 2,133 gate (95% CI upper bound
strictly < 0.0000) must be closed before any `src/` change. No other regime is both large and
attributable to a missing input: Weeks 1 to 4 are under-represented in the loss, calibration is
not uniformly off, and the late-season and discrepancy leaks overlap QB changes heavily.

Why this is the right target:

- QB-change games lose 0.0483 per game against 0.0181 for stable-QB games, and the affected team
  is overrated by 7.5 pp relative to the market.
- Removing the whole QB-change excess would take the frame delta from +0.0247 to +0.0141.
  That is the ceiling, not a forecast.

What to pre-register (design constraints, not code):

1. The mechanism is replacement-level handling of a new or backup QB, not a flat penalty for a
   change flag. Incoming QBs with less experience than the QB they replace explain 38.4% of the
   excess (delta +0.0682 [+0.0312, +0.1068]); incoming QBs who are not less experienced show no
   significant loss (+0.0135 [-0.0176, +0.0454]).
2. Fit any experience-tier prior only on seasons before the evaluated one (walk-forward), per
   `AGENTS.md`, with a test that changes results and inputs from week W on and checks that no
   earlier prediction moves.
3. Gate: adoption is decided only by the paired log-loss difference against production
   `MODEL_ONLY` on the same 2,133 games (95% CI upper bound strictly < 0.0000, 2-week block
   bootstrap, 10,000 reps, seed 20260). The delta on QB-change games and the affected-team
   bias (+8.20 pp today) are mechanism diagnostics, never the approval criterion.
4. Knowability at publication time, and a starter-identity guard. QB starter-change and
   low-sample-QB slices here are realized-starter / retrospective slices: prior dropbacks and
   the previous starter are strictly pre-game (`< week`), but the current game's starter is
   the realized `home_qb_id` / `away_qb_id` from the nflverse schedule, certain only at
   kickoff and retrospective relative to a Tuesday or Friday forecast. That label mixes two
   distinct phenomena: changes already known on Tuesday (offseason moves, rookies, repeat
   backup starts) versus late Thursday-Sunday injury or benching changes that a Tuesday
   model cannot anticipate until P2c. A formal P3.1 experiment must document the
   starter-identity source used in the backtest versus the Tuesday depth chart available in
   production, must not infer the starter from the evaluated game's own statistics or
   dropbacks, and must measure on the information that exists at snapshot time (for example
   the Friday report status), or the gain is not reachable.
5. Power. About 2,000 games detect roughly 0.002 in log loss only as noise. Recovering a quarter
   of the 0.0106 QB-change excess would be about 0.003, so a null result is plausible and must be
   reported as such, not wired.

Secondary tracks, in order: P3.2 (team unit strength) because the team ratings carry the replaced
QB's passing EPA (section 5); P3.3 (rest and travel) is not supported by this audit. Weeks 1 to 4
priors and probability recalibration should not precede P3.1.

Limits of this audit: slices overlap and are not a causal decomposition; the 95% CIs describe
sampling noise within 2018 to 2025 only; subgroup choices were fixed in the request, but the
`incoming_less_experienced` split and the `qb_change_and_low_sample` cut were defined after seeing
that QB changes dominate the excess, so treat them as exploratory (the pre-registered QB split is
`qb_starter_change_either_team`). The 2,133-game frame also contains 14 wild-card games played in
"week 18" of 2018 to 2020 (0.4% of the excess); they stay in to keep the frame identical to the
baseline.

## 3. Methodology and vintage provenance

Two inputs, kept apart:

- **MODEL_ONLY and market (single vintage).** `reports/baseline_components.parquet` (SHA-256 below,
  unchanged). `model_only` is restacked with the `walk_forward_model_only` pattern of PR #38: market
  columns (`spread_line`, `total_line`, `market_*`, `lgbm_mkt_*`) are dropped before the stack is
  built and asserted absent from its input and output; the stack is `fit_stack` over
  `elo`, `kf`, `lgbm`; `Ensemble` is never instantiated. The result is bit-exact
  `0.6343967426111006` on n = 2,133 (the committed `baseline_2018_2025.json` differs at the 1e-8
  level because it was produced by the full ensemble path). `market_prob` is joined from the same
  parquet by `game_id` and is only the benchmark column.
- **Slice labels (metadata only).** Starting QB ids, `div_game`, `home_rest` and `away_rest` come from
  nflverse schedules; prior dropbacks come from `qb_games` aggregated from nflverse play-by-play
  with the repository's own `aggregate_pbp`. They are joined strictly by `game_id`, never enter a
  model, and are hashed below. The PBP behind the committed parquet is not pinned
  (`reports/pbp_closed_hashes.json`), so this PBP is a later retrospective download used only to
  count dropbacks. It is not mixed into any `MODEL_ONLY` number.

Slice definitions. QB starter-change and low-sample-QB slices are **realized-starter /
retrospective slices**. They do not represent information that was necessarily available when
a Tuesday or Friday forecast would have been published.

- Prior dropbacks (`< week`) and the previous starter (`< week`) are strictly pre-game: they
  use only games in strictly earlier (season, week) batches.
- The current game's starting QB identity is the realized starter at kickoff:
  `home_qb_id` / `away_qb_id` from the nflverse schedule of that same game. That identity is
  retrospective relative to a Tuesday or Friday publication. A strictly `< week` claim for
  these slices would require reconstructing them from the starter information available at
  the publication cutoff.
- This retrospective label is valid for diagnosing where the closing market beats
  `MODEL_ONLY`, but it mixes two distinct phenomena: changes already known on Tuesday
  (offseason moves, rookies, repeat backup starts) versus late Thursday-Sunday injury or
  benching changes that a Tuesday model cannot anticipate until P2c.

Definitions:

- QB starter change: a team's realized starter differs from its previous game's starter in the
  same season, or, with no earlier game that season, from its most frequent starter of the
  previous season. Either-team change versus both teams unchanged (`stable_qb_matchup`).
- Prior dropbacks: cumulative passing dropbacks of the realized starter from 2015 up to the
  previous week. Low sample means either realized starter has fewer than 100. This is raw
  cumulative count, not the decayed `h_qb_exp` weight of the feature builder.
- Incoming less experienced: a changed realized starter with fewer prior dropbacks than the
  starter he replaces.
- Favorite buckets: favorite-side probability in [50, 60), [60, 75), [75, 100] of `MODEL_ONLY` or
  of the market, separately.
- Discrepancy: the site's `gap_pts` convention, the difference of the two printed integer
  percentages on the `MODEL_ONLY` pick side, `>= 10`. The unrounded `>= 0.10` variant is reported as
  a sensitivity (455 games).
- Short week: either team with `<= 5` rest days. Rest advantage: `home_rest - away_rest` of at
  least 2 days either way.
- No label uses a result, a post-game quantity or the final inactive list. The current
  starter identity is a kickoff fact from the finished schedule, not a post-game stat, but it
  is still retrospective relative to a pre-week publication. A runtime self-check permutes
  schedule QB ids, rest and division flags and inflates dropbacks from three cut points on
  (2019 W5, 2021 W1, 2023 W10) and asserts that every earlier label is unchanged (5,044 rows
  compared, passed). Run once with a deliberately leaky labeler, it failed as intended.

Bootstrap: paired per-game differences, stratified within season, contiguous 2-week blocks,
10,000 reps, seed 20260, rebuilt for each slice. Where a slice has one block per season the
bootstrap has no variance and the CI is reported as undefined.

<!-- BEGIN GENERATED:provenance -->
| item | value |
|---|---|
| repository_commit_sha | `592d239b19972d81a22904bc149b4e2fdd1035b9` |
| inputs clean at run | True |
| generated_at_utc | 2026-12-03T20:40:29Z |
| baseline_components.parquet SHA-256 | `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6` |
| parquet untouched vs original | True |
| MODEL_ONLY log loss (parity) | `0.6343967426111006` |
| label PBP vintage id | `nflverse-pbp-2015-2025-3800339b6ad915fc` |
| schedules SHA-256 | `4e783724402194e2fbfafffce0d630001a8bd6aeff119c32990175e97913ca50` |
| team_games SHA-256 | `e8918a5a8dc273606ebef7e0ccfc5d613952a8872089a3c5ff1f93329ffb6195` |
| qb_games SHA-256 | `7fdd4c30df311e12b28dd4f5c06a78ef39cc38d0c3fc2c6660fbd79430dd2594` |
| nflreadpy | 0.1.5 |

PBP season SHA-256 (label table input only):

| season | SHA-256 |
|---|---|
| 2015 | `bb6d6f4f8dfd52d8506fda36c1c4438ac00f950c55dbb201ae7b17ad8cacf223` |
| 2016 | `84835098ab83f7b1d3edaf04678c1c1d3a6a3a4e2a5add08c7a11685a9816f36` |
| 2017 | `ada7f6f4f31e5e7d245aab1241eb245117c84e5f1f6448ecbd54d7d1e5d78b69` |
| 2018 | `4bd22f7ff5ae590a56f4f795864f06184a3f796659a58b2e0fb15adb0417bb27` |
| 2019 | `91fd15f56849f9468ad5116a10f004b68ace23f12f353f222cda6dd1ace2e21a` |
| 2020 | `852ef0b1031cdda84871853e2c602c5436b106b6e93c77682fa31b7ca859049c` |
| 2021 | `a7ba0997f7a758eab62a02e0d39dd69e647c5d9609238b9e5f93905079cfddf0` |
| 2022 | `de59c7849620cbe59eabe3c0c187071b91f9eb31c49bba6ea4218705dfb2afed` |
| 2023 | `496694bcfc38cfa99771aac101d3759921ad6e9d5a8c69857ec229e93124b242` |
| 2024 | `41294bfa104a93247784837851cd6ff42cf7e5ba4a0ec3c9c6e94857cd450904` |
| 2025 | `27f759af4d70aa61a50bb558675cf196ab96c77792a186fe196754987e41589e` |
<!-- END GENERATED:provenance -->

## 4. Complete diagnostic tables

<!-- BEGIN GENERATED:tables -->
Total excess log loss over the frame: 52.7177 (sum of per-game model_only minus market).

### 1. Overall and by season

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `all_2018_2025` | 2133 | 0.6344 | 0.6097 | +0.0247 | [+0.0173, +0.0324] | 64.8% | 66.4% | 100.0% | 100.0% |
| `regular_season_only` | 2119 | 0.6335 | 0.6087 | +0.0248 | [+0.0173, +0.0325] | 64.9% | 66.6% | 99.6% | 99.3% |
| `postseason_rows_in_frame` | 14 | 0.7685 | 0.7546 | +0.0139 | n/a (1 block per season) | 42.9% | 42.9% | 0.4% | 0.7% |

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `2018` | 258 | 0.6318 | 0.6150 | +0.0167 | [+0.0059, +0.0284] | 63.6% | 66.3% | 8.2% | 12.1% |
| `2019` | 259 | 0.6433 | 0.6189 | +0.0244 | [-0.0052, +0.0530] | 64.9% | 63.7% | 12.0% | 12.1% |
| `2020` | 261 | 0.6174 | 0.5891 | +0.0283 | [+0.0079, +0.0500] | 66.7% | 67.8% | 14.0% | 12.2% |
| `2021` | 271 | 0.6459 | 0.6216 | +0.0244 | [-0.0025, +0.0447] | 63.1% | 62.4% | 12.5% | 12.7% |
| `2022` | 269 | 0.6379 | 0.6085 | +0.0294 | [+0.0065, +0.0526] | 62.8% | 65.8% | 15.0% | 12.6% |
| `2023` | 272 | 0.6538 | 0.6273 | +0.0265 | [+0.0187, +0.0344] | 65.1% | 68.4% | 13.7% | 12.8% |
| `2024` | 272 | 0.6062 | 0.5875 | +0.0187 | [-0.0058, +0.0458] | 67.6% | 71.3% | 9.7% | 12.8% |
| `2025` | 271 | 0.6385 | 0.6094 | +0.0291 | [+0.0117, +0.0491] | 64.6% | 65.7% | 15.0% | 12.7% |

### 2. Season timing

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `weeks_1_4` | 503 | 0.6496 | 0.6296 | +0.0200 | [+0.0123, +0.0279] | 61.2% | 63.0% | 19.1% | 23.6% |
| `weeks_5_12` | 916 | 0.6275 | 0.6108 | +0.0167 | [+0.0059, +0.0269] | 66.6% | 67.0% | 29.0% | 42.9% |
| `weeks_13_18` | 714 | 0.6325 | 0.5942 | +0.0383 | [+0.0246, +0.0518] | 65.0% | 68.1% | 51.9% | 33.5% |

### 3. Favorite magnitude, binned by model_only probability

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `coin_flip_50_60` | 778 | 0.6851 | 0.6646 | +0.0204 | [+0.0055, +0.0351] | 55.8% | 59.4% | 30.1% | 36.5% |
| `moderate_60_75` | 959 | 0.6311 | 0.6040 | +0.0271 | [+0.0164, +0.0374] | 67.3% | 67.8% | 49.3% | 45.0% |
| `heavy_75_plus` | 396 | 0.5428 | 0.5154 | +0.0274 | [+0.0104, +0.0444] | 76.5% | 77.0% | 20.6% | 18.6% |

| bucket | n | bin source | predicted fav-side mean | other source, same side | observed fav win rate | overconfidence (pp) | 95% CI (pp) | picks differ |
|---|---:|---|---:|---:|---:|---:|---|---:|
| `coin_flip_50_60` | 778 | model_only | 55.2% | 55.0% | 55.8% | -0.6 | [-3.5, +2.4] | 226 |
| `moderate_60_75` | 959 | model_only | 66.8% | 66.2% | 67.3% | -0.5 | [-3.3, +2.3] | 56 |
| `heavy_75_plus` | 396 | model_only | 80.9% | 78.7% | 76.5% | +4.3 | [+0.6, +8.1] | 4 |

### 3. Favorite magnitude, binned by market probability

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `coin_flip_50_60` | 670 | 0.7017 | 0.6805 | +0.0212 | [+0.0099, +0.0325] | 52.4% | 56.3% | 26.9% | 31.4% |
| `moderate_60_75` | 993 | 0.6582 | 0.6337 | +0.0245 | [+0.0103, +0.0384] | 65.2% | 65.8% | 46.1% | 46.6% |
| `heavy_75_plus` | 470 | 0.4882 | 0.4579 | +0.0303 | [+0.0144, +0.0462] | 81.7% | 82.3% | 27.0% | 22.0% |

| bucket | n | bin source | predicted fav-side mean | other source, same side | observed fav win rate | overconfidence (pp) | 95% CI (pp) | picks differ |
|---|---:|---|---:|---:|---:|---:|---|---:|
| `coin_flip_50_60` | 670 | market | 55.5% | 53.7% | 55.5% | -0.0 | [-3.2, +3.1] | 213 |
| `moderate_60_75` | 993 | market | 67.0% | 63.8% | 65.8% | +1.2 | [-1.2, +3.7] | 68 |
| `heavy_75_plus` | 470 | market | 80.9% | 76.5% | 82.3% | -1.4 | [-5.2, +2.3] | 5 |

### 4. Game context

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `divisional` | 767 | 0.6393 | 0.6026 | +0.0367 | [+0.0228, +0.0498] | 63.6% | 66.8% | 53.4% | 36.0% |
| `non_divisional` | 1366 | 0.6316 | 0.6136 | +0.0180 | [+0.0096, +0.0266] | 65.4% | 66.3% | 46.6% | 64.0% |
| `home_favorite_by_model_only` | 1330 | 0.6229 | 0.6069 | +0.0160 | [+0.0066, +0.0257] | 65.0% | 65.7% | 40.4% | 62.4% |
| `road_favorite_by_model_only` | 803 | 0.6535 | 0.6143 | +0.0392 | [+0.0279, +0.0508] | 64.5% | 67.6% | 59.6% | 37.6% |
| `home_favorite_by_market` | 1302 | 0.6198 | 0.6031 | +0.0166 | [+0.0083, +0.0250] | 64.7% | 66.8% | 41.1% | 61.0% |
| `road_favorite_by_market` | 831 | 0.6573 | 0.6199 | +0.0374 | [+0.0233, +0.0516] | 65.0% | 65.8% | 58.9% | 39.0% |
| `short_week_either_team` | 138 | 0.6319 | 0.5977 | +0.0342 | [+0.0036, +0.0662] | 62.3% | 69.6% | 9.0% | 6.5% |
| `no_short_week` | 1995 | 0.6346 | 0.6105 | +0.0241 | [+0.0163, +0.0321] | 65.0% | 66.2% | 91.0% | 93.5% |
| `home_rest_advantage_2d_plus` | 226 | 0.6097 | 0.5891 | +0.0206 | [+0.0009, +0.0396] | 66.4% | 68.6% | 8.8% | 10.6% |
| `even_rest_within_1d` | 1651 | 0.6381 | 0.6120 | +0.0261 | [+0.0185, +0.0339] | 64.3% | 66.2% | 81.8% | 77.4% |
| `away_rest_advantage_2d_plus` | 256 | 0.6323 | 0.6131 | +0.0193 | [-0.0031, +0.0426] | 66.4% | 66.0% | 9.4% | 12.0% |

### 5. Discrepancy regime

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `gap_ge_10pp_printed_integers` | 506 | 0.6732 | 0.6069 | +0.0663 | [+0.0382, +0.0949] | 59.9% | 66.0% | 63.6% | 23.7% |
| `gap_lt_10pp_printed_integers` | 1627 | 0.6223 | 0.6106 | +0.0118 | [+0.0070, +0.0169] | 66.3% | 66.6% | 36.4% | 76.3% |
| `gap_ge_10pp_unrounded_sensitivity` | 455 | 0.6826 | 0.6103 | +0.0723 | [+0.0412, +0.1033] | 60.0% | 65.7% | 62.4% | 21.3% |
| `model_only_and_market_pick_different_team` | 286 | 0.7246 | 0.6839 | +0.0407 | [+0.0012, +0.0819] | 44.8% | 55.9% | 22.1% | 13.4% |
| `model_only_and_market_pick_same_team` | 1847 | 0.6204 | 0.5982 | +0.0222 | [+0.0157, +0.0291] | 67.9% | 68.1% | 77.9% | 86.6% |

Cross-check against `DISCREPANCY_10PP_HISTORY` (`src/ensemblitz/explain.py`):

| field | this audit | history |
|---|---:|---:|
| n_games | 506 | 506 |
| share_pct | 23.7 | 23.7 |
| model_only_acc | 0.599 | 0.599 |
| market_acc | 0.66 | 0.658 |
| model_only_ll | 0.6732 | 0.6732 |
| market_ll | 0.6069 | 0.6069 |
| opposite_winner_n | 192 | 192 |
| ll_diff_ci95 | [0.0382, 0.0949] | [0.0382, 0.0949] |

### 6. P3.1 deep dive: QB continuity, incoming-QB experience and QB sample size

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `qb_starter_change_either_team` | 467 | 0.6441 | 0.5958 | +0.0483 | [+0.0219, +0.0755] | 65.5% | 67.5% | 42.8% | 21.9% |
| `qb_starter_change_home_only` | 214 | 0.6968 | 0.6254 | +0.0714 | [+0.0366, +0.1079] | 60.3% | 64.5% | 29.0% | 10.0% |
| `qb_starter_change_away_only` | 202 | 0.5907 | 0.5646 | +0.0261 | [-0.0030, +0.0553] | 68.8% | 69.8% | 10.0% | 9.5% |
| `qb_starter_change_both_teams` | 51 | 0.6342 | 0.5950 | +0.0392 | [-0.0275, +0.1060] | 74.5% | 70.6% | 3.8% | 2.4% |
| `qb_starter_change_on_model_only_favorite` | 197 | 0.7061 | 0.6535 | +0.0526 | [+0.0036, +0.1027] | 57.4% | 60.4% | 19.6% | 9.2% |
| `stable_qb_matchup` | 1666 | 0.6317 | 0.6136 | +0.0181 | [+0.0107, +0.0255] | 64.6% | 66.1% | 57.2% | 78.1% |
| `qb_change_week_1_new_starter_vs_prior_season_primary` | 77 | 0.6153 | 0.6381 | -0.0228 | n/a (1 block per season) | 64.9% | 64.9% | -3.3% | 3.6% |
| `qb_change_weeks_2_plus` | 390 | 0.6498 | 0.5874 | +0.0623 | [+0.0350, +0.0893] | 65.6% | 67.9% | 46.1% | 18.3% |
| `low_sample_qb_lt_100_prior_dropbacks` | 265 | 0.6278 | 0.5817 | +0.0462 | [+0.0184, +0.0747] | 67.5% | 68.7% | 23.2% | 12.4% |
| `established_qbs_both_ge_100_prior_dropbacks` | 1868 | 0.6353 | 0.6137 | +0.0217 | [+0.0147, +0.0288] | 64.4% | 66.1% | 76.8% | 87.6% |
| `min_prior_dropbacks_100_to_499` | 550 | 0.6051 | 0.5756 | +0.0295 | [+0.0164, +0.0426] | 68.0% | 70.7% | 30.8% | 25.8% |
| `min_prior_dropbacks_500_plus` | 1318 | 0.6479 | 0.6295 | +0.0184 | [+0.0098, +0.0272] | 62.9% | 64.2% | 46.0% | 61.8% |
| `qb_change_incoming_less_experienced` | 297 | 0.6371 | 0.5688 | +0.0682 | [+0.0312, +0.1068] | 67.7% | 69.7% | 38.4% | 13.9% |
| `qb_change_incoming_not_less_experienced` | 170 | 0.6564 | 0.6429 | +0.0135 | [-0.0176, +0.0454] | 61.8% | 63.5% | 4.3% | 8.0% |
| `qb_change_or_low_sample` | 591 | 0.6386 | 0.5997 | +0.0389 | [+0.0177, +0.0612] | 65.1% | 67.2% | 43.6% | 27.7% |
| `qb_change_and_low_sample` | 141 | 0.6366 | 0.5529 | +0.0837 | [+0.0369, +0.1296] | 70.9% | 70.9% | 22.4% | 6.6% |
| `neither_qb_change_nor_low_sample` | 1542 | 0.6328 | 0.6135 | +0.0193 | [+0.0117, +0.0270] | 64.7% | 66.1% | 56.4% | 72.3% |

Overlap of the >= 10 pp discrepancy bucket with QB changes:

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `gap_ge_10pp_and_qb_change` | 183 | 0.6886 | 0.5824 | +0.1062 | [+0.0449, +0.1658] | 59.6% | 67.2% | 36.9% | 8.6% |
| `gap_ge_10pp_and_stable_qb` | 323 | 0.6644 | 0.6208 | +0.0437 | [+0.0123, +0.0760] | 60.1% | 65.3% | 26.7% | 15.1% |
| `gap_lt_10pp_and_qb_change` | 284 | 0.6154 | 0.6044 | +0.0110 | [-0.0009, +0.0229] | 69.4% | 67.6% | 5.9% | 13.3% |
| `gap_lt_10pp_and_stable_qb` | 1343 | 0.6238 | 0.6118 | +0.0120 | [+0.0063, +0.0178] | 65.7% | 66.3% | 30.5% | 63.0% |
| `gap_ge_10pp_and_low_sample` | 98 | 0.6600 | 0.5521 | +0.1079 | [+0.0419, +0.1740] | 68.4% | 70.4% | 20.1% | 4.6% |

| overlap measure | value |
|---|---:|
| gap_ge_10pp_games | 506 |
| share_of_gap_ge_10pp_games_with_qb_change | 36.2% |
| share_of_qb_change_games_with_gap_ge_10pp | 39.2% |
| share_of_all_games_with_gap_ge_10pp | 23.7% |

| excess log loss (sum) | value | share of total |
|---|---:|---:|
| total_excess_ll | 52.7177 | 100.0% |
| excess_in_qb_change | 22.5518 | 42.8% |
| excess_in_low_sample | 12.2327 | 23.2% |
| excess_in_qb_change_or_low_sample | 22.9817 | 43.6% |
| excess_in_gap_ge_10pp | 33.5373 | 63.6% |
| excess_in_gap_ge_10pp_and_qb_change | 19.4368 | 36.9% |
| excess_in_stable_established_qb_games | 29.7360 | 56.4% |
| frame_delta_ll_if_qb_change_excess_were_zero | 0.0141 | |

Affected team (exactly one team starts a less experienced incoming QB):

| measure | value |
|---|---:|
| n | 279 |
| model_only_mean_win_prob_of_affected_team | 0.4333 |
| market_mean_win_prob_of_affected_team | 0.3587 |
| observed_win_rate_of_affected_team | 0.3513 |
| model_only_minus_observed_pp | +8.20 |
| market_minus_observed_pp | +0.75 |
| model_only_minus_market_pp | +7.46 |

QB change by timing and by favorite side:

| slice | n | MODEL_ONLY LL | market LL | delta LL | 95% CI | MODEL_ONLY acc | market acc | share of excess LL | share of games |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `weeks_1_4_qb_change` | 127 | 0.6202 | 0.6146 | +0.0056 | [-0.0303, +0.0527] | 65.4% | 66.1% | 1.3% | 6.0% |
| `weeks_1_4_stable_qb` | 376 | 0.6596 | 0.6346 | +0.0249 | [+0.0181, +0.0325] | 59.8% | 62.0% | 17.8% | 17.6% |
| `weeks_5_12_qb_change` | 164 | 0.6417 | 0.6223 | +0.0194 | [-0.0121, +0.0515] | 68.3% | 65.2% | 6.0% | 7.7% |
| `weeks_5_12_stable_qb` | 752 | 0.6244 | 0.6083 | +0.0161 | [+0.0056, +0.0262] | 66.2% | 67.4% | 22.9% | 35.3% |
| `weeks_13_18_qb_change` | 176 | 0.6635 | 0.5576 | +0.1060 | [+0.0638, +0.1457] | 63.1% | 70.5% | 35.4% | 8.3% |
| `weeks_13_18_stable_qb` | 538 | 0.6224 | 0.6062 | +0.0162 | [+0.0034, +0.0283] | 65.6% | 67.3% | 16.5% | 25.2% |
| `road_favorite_and_qb_change` | 177 | 0.6706 | 0.6087 | +0.0619 | [+0.0233, +0.1021] | 65.5% | 66.7% | 20.8% | 8.3% |
| `road_favorite_and_stable_qb` | 626 | 0.6486 | 0.6159 | +0.0327 | [+0.0211, +0.0441] | 64.2% | 67.9% | 38.9% | 29.3% |
| `home_favorite_and_qb_change` | 290 | 0.6279 | 0.5879 | +0.0400 | [+0.0077, +0.0730] | 65.5% | 67.9% | 22.0% | 13.6% |
| `home_favorite_and_stable_qb` | 1040 | 0.6215 | 0.6122 | +0.0093 | [+0.0003, +0.0184] | 64.8% | 65.1% | 18.4% | 48.8% |

Label coverage: starter change known for 2133 of 2133 games, dropbacks for 2133. The feature builder's own `*_qb_change` flag agrees with this audit's flag on 4231 of 4266 team-sides.

### Ranked leaks (named regimes with positive delta, by share of total excess log loss; regimes overlap)

| rank | slice | n | delta LL | 95% CI | share of excess | share of games | concentration |
|---:|---|---:|---:|---|---:|---:|---:|
| 1 | `5_discrepancy/gap_ge_10pp_printed_integers` | 506 | +0.0663 | [+0.0382, +0.0949] | 63.6% | 23.7% | 2.68 |
| 2 | `4_game_context/road_favorite_by_model_only` | 803 | +0.0392 | [+0.0279, +0.0508] | 59.6% | 37.6% | 1.58 |
| 3 | `4_game_context/divisional` | 767 | +0.0367 | [+0.0228, +0.0498] | 53.4% | 36.0% | 1.49 |
| 4 | `2_season_timing/weeks_13_18` | 714 | +0.0383 | [+0.0246, +0.0518] | 51.9% | 33.5% | 1.55 |
| 5 | `3_favorite_magnitude/by_model_only_probability/moderate_60_75` | 959 | +0.0271 | [+0.0164, +0.0374] | 49.3% | 45.0% | 1.10 |
| 6 | `6_qb_p31_deep_dive/qb_starter_change_either_team` | 467 | +0.0483 | [+0.0219, +0.0755] | 42.8% | 21.9% | 1.95 |
| 7 | `6_qb_p31_deep_dive/qb_change_incoming_less_experienced` | 297 | +0.0682 | [+0.0312, +0.1068] | 38.4% | 13.9% | 2.76 |
| 8 | `6_qb_p31_deep_dive/overlap_with_gap_ge_10pp/gap_ge_10pp_and_qb_change` | 183 | +0.1062 | [+0.0449, +0.1658] | 36.9% | 8.6% | 4.30 |
| 9 | `3_favorite_magnitude/by_model_only_probability/coin_flip_50_60` | 778 | +0.0204 | [+0.0055, +0.0351] | 30.1% | 36.5% | 0.83 |
| 10 | `2_season_timing/weeks_5_12` | 916 | +0.0167 | [+0.0059, +0.0269] | 29.0% | 42.9% | 0.68 |
| 11 | `6_qb_p31_deep_dive/low_sample_qb_lt_100_prior_dropbacks` | 265 | +0.0462 | [+0.0184, +0.0747] | 23.2% | 12.4% | 1.87 |
| 12 | `6_qb_p31_deep_dive/qb_change_and_low_sample` | 141 | +0.0837 | [+0.0369, +0.1296] | 22.4% | 6.6% | 3.39 |
| 13 | `5_discrepancy/model_only_and_market_pick_different_team` | 286 | +0.0407 | [+0.0012, +0.0819] | 22.1% | 13.4% | 1.65 |
| 14 | `3_favorite_magnitude/by_model_only_probability/heavy_75_plus` | 396 | +0.0274 | [+0.0104, +0.0444] | 20.6% | 18.6% | 1.11 |
| 15 | `2_season_timing/weeks_1_4` | 503 | +0.0200 | [+0.0123, +0.0279] | 19.1% | 23.6% | 0.81 |
| 16 | `4_game_context/short_week_either_team` | 138 | +0.0342 | [+0.0036, +0.0662] | 9.0% | 6.5% | 1.38 |
<!-- END GENERATED:tables -->

## 5. Read-only code audit notes on the current QB pipeline

Current behavior (all paths relative to `src/ensemblitz/`):

- **Starter identity.** `features/build.py:138-139` takes the starter from the schedule's
  `home_qb_id` / `away_qb_id` (the QB who actually started) and falls back to the team's last
  starter only when the id is missing (never in the 2018 to 2025 frame: 2,133 of 2,133 known).
- **Rating and shrinkage.** `features/build.py:60` builds `DecayedMean(qb_decay=0.97, qb_prior=200)`
  (parameters at `features/build.py:29-31`). `features/ratings.py:23` computes
  `(sum_wx + 200 * prior_mean) / (sum_w + 200)` with `prior_mean` defaulting to `0.0`
  (`features/ratings.py:17`). Each QB's EPA per dropback is updated after the game with weight
  equal to his dropbacks (`features/build.py:221-223`) and decays by 0.97 per update of that QB
  (`features/ratings.py:31-32`).
- **Lag and season handling.** State is read before a week batch and updated after it
  (`features/build.py:67-84`), so there is no same-week lookahead. At each new season every QB's
  evidence is multiplied by 0.8 (`features/build.py:72`, `features/ratings.py:34-37`).
- **Change flag.** `features/build.py:145-146` flags a change against the last starter of any
  earlier game, across seasons (`last_qb`, `features/build.py:62`, updated at `:224-226`). It
  agrees with the strict in-season or prior-season-primary definition of this audit on 4,231 of
  4,266 team-sides. The flag is binary.
- **Where the QB features go.** `feature_columns` (`features/build.py:231-245`) passes
  `h_qb_rate`, `a_qb_rate`, `qb_diff`, `h_qb_exp`, `a_qb_exp`, `h_qb_change`, `a_qb_change` to
  LightGBM only. `MODEL_COMPONENTS = ["elo", "kf", "lgbm"]` (`models/ensemble.py:17`); Elo
  (`features/ratings.py:48-71`) and the Kalman component have no QB input.
- **Explanation layer.** `explain.py:220-229` only prints the same `h_qb_rate`, `h_qb_exp` and
  change flags; it adds nothing to the number.

Structural gaps found:

1. **No replacement-level prior.** An unseen or backup QB has weight 0 and value exactly 0.0
   (`features/ratings.py:23` with `prior_mean=0.0`), i.e. the model treats him as an average
   passer. The affected-team result (+7.5 pp vs market) is what that assumption costs when the
   incoming QB has less experience than the one he replaces.
2. **Team ratings are not QB-aware.** Offense pass, rush and success ratings are updated from the
   team's EPA regardless of who played (`features/build.py:204-220`), so after a QB change the
   team keeps the previous QB's decayed passing EPA. Elo and Kalman cannot react at all, which
   leaves LightGBM (about 470 changed-QB games in the scoring frame, fewer in each training fold)
   as the only component that can learn the effect.
3. **Binary change flag, no direction or size.** `qb_change` does not say whether the new starter
   is a downgrade; the experience split in this audit shows the direction matters (+0.0682 vs
   +0.0135).
4. **Experience is a decayed weight, not a sample size.** `h_qb_exp` is the decayed sum of
   dropbacks (`features/ratings.py:31`), so it shrinks with both age and the season factor and is
   not comparable to a career count; the model cannot tell a rookie from a veteran returning from a
   long injury except through that weight.
5. **Retrospective starter (realized-starter / retrospective slices).** Because the starter
   is read from the finished schedule (`home_qb_id` / `away_qb_id`), the current-game starter
   identity is known with certainty only at kickoff. Prior dropbacks and the previous starter
   remain strictly `< week`. The backtest therefore gives the model information a Tuesday
   snapshot does not have, and the label mixes Tuesday-known changes with late Thursday-Sunday
   injury or benching changes that a Tuesday model cannot anticipate until P2c. The measured
   gap to the market is, if anything, optimistic for the model.

## 6. Reproducible command

```bash
make install
ensemblitz update --last 2025        # nflverse schedules and PBP into data/ (no Odds API)
python scripts/audit_model_only_errors.py
```

The script refuses to run with uncommitted changes under `src/`, `scripts/`, `models/`, `uv.lock` or
`reports/baseline_components.parquet` (use `--allow-dirty` for development only), asserts the
parity value `0.6343967426111006`, and rewrites `reports/model_only_error_decomposition.json` and
the generated blocks of this file. Re-running on the same inputs gives identical figures.
