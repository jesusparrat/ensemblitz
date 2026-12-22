# Weather temporal-validity and train/serve audit

Read-only measurement of when nflverse `temp` and `wind` exist, and of how those
fields enter LightGBM. Nothing in this file authorizes a production code change
or `P3.4`.

Numbers below come from `scripts/diag_weather_temporal_validity.py` writing
`reports/weather_temporal_validity.json`. Rates use the same denominator as
GitHub **#50**: outdoor games with both raw `temp` and raw `wind` missing,
divided by all games in the season after `clean_schedules`.

## Verdict

**Train/serve skew is real. Historical weather is not a Tuesday forecast.**

LightGBM trains on 2015-2025 schedule weather that is almost fully present after
the season closes, and live `predict.py` serves 58 F / 7 mph on nearly every
2026 outdoor game that has not yet been backfilled. Elo and Kalman do not use
weather. This audit does not recompute SHAP or the **#50** ablation.

`P3.4` stays parked. No `src/` change follows from this report.

## Provenance

- `repository_commit_sha` at the JSON run: `8e9f46d5071fd85082a0691b5c6727adb3b0c88d`
- schedules parquet: `/tmp/nflverse/schedules.parquet` (not committed)
- schedules SHA-256: `dd10d1998a9f03342cee4e2fe9192e6e465725c4e570e2d2a5df182d4e2632fd`
- schedules rows after `clean_schedules`: 3300 (0 dropped)
- Odds API calls: 0
- Download of that parquet: 2026-12-22T18:15:55Z to 2026-12-22T18:15:56Z
- **#50** drop (2026-12-17): schedules SHA-256
  `9bf5008d54550e6672e1d8f4c653fb9435b6fb1e997b3916edf3588961e942c1`,
  2026 outdoor both missing 154 / 272 = 0.5662

Protected hashes were identical before and after the JSON run:

- `reports/baseline_components.parquet`:
  `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`
- `reports/pbp_closed_hashes.json`:
  `97dccbb22245ebc61403317cc1d5b2a90ac979a5631e894a4cf07476c06af3f2`

## 1. Why 2026 outdoor weather is missing

**#50** measured 154 / 272 = 56.6% on the 2026-12-17 drop. This drop, five days
later, measures 153 / 272 = 56.25%. The historical pool is unchanged:
178 / 3028 = 5.878% in 2015-2025.

The 2026 gap is not "unplayed weeks only".

| slice | n | played | outdoor | outdoor observed | outdoor both missing |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026 weeks 1-4 | 64 | 64 | 45 | 44 | 1 |
| 2026 weeks 5-15 | 160 | 160 | 112 | 0 | 112 |
| 2026 weeks 16-18 | 48 | 0 | 40 | 0 | 40 |
| 2026 all | 272 | 224 | 197 | 44 | 153 |
| 2026 played | 224 | 224 | 157 | 44 | 113 |
| 2026 unplayed | 48 | 0 | 40 | 0 | 40 |

Of the 153 missing outdoor rows, 113 are already played. Weeks 5-15 contribute
112 of those played gaps. Week 3 still has one played outdoor miss:
`2026_03_HOU_IND` (`roof = open`). Unplayed weeks 16-18 contribute the other 40.
Zero unplayed 2026 outdoor games have a raw reading.

Closed seasons are almost fully filled, with two residual holes that are also
played games: 2022 has 91 / 284 = 32.04% missing, concentrated in weeks 1-8;
2023 has 41 / 285 = 14.39%. Every 2015-2025 outdoor miss is a played game.

2026 also has 9 rows with missing `roof`, all unplayed, all in indoor stadiums
(Lucas Oil, Mercedes-Benz, AT&T, State Farm, Reliant). `_roof_dome`
(`features/build.py:35`) treats a missing roof as outdoor, so those 9 rows
receive the 58 F / 7 mph fill.

Partial missingness (temp missing XOR wind missing) is 0 on this drop.

