# Playoff leverage audit (offline)

Read-only audit. No `src/` change, no Odds API call, no new prediction. Every number
below comes from `scripts/diag_playoff_leverage_audit.py` and equals
`reports/playoff_leverage_audit.json`.

Sign convention: `delta LL = mean(ll_model_only - ll_market)`. Positive means
`MODEL_ONLY` loses. Bootstrap: stratified within season, contiguous 2-week blocks,
10,000 reps, seed 20260. Primary tests use Holm-Bonferroni.

## Verdict

**Display-only Playoff Stakes / Rest-Risk flag: GO.** Pre-game playoff stakes can be computed with zero lookahead and labeled context only. Because official NFL tiebreakers such as common games, net points, and touchdowns are omitted, any display-only stakes flag is an approximation, not an official mathematical clinch or elimination determination. H3 shows the closing market reflects leverage-related information more than `MODEL_ONLY` in the final 3 weeks. The live 2026 site already uses the 7-team, 1-bye format in playoffs.py.

**Modeling: NO-GO.** H2 did not find larger MODEL_ONLY excess in asymmetric games; the contrast went the other way (`-0.0290`, CI `[-0.0552, -0.0048]`), driven primarily by `eliminated_no_stakes` (`n = 99`), while `clinched_rest_risk` (`n = 31`) is underpowered with a wide CI. Residual slopes versus outcomes have CIs that cross zero. Production predict.py also runs on Tuesday, before rest and starter announcements.

Empirical findings:

- H1 late-minus-earlier delta LL +0.0347 CI [+0.0144, +0.0541]
- H2 asymmetric-minus-balanced delta LL -0.0290 CI [-0.0552, -0.0048]
- H3 slope of lev_asym on (p_market - p_model_only) +0.0766 CI [+0.0396, +0.1109]

H2 asked whether asymmetric games carry larger MODEL_ONLY excess. The estimated contrast is negative: balanced final-3 games lose more log loss than asymmetric games. In secondary (non-Holm-corrected) subgroup checks against balanced games, this negative contrast is driven primarily by `eliminated_no_stakes` (`n = 99`, diff `-0.0363`, CI `[-0.0631, -0.0090]`), whereas `clinched_rest_risk` (`n = 31`, diff `-0.0058`, CI `[-0.0672, +0.0538]`) is underpowered. Under the `lev_po`-only stakes rule (`secondary.h2_lev_po`), the contrast crosses zero (`-0.0238`, CI `[-0.0540, +0.0051]`). H3 is the clearer result: the closing market reflects leverage-related information more than `MODEL_ONLY` does, but this is not proof that resting starters is the sole or causal mechanism. The H4 placebo slope is consistent with no mid-season shift, though a null placebo does not prove causality. Outcome residuals versus MODEL_ONLY and versus the market have CIs that cross zero.

This audit does not authorize a model fit, a site change, or a new ingest.

## Frame and provenance

- PBP vintage: `nflverse-pbp-2015-2025-2ba7582de4753104`
- `reports/baseline_components.parquet` SHA-256: `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`
- schedules SHA-256: `4064e83c007a32cb0153ad003c81b76aadddf7a528902927b82f0af73f578755`
- cache scoring frame n: `2133` decided games, 2018-2025
- leverage analysis n: `2119` true regular-season decided games
- excluded wild-card games inside the cache frame: `14`
- restacked MODEL_ONLY log loss: `0.632817621634909`
- market log loss: `0.6087238388610883`
- overall excess: `+0.0241`
- Monte Carlo: n_sims `10000`, seed `20260`, runtime `160.2` s
- Odds API calls: `0`
- lookahead flips unchanged: `true`

## Era rules and tiebreakers

- 2018-2019: 17 weeks, 16 games, 6 playoff teams, 2 byes per conference.
- 2020: 17 weeks, 16 games, 7 playoff teams, 1 bye per conference.
- 2021-2025: 18 weeks, 17 games, 7 playoff teams, 1 bye per conference.
- `playoffs.py` ranking helpers are reused. Slot and bye counts are era parameters
  inside this script. `playoffs.py` itself stays at 7 teams and 1 bye.
- Tiebreakers match `playoffs.py`: win percentage, head-to-head, division or conference
  record, strength of victory, strength of schedule, then a seeded coin flip.
  Common games, net points and touchdowns are not computed.
- Remaining games use pre-week Elo ratings from games with `week < w`. Realized
  outcomes of week `>= w` are not used.

## Pre-registered thresholds

- clinched / near-100% playoffs: `make_playoffs_prob >= 0.99` and `lev_any < 0.02`
- eliminated / near-0%: `make_playoffs_prob < 0.01`
- `playing_for_stakes`: `lev_any >= 0.1`
- high `|lev_asym|`: `>= 0.1`
- `lev_any = max(lev_po, lev_div, lev_bye)`

## Sample sizes

