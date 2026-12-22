# Matchup Card v2 data-source, license, and orthogonal-signal audit

Offline, read-only audit. No `src/` change, no Odds API call, no model fit, no new
prediction. It checks whether six candidate families can be shown on Matchup Card v2
and whether any of them has residual evidence for a later pre-registered P3.2b
experiment. Every number below comes from `scripts/diag_matchup_signals_audit.py`
and equals `reports/matchup_signals_audit.json`.

GitHub **#58** left 56.5% of the `MODEL_ONLY` versus market excess log loss in the
stable-QB slice (`n = 1,666`) and found that leftover loss is not organized by the
pass, rush, or success-rate matchups LightGBM already consumes. This audit measures
the six families named in `docs/ROADMAP.md` for Matchup Card v2.

Sign convention: `delta LL = mean(ll_model_only - ll_market)`. Positive means
`MODEL_ONLY` loses. Bootstrap: stratified within season, contiguous 2-week blocks,
10,000 reps, seed 20260. Spearman correlations and high-versus-low contrasts both
carry 95% percentile intervals from that bootstrap. GitHub **#58** reported Spearman
point estimates without intervals; this audit adds the intervals.

Lag rule: expanding team rates from completed regular-season plays in strictly
earlier `(season, week)` batches, closed seasons 2015-2025. A runtime self-check
scrambles inputs from 2019 week 5, 2021 week 1, and 2023 week 10 onward and confirms
that earlier lagged features do not move (`5,044` rows compared).

## 1. Verdict

**Matchup Card v2: GO for five PBP families, NO-GO for coverage shell.**

Sack rate, QB-hit rate, explosive-play rate, third-down conversion, red-zone TD
efficiency, and pace can be computed from nflverse play-by-play under CC BY 4.0 for
every closed season 2015-2025. Display-only site context is license-clean for those
five families. True pressure (`was_pressure`), man versus zone, coverage shell, and
blitz counts are not on default PBP. They live in participation or FTN charting,
both CC BY-SA 4.0, outside the current site CC BY 4.0 ingest.

**P3.2b: NO-GO.** On the stable-QB slice, every primary residual Spearman interval
and every primary high-versus-low contrast interval crosses zero. The leftover
`+0.0174` stable-QB excess from **#58** is not stratified by these lagged
differentials at a 95% interval that excludes zero.

This audit does not authorize a model fit, a site change, or a new ingest.

## 2. Frame and provenance

`MODEL_ONLY` is restacked from `reports/baseline_components.parquet`
(SHA-256 `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`) with
market columns dropped before the stack. Restacked `MODEL_ONLY` log loss is
`0.633668692040869`. Market log loss is `0.609681478773615`. Overall excess is
`+0.0240` on `n = 2,133` (2018-2025). Stable-QB `n = 1,666` and QB-change `n = 467`
match **#58**. Slim PBP hashes match vintage `nflverse-pbp-2015-2025-2ba7582de4753104`.
Odds API calls: `0`.

JSON run: `generated_at_utc` `2026-12-22T19:25:02Z`, repository commit
`da45056feda5d6e6ae0a7ba96b295d7411d62067`. Full PBP, participation, and FTN files
used for measurement sit under `data/audit/` and are not committed.

## 3. Source, license, coverage, missingness

Default `load_pbp` in this run has 372 columns and does not include
`was_pressure`, `defense_man_zone_type`, `defense_coverage_type`, or
`number_of_pass_rushers`. The project slim cache keeps `PBP_COLS` only.

| family | table and columns | license | seasons | play-level missingness |
|---|---|---|---|---|
| sack / QB hit | PBP `sack`, `qb_hit`, `qb_dropback` | CC BY 4.0 | 2015-2025 | `0.0` on dropbacks, every season |
| true pressure | participation `was_pressure` | CC BY-SA 4.0 | 2016-2025; 2015 unavailable | dropback coverage `0.8871` to `1.0000` |
| explosive | PBP `yards_gained`, `pass`, `rush` | CC BY 4.0 | 2015-2025 | yards missing on scrimmage `0.000877` to `0.001597` |
| third down | PBP `down`, `third_down_converted`, `third_down_failed` | CC BY 4.0 | 2015-2025 | flag missing on third down `0.001066` to `0.002610` |
| red zone | PBP `yardline_100`, `fixed_drive`, `touchdown` | CC BY 4.0 | 2015-2025 | yardline missing on scrimmage `0.0` in 2015 and 2025 |
| pace | PBP scrimmage plays; neutral uses `wp` in `[0.20, 0.80]` and `qtr <= 3` | CC BY 4.0 | 2015-2025 | `wp` missing on scrimmage `0.0` in 2015 and 2025 |
| man / zone and shell | participation `defense_man_zone_type`, `defense_coverage_type` | CC BY-SA 4.0 | 2016-2025 file; labels start 2018 | 2016-2017 dropback coverage `0.0`; 2018-2022 about `0.886` to `0.893`; 2023-2025 `0.9959` to `0.9991` |
| blitz | FTN `n_blitzers` | CC BY-SA 4.0 | 2022-2025 | dropback coverage `0.9966` to `1.0000` |