### Season table

| season | n | played | outdoor missing | rate | outdoor observed | roof missing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2015 | 267 | 267 | 4 | 0.0150 | 201 | 0 |
| 2016 | 267 | 267 | 2 | 0.0075 | 198 | 0 |
| 2017 | 267 | 267 | 5 | 0.0187 | 200 | 0 |
| 2018 | 267 | 267 | 5 | 0.0187 | 197 | 0 |
| 2019 | 267 | 267 | 10 | 0.0375 | 196 | 0 |
| 2020 | 269 | 269 | 0 | 0.0000 | 176 | 0 |
| 2021 | 285 | 285 | 11 | 0.0386 | 191 | 0 |
| 2022 | 284 | 284 | 91 | 0.3204 | 107 | 0 |
| 2023 | 285 | 285 | 41 | 0.1439 | 158 | 0 |
| 2024 | 285 | 285 | 5 | 0.0175 | 182 | 0 |
| 2025 | 285 | 285 | 4 | 0.0140 | 189 | 0 |
| 2026 | 272 | 224 | 153 | 0.5625 | 44 | 9 |

2015-2025 pooled: n=3028, outdoor missing 178 (0.0588), outdoor observed 1995.

### 2026 week table

| week | status | n | played | outdoor missing | outdoor observed | roof missing |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | completed | 16 | 16 | 0 | 9 | 0 |
| 2 | completed | 16 | 16 | 0 | 10 | 0 |
| 3 | completed | 16 | 16 | 1 | 13 | 0 |
| 4 | completed | 16 | 16 | 0 | 12 | 0 |
| 5 | completed | 15 | 15 | 10 | 0 | 0 |
| 6 | completed | 14 | 14 | 11 | 0 | 0 |
| 7 | completed | 14 | 14 | 8 | 0 | 0 |
| 8 | completed | 14 | 14 | 11 | 0 | 0 |
| 9 | completed | 15 | 15 | 11 | 0 | 0 |
| 10 | completed | 14 | 14 | 8 | 0 | 0 |
| 11 | completed | 13 | 13 | 10 | 0 | 0 |
| 12 | completed | 16 | 16 | 9 | 0 | 0 |
| 13 | completed | 14 | 14 | 10 | 0 | 0 |
| 14 | completed | 15 | 15 | 13 | 0 | 0 |
| 15 | completed | 16 | 16 | 11 | 0 | 0 |
| 16 | unplayed | 16 | 0 | 12 | 0 | 3 |
| 17 | unplayed | 16 | 0 | 15 | 0 | 3 |
| 18 | unplayed | 16 | 0 | 13 | 0 | 3 |

The fill pattern matches a delayed post-game backfill: early 2026 weeks now
carry readings, later completed weeks do not yet, and future weeks never do.

## 2. Temporal validity

nflverse `DATASETS.md` (games table) says `temp` is "The temperature at the
stadium (for `outdoors` and `open` only)" and `wind` is "The speed of the wind
in miles/hour (for `outdoors` and `open` only)". The nflverse schedule
dictionary attributes both fields to Pro-Football-Reference. Neither source
stores a forecast flag or an observation timestamp.

Pro-Football-Reference, on https://www.pro-football-reference.com/about/weather.htm,
says that since 1999 "the weather conditions listed in the boxscores are the
official NFL game weather conditions" taken from gamebooks "at the start of
each game". A kickoff gamebook reading was not available on Tuesday.

This drop supports that reading:

- 0 of 48 unplayed 2026 games have outdoor `temp`/`wind`.
- 44 of 44 observed 2026 outdoor readings sit in completed weeks 1-4.
- Weeks 5-15 are completed and still empty, so the backfill is delayed, not
  posted before kickoff.
- All 24 committed 2026 snapshot files (360 game rows, weeks 11-16) have
  `weather_known` false on every outdoor row. Live inference never saw a
  schedule reading for those published weeks.