| slice | decided n | played including ties |
|---|---:|---:|
| all | 2119 | 2127 |
| final_3 | 383 | 383 |
| final_4 | 511 | 511 |
| final_1 | 128 | 128 |
| placebo_w10_w12 | 342 | 343 |
| earlier_excluding_final_3 | 1736 | 1744 |

Per season decided n, final 3 weeks:

| season | n |
|---|---:|
| 2018 | 48 |
| 2019 | 48 |
| 2020 | 48 |
| 2021 | 48 |
| 2022 | 47 |
| 2023 | 48 |
| 2024 | 48 |
| 2025 | 48 |

## Primary tests

| test | estimate | 95% CI | bootstrap p | Holm p | n |
|---|---:|---|---:|---:|---|
| H1 late minus earlier delta LL | 0.0347 | [+0.0144, +0.0541] | 0.0014 | 0.0042 | 383 vs 1736 |
| H2 asymmetric minus balanced, final 3 | -0.0290 | [-0.0552, -0.0048] | 0.0166 | 0.0332 | 130 vs 253 |
| H3 slope, market minus model, final 3 | 0.0766 | [+0.0396, +0.1109] | < 0.0001 | < 0.0001 | 383 |
| H4 placebo slope, weeks 10-12 | 0.0335 | [-0.0188, +0.0721] | 0.2004 | 0.2004 | 342 |

Note: with 10,000 bootstrap resamples, a tail count of 0 is reported as `< 0.0001` rather than literal zero probability.

H1 MDE at 80% power (from CI width): `0.0284`.
H2 MDE at 80% power: `0.0361`. Final-3 decided n is `383`. Clinched-rest-risk n is `31`.

## H2 splits and H3 secondary outcomes

Subgroup comparisons below are **secondary** (not Holm-corrected primary tests):

- final 3 asymmetric delta LL: `0.0333` [+0.0163, +0.0483] (n=130)
- final 3 balanced delta LL: `0.0624` [+0.0416, +0.0841] (n=253)
- clinched rest risk delta LL: `0.0565` [-0.0033, +0.1103] (n=31; underpowered, wide CI)
- eliminated no stakes delta LL: `0.0261` [+0.0091, +0.0446] (n=99)
- secondary contrast, `eliminated_no_stakes` minus balanced: `-0.0363` [-0.0631, -0.0090] (n=99 vs 253)
- secondary contrast, `clinched_rest_risk` minus balanced: `-0.0058` [-0.0672, +0.0538] (n=31 vs 253)
- high `|lev_asym|` minus low, final 3: `-0.0427` [-0.0763, -0.0074]

H3 slopes on the final 3 weeks:

| outcome | slope | 95% CI | Pearson |
|---|---:|---|---:|
| p_market - p_model_only | 0.0766 | [+0.0396, +0.1109] | 0.1978 |
| y - p_model_only | 0.0703 | [-0.0303, +0.1520] | 0.0425 |
| y - p_market | -0.0063 | [-0.0832, +0.0541] | -0.0040 |
| logit(p_market) - logit(p_model_only) | 0.3814 | [+0.2075, +0.5475] | 0.2090 |

## Sensitivities

- final 4 H1-style late minus earlier: `0.0337` [+0.0167, +0.0508]
- final week only delta LL: `0.0934` [+0.0538, +0.1308] (n=128; season-cluster bootstrap, because a one-week slice has one block per season)
- H3 slope using `lev_po` only: `0.0764` [+0.0290, +0.1174]
- H2 using `lev_po` stakes rule (`secondary.h2_lev_po`): `-0.0238` [-0.0540, +0.0051] (n=95 vs 288; crosses zero).

## QB / starter surprise (retrospective)

Labels use the realized starter of the current game versus the previous starter of
that team. They diagnose overlap. They are not Tuesday features.

- final 3 QB-change share: `0.2846` (n=109 / 383)
- asymmetric and QB change: `40` of `130`
- clinched rest risk and QB change: `10` of `31`

## Limitations

- Monte Carlo uses simplified tiebreakers and Elo remaining-game probabilities.
- Week is the information cutoff. Thursday results inside week `w` are unused.
- Resting starters are often announced after Tuesday.
- Clinched-rest-risk counts are small, so residual CIs are wide.
- 2018-2019 need 6 playoff teams and 2 byes. Live `playoffs.py` is the 2020+ format.
- `reports/baseline_components.parquet` holds 2,133 decided games from 2018-2025,
  including 14 wild-card games from 2018-2020 (4 in 2018, 4 in 2019, and 6 in 2020)
  that entered via `week <= 18`. Regular-season-only analyses exclude those 14 games
  and use 2,119 decided games. The frozen baseline is left untouched pending a separate
  read-only impact audit PR.

JSON run: `generated_at_utc` `2026-12-23T11:40:09Z`, repository commit
`e1456ed92e94ecb9216d67fa4f5abc64eddd8a9c`.