nflverse-data `LICENSE.md` is CC BY 4.0. nflreadr documents participation as
CC BY-SA 4.0, attributed to NFL NextGenStats via nflverse through 2022 and to FTN
Data via nflverse from 2023, and states that 2023+ participation is released after
the postseason. FTN charting is CC BY-SA 4.0, available from 2022, charted within
48 hours after each game. PFR advanced stats start in 2018, are not in the current
ingest, and were not used.

ShareAlike is redistributable with attribution, and it is a different license from
the CC BY 4.0 notice on the site. Publishing those fields would also miss 2015
(participation) or 2015-2021 (FTN blitz).

Regular-season PBP rows used here: 2015 `46,141` plays and `20,234` dropbacks;
2025 `46,452` plays and `19,830` dropbacks.

Lagged pre-game differentials on the `n = 2,133` scoring frame are complete for
sack/hit, explosive, third down, red zone, pace, and participation pressure
(missing rate `0.0`). `net_man` is missing on `15 / 2,133 = 0.0070` games.
`net_blitz` is missing on `1,064 / 2,133 = 0.4988` games.

## 4. Temporal validity

All six families are play or charting outcomes of completed games. The lagged
rates used below read only earlier `(season, week)` batches. Coverage and blitz
inherit the same lag, with the extra limit that 2023+ participation is a
postseason release, so a live Tuesday card could not use current-season coverage
labels even if the license were accepted.

The leakage self-check passed.

## 5. Overlap with LightGBM pass / rush / success matchups

Spearman correlation of lagged signed nets with current unit columns, stable-QB
slice. `max |rho|` is the largest absolute correlation against `h_vs_a_*`,
`a_vs_h_*`, and `net_*` for pass, rush, and success.

| lagged metric | Spearman vs `net_pass` | vs `net_rush` | vs `net_sr` | max abs vs unit features |
|---|---:|---:|---:|---:|
| `net_hit_sack` | -0.1581 | -0.1487 | -0.1723 | 0.1723 |
| `net_explosive` | 0.2488 | 0.1738 | 0.2693 | 0.2693 |
| `net_third` | 0.4191 | 0.1015 | 0.4152 | 0.4191 |
| `net_rz_td` | 0.4150 | 0.1888 | 0.3565 | 0.4150 |
| `net_pace` | -0.0062 | 0.0120 | -0.0045 | 0.0407 |
| `combined_pace` | -0.0006 | -0.0206 | -0.0057 | 0.1594 |
| `net_pressure` | -0.2544 | -0.0658 | -0.1639 | 0.2544 |
| `net_man` | 0.0841 | 0.0383 | 0.0588 | 0.0841 |
| `net_blitz` | -0.0530 | 0.0201 | -0.0028 | 0.0530 |

Pace, man-rate, and blitz are nearly orthogonal to the current unit family.
Third-down and red-zone nets share about `0.42` Spearman with `net_pass` and
`net_sr`. That is overlap, not an algebraic copy of `h_vs_a_pass`.

## 6. Residual check, 2018-2025

Primary residual metric per family is the absolute lagged mismatch. High versus
low splits at the slice median. Contrast is mean excess log loss in the high
group minus the low group.

### Stable-QB slice, `n = 1,666`