Historical 2015-2025 training therefore uses realized, post-game schedule
weather (or the 58/7 fill where the backfill never arrived). That is lookahead
relative to Tuesday live inference. The schedules table itself does not prove
the clock time of each historical reading; the PFR gamebook statement plus the
2026 availability pattern are the evidence used here.

## 3. Train/serve consistency

`predict.py` and `baseline.py` share one fill. Both call `P.make_features()`
(`predict.py:121`, `baseline.py:74`, `pipeline.py:22`), which loads
`data/raw/schedules.parquet` and runs `build_features`.

- `features/build.py:170` sets dome/closed to 70 F and outdoor missing temp to 58 F.
- `features/build.py:171` sets dome/closed wind to 0 mph and outdoor missing wind to 7 mph.
- `features/build.py:173` sets `weather_known` only when raw temp and raw wind
  are both present. `weather_known` is not a LightGBM input.
- `feature_columns(False)` includes `dome`, `temp`, `wind`
  (`features/build.py:256-258`). `feature_columns(True)` keeps those three and
  adds market columns.
- Walk-forward LightGBM uses those columns in `pipeline.py:85-95`. Live
  inference uses the same model-only columns in `predict.py:134-136`.
- `predict.py:316-317` and `predict.py:487-489` store published temp/wind as
  null when `weather_known` is 0, while LightGBM still received 58 / 7.
- `predict.py` does not read `pit/`.

On this drop LightGBM would be served 58 F / 7 mph on 153 of 272 games in 2026
(the 153 outdoor misses, including the 9 missing-roof rows). Historical
training saw observed outdoor weather on 1995 / 2173 outdoor games.

Published 2026 snapshots: 24 files, 360 game rows, dome 77, outdoor
`weather_known` true 0, outdoor unknown 283.

### PIT Open-Meteo captures

`pit/2026` holds 90 weather records, 46 games, weeks 14-16, all
`observation_type = forecast`, source `open-meteo:forecast`. Latest capture per
game: 30 played, 16 unplayed, schedule `temp` present on 0 of 46. Outdoor by
schedule roof: 35 games. Mean latest outdoor forecast: 50.70 F and 7.54 mph.
Mean absolute gap versus the served defaults: 11.03 F and 3.45 mph. Those
forecasts existed before kickoff and were not model inputs.

This run did not recompute LightGBM gain, TreeSHAP, or the **#50**
delete-and-measure. That earlier MODEL_ONLY ablation, n=2133, reported Arm S
(serve 2026 defaults) delta log loss -0.0001 with 95% CI [-0.0004, +0.0001],
and Arm D (drop `temp` and `wind`) +0.0002 with 95% CI [-0.0003, +0.0008].
Those intervals cross zero. They measure historical served-default and
drop-weather counterfactuals. They do not make the train/serve skew disappear.

## Risk

There is a real train/serve skew: historical LightGBM sees backfilled
game-time weather; live 2026 LightGBM sees imputed 58 F / 7 mph whenever
nflverse has not yet filled the row. There is also lookahead in the historical
baseline relative to Tuesday inference, because the training weather is a
post-game (or kickoff gamebook) field. The measured log-loss impact in **#50**
was small and not distinguishable from noise at n=2133. The operational fact
remains: 2026 outdoor missingness is 56.25% on this drop, and 113 of those
missing rows are already played.

## Next step

Keep `P3.4` parked. Do not wire PIT weather into `predict.py` from this audit.
The next authorized weather action, if Jesús wants one, is a later production
decision between (a) dropping `temp` and `wind` from LightGBM and keeping
`dome`, or (b) training on the same 58/7 fill that live inference uses. Either
choice needs its own pre-registered baseline gate. Until then, treat historical
`temp`/`wind` as post-game fields, not as Tuesday forecasts.

## What this does not say

This report does not estimate a point-in-time weather model. It does not
authorize `ensemblitz update` outputs to be committed. It does not change
frozen picks.