| family | metric | n | Spearman | 95% CI | contrast high-low | 95% CI |
|---|---|---:|---:|---|---:|---|
| sack / hit | `abs_net_hit_sack` | 1666 | -0.0415 | [-0.0844, +0.0016] | -0.0106 | [-0.0242, +0.0031] |
| explosive | `abs_net_explosive` | 1666 | -0.0110 | [-0.0516, +0.0295] | -0.0017 | [-0.0147, +0.0112] |
| third down | `abs_net_third` | 1666 | +0.0043 | [-0.0365, +0.0449] | +0.0041 | [-0.0113, +0.0200] |
| red zone | `abs_net_rz_td` | 1666 | -0.0212 | [-0.0628, +0.0187] | +0.0055 | [-0.0072, +0.0180] |
| pace | `abs_pace_diff` | 1666 | +0.0096 | [-0.0333, +0.0536] | -0.0046 | [-0.0194, +0.0099] |
| coverage | `abs_net_man` | 1663 | -0.0216 | [-0.0695, +0.0256] | -0.0022 | [-0.0176, +0.0126] |

Every primary interval in that table crosses zero.

Signed companions on the same slice also cross zero, with one exception:
`net_man` Spearman `-0.0560`, 95% CI `[-0.1091, -0.0020]`, `n = 1,663`. The
matching high-versus-low contrast is `-0.0129`, CI `[-0.0316, +0.0058]`, which
crosses zero. `net_blitz` uses `n = 827` stable-QB games and both intervals cross
zero. Participation pressure intervals cross zero.

### All games, `n = 2,133`

| family | metric | n | Spearman | 95% CI | contrast high-low | 95% CI |
|---|---|---:|---:|---|---:|---|
| sack / hit | `abs_net_hit_sack` | 2133 | -0.0373 | [-0.0759, +0.0009] | -0.0125 | [-0.0272, +0.0020] |
| explosive | `abs_net_explosive` | 2133 | -0.0297 | [-0.0672, +0.0081] | -0.0004 | [-0.0148, +0.0145] |
| third down | `abs_net_third` | 2133 | -0.0151 | [-0.0503, +0.0215] | -0.0048 | [-0.0207, +0.0108] |
| red zone | `abs_net_rz_td` | 2133 | -0.0254 | [-0.0620, +0.0091] | +0.0034 | [-0.0094, +0.0164] |
| pace | `abs_pace_diff` | 2133 | +0.0092 | [-0.0337, +0.0535] | -0.0014 | [-0.0178, +0.0151] |
| coverage | `abs_net_man` | 2118 | -0.0353 | [-0.0751, +0.0036] | -0.0065 | [-0.0206, +0.0077] |

On the full frame every primary interval crosses zero, including signed `net_man`
(Spearman `-0.0328`, CI `[-0.0779, +0.0123]`).

## 7. Recommendations

### Matchup Card v2 (display-only)

| family | verdict | why |
|---|---|---|
| sack / QB hit | GO | CC BY 4.0 PBP, 2015-2025, dropback missingness `0.0` |
| explosive plays | GO | CC BY 4.0 PBP, 2015-2025, scrimmage yards missingness below `0.0016` |
| third down | GO | CC BY 4.0 PBP, 2015-2025 |
| red zone | GO | CC BY 4.0 PBP, 2015-2025 |
| pace and neutral tempo | GO | CC BY 4.0 PBP, 2015-2025 |
| true pressure | NO-GO | participation, CC BY-SA 4.0, 2015 absent |
| coverage shell / man-zone / blitz | NO-GO | absent from PBP; SA license; incomplete seasons; 2023+ participation after the postseason |

A later site PR can add the five GO rows as context. They stay out of every
published probability.

### P3.2b experiment

**NO-GO.** No license-clean family has a stable-QB primary residual interval that
excludes zero. The signed `net_man` Spearman interval on the stable-QB slice is
the only residual interval that excludes zero. That metric is CC BY-SA, missing
for 2015-2017 labels, absent from the full-frame interval, and its contrast
crosses zero. It is not enough to open a pre-registered P3.2b arm.

A later experiment would still need the **#43** gate: 95% CI upper bound strictly
below `0.0000` and Holm `p < 0.05` on `n = 2,133`.

## 8. Reproduce

```bash
make install
uv run --frozen ensemblitz update --last 2025
# Cache full PBP 2015-2025, participation 2016-2025, and FTN 2022-2025 under data/audit/.
uv run --frozen python scripts/diag_matchup_signals_audit.py
```

The script refuses a cache or slim PBP vintage that does not match the adopted
hashes, restacks `MODEL_ONLY` without market columns, and writes only
`reports/matchup_signals_audit.json`.
