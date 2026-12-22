# Prediction contract v1

This is the canonical definition of what ensemblitz publishes in `predictions/`. The machine-readable source of truth is [`schemas/predictions.v1.schema.json`](../schemas/predictions.v1.schema.json). [`src/ensemblitz/contract.py`](../src/ensemblitz/contract.py) validates against it and adds the rules a schema cannot express. If this document and the schema disagree, the schema wins and this document is fixed.

Status: **defined in PR 1a, written and read by the pipeline since PR 1b.** Legacy v0 files stay on disk unchanged and are read through `contract_io.load_week`.

## 1. One file, one snapshot

A v1 document is one prediction run for one `(season, week)`. Top level:

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `"1"` | Contract version. Files without it are v0 (see §7). |
| `model_version` | semver string | Version of the model and simulator code. It must be bumped by any change to features, models, ensemble or simulator. |
| `git_sha` | 40 hex | Commit the run executed. |
| `reproducible` | bool | `true` only for production runs from a clean working tree (see §2). |
| `generated_at_utc` | UTC `Z` | When this snapshot was produced. |
| `data_cutoff_utc` | UTC `Z` | Latest moment covered by the input data (the time of `ensemblitz update`). It is never later than `generated_at_utc`. |
| `data_snapshot` | `{path: sha256}` | SHA-256 of every input parquet under `data/raw/`, keyed by repo-relative POSIX path. |
| `season`, `week` | int | The week predicted. Not repeated inside games: `game_id` encodes them and the validator checks it. |
| `ensemble_weights` | object | Stack weights of the run (`with_market`, `no_market`), as the pipeline already writes them. |
| `games` | list | One record per game (see §4). |

## 2. Provenance and reproducibility

- `contract.provenance(root, production=True)` reads `git rev-parse HEAD` and **requires a clean working tree**: no modified, staged or untracked files. Ignored files such as `data/` and `.venv` do not count. If the tree is dirty it raises `DirtyTreeError`, so a published artifact cannot claim a SHA that does not describe the code that ran.
- Any run outside production (a local run, a test, an experiment) gets `reproducible: false`, even from a clean tree. A development artifact is therefore always flagged and can never pass for a published one.
- `contract.data_snapshot()` hashes `data/raw/*.parquet` (SHA-256, sorted by path). Together with `git_sha` and `uv.lock`, it pins code, environment and data.

## 3. Conventions

### Numbers

- **Margin:** every margin in data is **home points minus away points**. This covers `headline.distribution.margin_home`, `ensemble.margin_home` and `market[].margin_home`.
  - nflverse `spread_line` already uses this sign (positive = home favoured).
  - The Odds API spread `point` is the opposite (negative = home favoured) and is converted with `contract.odds_api_margin_home(point) = -point`.
- **Probability:** every probability is the **home team's** chance of winning, in `[0, 1]`. No `NaN`; a missing value is `null` where the schema allows it.
- **Expected points:** the headline stores `home_points` and `away_points`. Margin and total are derived (`contract.margin_home`, `contract.total`) and never stored a second time. This follows the existing rule that margin and total come from the printed expected points.
- **Pick:** the pick is derived: the home team when `headline.home_win_prob >= 0.5` (`contract.pick`).
- **80% range:** `[q10, q90]` of `n_sims` simulations with a fixed `seed`. The lowest 10% and highest 10% of outcomes fall outside.
- **Example score:** `example_score` is **illustrative**: one plausible score near the expected points, never a forecast of the exact result. Its `prob` is stored so the site can say how unlikely any single score is.

### Display rules (shipped in PR 3, GitHub #12; the data never changes for display)

- One notation for a single margin: the favourite and the points it gives, for example `HOU −8.7`.
- A margin range is written **from the same team's perspective** as the number next to it: "HOU by 8.7, 80% range from −10 to +27 for HOU". A home-minus-away range never sits next to a favourite-minus label (audit finding C4).
- Time: data is always UTC. The Spanish site shows **Europe/Madrid**. The English site shows **America/New_York (ET)** (`contract.DISPLAY_TZ`). That split is what PR 3 shipped.

### Market naming

- Each market figure is a `market[]` quote with an explicit `source`:
  - `nflverse_line`: spread, total and moneylines in the nflverse schedule read for the prediction run. The home moneyline is de-vigged against the away moneyline when both exist; otherwise the home-perspective `spread_line` is converted to a probability. In nflverse, `spread_line > 0` means the home team is favoured.
  - `odds_api_consensus`: aggregate head-to-head probability from The Odds API, with `n_books`. The stored Shin value is the unweighted arithmetic mean of the per-operator Shin no-vig probabilities, not a pooled Shin calculation. For this source, `margin_home` and `total_line` are null; only the aggregate probability and operator count are retained.
- `captured_at_utc` records when the quote was read into the snapshot. For The Odds API this is the cache's `fetched_at`; for nflverse it is the prediction-run read time, not an independently verified source-side quote timestamp. `data_cutoff_utc` is the latest observed time covered by the input data. `is_closing` is `true` only for a verified closing line. A line saved with a pre-game prediction is **not** "closing", and the site must not call it that (audit finding C7).
- One quote per source per game. The site shows one market figure per page, and its source is named (audit finding C5).
- Individual operator prices, operator names, best prices and expected value are not part of the contract (see AGENTS.md, Odds data governance).

### Headline and ensemble

- `headline` is the published number: the model on its own (Elo, Kalman and LightGBM stacked), with no market input.
- `ensemble` is a reference only: the model blended with the market. When a market line exists, its margin is anchored on the spread. In 2026 weeks 11 and 12 the fitted margin weights were `[1, 0, 0, 0, 0]`, so `ensemble.margin_home` equals the nflverse spread exactly (audit finding C1). It must never be presented as a model output.
- `components` holds the home win probability of each fitted model (`elo`, `kf`, `lgbm`, `lgbm_mkt`). The market is not a component in the contract; it lives in `market[]`.
- `news_adjustment.applies_to` records which block news moved. The current writer adjusts only the market-anchored ensemble probability and margin; the model-only headline remains unchanged. The backtest does not evaluate news adjustments because no historical point-in-time news archive is part of its scoring inputs.

## 4. Game record

Required fields:
- `game_id` (`SSSS_WW_AWAY_HOME`), `home_team`, `away_team`, `kickoff_utc` and `generated_at_utc`. `generated_at_utc` is per game because a game frozen at kickoff keeps the time of the run that saved it.
- `headline`: `home_win_prob`, `home_points`, `away_points`, `distribution`, `example_score`.
  - `distribution` holds `n_sims`, `seed`, `p_home`, the four ranges and an optional `histogram` that PR 1b fills so the site stops re-simulating (finding C8).
- `ensemble`, `components`, `market[]`.
- `context`: rest days, QB change, dome, weather. Units are in the names: `temp_f`, `wind_mph`.
- `absences`: context only, not part of any number.
- `news_adjustment`.

Unknown fields are rejected (`additionalProperties: false`), so a new field means a schema change, reviewed in a PR.

## 5. Validation

```python
from ensemblitz import contract

errors = contract.validate_week(doc)  # [] when valid
```

- Validation runs the JSON Schema subset in `contract.py`: `type`, `required`, `properties`, `patternProperties`, `additionalProperties`, `enum`, `const`, `pattern`, `minimum`/`maximum`, `items`, `anyOf` and local `$ref`. No new dependency.
- It then adds semantic checks:
  - unique `game_id`, consistent with `season`, `week` and the teams;
  - no game generated after its snapshot;
  - `q10 <= q90`;
  - one market quote per source;
  - `data_cutoff_utc <= generated_at_utc`.
  - `data_cutoff_utc` is the latest observed time in the input data, not the clock of `ensemblitz update`.
- `tests/test_contract.py` maps the real 2026 week 12 output (16 games, with its Odds API consensus) into v1 and validates it. This proves the schema describes what the pipeline actually produces.

## 6. Mapping from v0 (2026 weeks 11 and 12)

| v0 field | v1 field | Note |
|---|---|---|
| (absent) | `schema_version`, `git_sha`, `reproducible`, `data_cutoff_utc`, `data_snapshot` | New provenance |
| `generated_at` (file and game) | `generated_at_utc` | Renamed: always UTC |
| `model_version` (file and game) | `model_version` (file only) | Not repeated per game |
| `season`, `week` in each game | only at file level | Encoded in `game_id` |
| `home_win_prob.{elo,kf,lgbm,lgbm_mkt}` | `components.*` | |
| `home_win_prob.market` and `market.{spread_line,total_line,*_moneyline}` | `market[]` with `source: nflverse_line` | Sign unchanged (home minus away) |
| `reports/odds/...consensus_home_prob_shin`, `book_spread_home`, `book_total`, `n_books` | `market[]` with `source: odds_api_consensus` | `book_spread_home` negated |
| `home_win_prob.ensemble`, `predicted_margin`, `predicted_total` | `ensemble.*` | |
| `home_win_prob.ensemble_model_only`, `model_only.home_win_prob` | `headline.home_win_prob` | Was stored twice |
| `model_only.{home_points,away_points}` | `headline.{home_points,away_points}` | |
| `model_only.margin`, `model_only.total`, `model_only_margin` | derived | Was stored three times |
| `model_only.sim.*_q10/_q90`, `p_home` | `headline.distribution` | Ranges as `[q10, q90]` |
| `model_only.example_score` | `headline.example_score` | Illustrative |
| `pick`, `ensemble_pick`, `headline: "model_only"` | derived / dropped | Pick derived from the headline probability |
| `sim` (ensemble), `most_likely_score` (ensemble, with `raw_mode`) | dropped | Never shown since web v2; still in the v0 files in git |
| `news_adjustment.{prob_home_before,margin_before}` | `news_adjustment.{home_win_prob_before,margin_home_before}` | The "after" values are the `ensemble` block |
| `context.{home_rest,away_rest,temp,wind}` | `context.{home_rest_days,away_rest_days,temp_f,wind_mph}` | Units in the name. 0/1 flags become booleans |

`contract.detect_version(doc)` returns `"0"` for the legacy files and `"1"` for v1, and raises on anything else. `contract_io.load_week(path)` maps both to the v1 model without rewriting the file.

## 7. Ledger, integrity and the reader (PR 1b)

The procedure is in [`LEDGER.md`](LEDGER.md). In short:

1. **Ledger.** Every run writes a new, never-overwritten snapshot under `predictions/<season>/week<WW>/` with a colon-free UTC filename (see `LEDGER.md`). Re-doing a week requires `--force`. While any game still has `kickoff_utc` in the future, a new snapshot may be written. Each game already at or past kickoff keeps the v1 form of its latest pre-kickoff record. A v0 record is mapped with `contract_io.game_from_v0`; the historical file stays v0 on disk. No option, including `--force`, writes a snapshot once every game in the week is at or past kickoff. Historical corrections follow the rectification procedure in `LEDGER.md`.
2. **Historical snapshots.** The five versions of `predictions/2026/week12.json` from commits `22f65ff`, `081affe`, `475a36a`, `ae9f088` and `7690ac8` are stored byte for byte under `predictions/2026/week12/`. Week 11 is stored the same way from its own commits. They stay v0 on disk and are read through the v0 reader. The original `week11.json` and `week12.json` are not rewritten.
3. **Manifest.** `predictions/MANIFEST.json` stores **only the SHA-256 of each artifact** (path → hash). There is **no `first_commit` field and no self-hash**. Publication time is proven by git history: `scripts/verify_integrity.py` finds the first commit that contained those bytes (by blob) and checks that its committer time is before kickoff.
4. **Integrity check.** `verify_integrity.py` recomputes every hash, fails on a modified, deleted or substituted artifact, and validates v1 files with `contract.validate_week`. It runs in `ci.yml` and in `weekly.yml` before the commit. Adding a new week only extends the manifest.
5. **Reader.** `contract_io.load_week(path)` returns the v1 model for v0 and v1 files. `grade.py` and `site/build.py` read only through it. The site does not call the simulator: printed ranges come from the stored quantiles, and charts come from `headline.distribution.histogram` when it is present (v0 files have no histogram, so those game pages have no chart).
6. **Writer.** `predict.py` writes v1 with `contract.provenance(production=True)` in the weekly workflow and `production=False` locally, plus `contract.data_snapshot()` and `contract.data_cutoff_utc()`.
7. **Odds.** The weekly job fetches The Odds API *before* `predict`, so the consensus line is frozen in `market[]` with the snapshot. The comparison report is written afterwards from the cache, without a second API call.


## Optional `outcome_bands` (margin bands)

Optional on each v1 game since GitHub #24 (`ee87af3`). The schema declares the object, so a present value is validated, and a snapshot that omits the key stays valid. Legacy v0 files have no `outcome_bands`. The writer (`predict.py`) fills it from the same headline score draws as `headline.distribution` (`n_sims` and that distribution's `seed`, 2026 in the current simulator call). It is the same simulation, counted into bands. It is not a second model and it does not change `headline.home_win_prob`.

New snapshots, since GitHub #25 (`c5fea6a`), use eleven bands of integer home margin (home points minus away points). A tie, margin 0, is its own band, including a game that is still tied after overtime. Canonical order:

| id | Home margin |
|---|---|
| `away_22p` | −22 or lower |
| `away_15_21` | −21 to −15 |
| `away_8_14` | −14 to −8 |
| `away_4_7` | −7 to −4 |
| `away_1_3` | −3 to −1 |
| `tie` | 0, including a game still tied after overtime |
| `home_1_3` | +1 to +3 |
| `home_4_7` | +4 to +7 |
| `home_8_14` | +8 to +14 |
| `home_15_21` | +15 to +21 |
| `home_22p` | +22 or higher |

Each band stores `prob` rounded to 4 decimals (count of draws in the band, divided by `n_sims`). Rounding can move the probabilities off an exact sum of 1. `contract.py` accepts a sum within 0.01 of 1. `top3` is the three ids with the highest rounded probability, ties broken by the canonical order of the set on the record. Grading records `outcome_band` and `outcome_band_rank` (`1`, `2`, `3`, or `outside top 3`) only when the frozen pick carried the field. Those two grade fields are not part of the prediction document.

Snapshots already written with the seven-band set from GitHub #24 stay valid. Validation (`CANONICAL_SETS` in `outcome_bands.py`) and grading use the ids stored on that record, and a later reader does not recut those probabilities onto the eleven-band set:

| id | Home margin |
|---|---|
| `away_15` | −15 or lower |
| `away_8_14` | −14 to −8 |
| `away_1_7` | −7 to −1 |
| `tie` | 0 |
| `home_1_7` | +1 to +7 |
| `home_8_14` | +8 to +14 |
| `home_15` | +15 or higher |

## Optional `explanation` block (PR 5)

New v1 snapshots include an optional `explanation` object on each game. Existing v1 snapshots without `explanation` and legacy v0 snapshots remain valid (backward compatibility with existing snapshots; older consumers expecting strict unknown-key rejection should upgrade). The site formats `explanation` without recomputing attributions, rankings or injury values.

Each diagnostic layer is kept mathematically separate:

- **`stack`:** exact `model_only` stack aggregation over `["elo", "kf", "lgbm"]`. Win probability is `expit(sum_c w_c * logit(p_c) + prob_bias)` and margin is `sum_c mw_c * margin_c` (NNLS blend).
- **`lgbm_shap`:** exact LightGBM C++ TreeSHAP contributions (`pred_contrib=True`) grouped into 6 semantic buckets (`pass_game`, `rush_game`, `efficiency`, `qb`, `team_strength`, `situational`) such that `base_margin + sum(groups) == pred_margin`. Applies to the LightGBM component only, never the full stack.
- **`kalman`:** exact state-space margin decomposition `hfa + (home_off + away_def_allowed) - (away_off + home_def_allowed) == margin` (Kalman component only).
- **`elo`:** exact Elo margin decomposition `team_margin + hfa_margin == margin`, where `team_margin = (home_rating - away_rating) / 25.0` (Elo component only).
- **`matchups`:** four descriptive pre-game unit-vs-unit comparisons (`home_pass`, `away_pass`, `home_rush`, `away_rush`) computed from `features/build.py` opponent-adjusted EPA per play (`off_epa`, higher is better offense) and opponent-adjusted EPA allowed per play (`def_epa_allowed`, lower is better defense, higher is worse defense). Each game batch updates `off[u]` with `obs - opponent_pre_def[u]` and `dfn[u]` with `obs - opponent_pre_off[u]` under exponential decay (`decay=0.92`, prior shrinkage `150` pass plays / `100` rush plays, preseason retention `0.55`). Ranks `1..32` are computed strictly before each week batch with deterministic alphabetical tie-breaking; early-season weeks carry strong shrinkage towards zero. The descriptive indicator `combined_epa = off_epa + def_epa_allowed` is positive when the matchup tilts toward the offense and negative when it tilts toward the defense; it is a descriptive comparison only, not a causal effect or predicted margin contribution.
- **`qb_matchup`:** pre-game decayed QB EPA per dropback (`qb_rate`, `decay=0.97`, prior `200` dropbacks, preseason retention `0.80`; not opponent-adjusted), decayed dropback volume and starter-change flags. No player names are invented when absent from the source schedule.
- **`injury_context`:** serialized contextual injury diagnostics from `impact.py` (`source: "nflverse_injuries"`, `cutoff_utc`, `included_in_model: false`, `home`, `away`). Contextual only and never included in probabilities.


## Point-in-Time Capture Contract (pit.v1)

Additive and independent of the prediction contract above. It never modifies `predictions/`, `predictions/MANIFEST.json` or `schemas/predictions.v1.schema.json`. Nothing in `predict.py`, `models/` or the frozen snapshots reads it. The static site reads committed `pit/` JSONL locally, with zero network calls, and only to format display-only capture context on game pages for `starting_qb` and `weather`. Those captures do not enter prediction computation or model fitting. Purpose: archive what was publicly known before kickoff (injury and practice reports, projected starting quarterbacks, weather) with the time it was captured, so later work can use only information that existed at that time. The capture runs as `ensemblitz pit-capture`. Wiring it into `.github/workflows/weekly.yml` is a separate change.

### Paths and retention

| What | Exact path | In Git |
|---|---|---|
| Schema | `schemas/pit_capture.v1.schema.json` | yes |
| Normalized output | `pit/` (`pit/.gitkeep` keeps the directory) | yes, append-only, compact deterministic files |
| Raw upstream artifacts | `data/pit_raw/` | no, excluded by `/data/` in `.gitignore` |
| CI raw artifact retention | `retention-days: 90` on `actions/upload-artifact`, with `if-no-files-found: ignore` and `continue-on-error: true` | not applicable |

Normalized files are `pit/<season>/week<WW>/<record_type>/<UTC stamp>.jsonl`, one JSON record per line with sorted keys and compact separators, for example `pit/2026/week14/weather/20261208T220000Z.jsonl`. Raw artifacts are `data/pit_raw/<season>/week<WW>/<sha256>.json`, named by the SHA-256 of their own bytes. A record points to its raw artifact through `raw_sha256`. Raw dumps are never staged or committed.

### Scope: forward only

Capture starts at 2026 week 14. `season >= 2026`, and `week >= 14` when `season == 2026`; later seasons start at week 1. There is no 2018 to 2025 backfill and no reconstruction of weeks 1 to 13: the sources do not publish original timestamps, so any such record would carry an invented time. The schema rejects earlier weeks, the CLI exits 2 for an explicit earlier `--season`/`--week`, and an inferred week before 2026 week 14 is a no-op that exits 0.

### Envelope (all records)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `"pit.v1"` | Constant. |
| `record_type` | `"injury"`, `"starting_qb"`, `"weather"` | Selects the payload. |
| `source` | non-empty string | Upstream feed: `nflverse:injuries`, `nflverse:depth_charts`, `open-meteo:forecast`. |
| `published_at_utc` | UTC `Z` string or `null` | When the source says it published the information. `null` when the source gives no original timestamp. It is never replaced by `captured_at_utc`. |
| `captured_at_utc` | UTC `Z` string | When this repository retrieved it. |
| `season`, `week` | int | As above. |
| `game_id` | nflverse game id | For example `2026_14_BUF_KC`. |
| `kickoff_utc` | UTC `Z` string | Kickoff from the nflverse schedule (`gameday` and `gametime`, US Eastern, converted to UTC). |
| `cutoff_utc` | UTC `Z` string | The pre-kickoff cutoff applied. Currently equal to `kickoff_utc`. |
| `raw_sha256` | 64 lowercase hex | SHA-256 of the raw artifact in `data/pit_raw/`. |
| `payload` | object | Typed by `record_type`, `additionalProperties: false`. |

There is no `team` in the envelope. The schema discriminates by `oneOf` on `record_type`, so mixing fields across types is rejected.

### Payloads

`injury` (one record per player row of the nflverse report with a report or practice status):

| Field | Type |
|---|---|
| `team` | required team abbreviation, never null |
| `gsis_id` | nflverse player id (`NN-NNNNNNN`) or `null` |
| `player_or_unit` | required string |
| `position` | required string (`QB`, `LT`, `CB`, `WR`, ...) |
| `injury_status` | `out`, `doubtful`, `questionable`, `ir`, `inactive` or `null`. The nflverse report status maps `Out`, `Doubtful`, `Questionable`; `ir` and `inactive` are accepted by the schema and not emitted from nflverse. |
| `practice_status` | `DNP`, `LP`, `FP` or `null` (Did Not, Limited, Full Participation in Practice) |
| `depth_chart_order` | integer `>= 1` or `null`, the lowest depth rank of that player in the latest depth chart at or before capture, outside special teams |

`starting_qb` (quarterbacks of the latest depth chart per team at or before capture):

| Field | Type |
|---|---|
| `team` | required team abbreviation, never null |
| `gsis_id` | nflverse player id or `null` |
| `player_or_unit` | required string |
| `position` | `"QB"` |
| `starter_status` | `confirmed`, `projected`, `unknown`. Rank 1 is `projected`, other ranks are `unknown`. `confirmed` is reserved: no keyless source confirms a starter before kickoff, so it is never emitted. |
| `depth_chart_order` | integer `>= 1` or `null` |

`weather` (game and venue scoped, one record per game, **no `team` field**):

| Field | Type |
|---|---|
| `stadium_or_location` | required string (schedule stadium name) |
| `observation_type` | `forecast` or `observation` (only `forecast` is emitted) |
| `valid_at_utc` | UTC `Z` string or `null`: the forecast hour nearest kickoff |
| `fields` | `temperature`, `wind_speed`, `wind_gusts`, `precipitation_probability`, `precipitation` (number or `null`), `roof`, `surface` (string or `null`, from the nflverse schedule) |
| `units` | `{"temperature": "F", "wind_speed": "mph", "wind_gusts": "mph", "precipitation_probability": "%", "precipitation": "mm"}` |

A missing hourly value stays `null`, never `0`.

### Sources, licensing and cadence

No API key and no GitHub Actions secret. The Odds API is never called by this package.

| Source | Data | Licence and terms | Cadence | `published_at_utc` |
|---|---|---|---|---|
| nflverse via `nflreadpy` (`load_schedules`, `load_injuries`, `load_depth_charts`) | Kickoff and venue, injury and practice reports, depth charts | nflverse data, CC BY 4.0 per the nflverse data repository; credit nflverse | Injury reports follow the official NFL reports (Wednesday to Friday, plus game-day status); depth charts when the upstream refresh lands | `null` for both injuries (no per-row original time) and `starting_qb` (depth chart `dt` is an upstream snapshot timestamp, preserved in the raw artifact, not a verified publication time; only snapshots with `dt` at or before `captured_at_utc` are used) |
| Open-Meteo forecast API (`https://api.open-meteo.com/v1/forecast`) | Hourly temperature, wind, gusts, precipitation probability and amount at the stadium coordinates (`data/stadiums.py`) | Free for non-commercial use under CC BY 4.0, which requires attribution to Open-Meteo. Limits on the free tier: 10,000 calls per day, 5,000 per hour, 600 per minute. Terms: https://open-meteo.com/en/terms (read 2026-12-03) | One call per game that has not kicked off and is within 15 days. A weekly run makes at most 16 calls per capture | `null` (the response carries no model-run time) |

Any public page that displays Open-Meteo values must credit Open-Meteo (https://open-meteo.com) and nflverse. This project is non-commercial. If that changes, the Open-Meteo tier must change first.

### Pre-kickoff cutoff policy

- A game is captured only while `captured_at_utc` is strictly before `kickoff_utc`. Games at or past kickoff are skipped and logged.
- The validator rejects any record with `captured_at_utc` after `cutoff_utc` or `kickoff_utc`, `cutoff_utc` after `kickoff_utc`, or `published_at_utc` after `captured_at_utc`. A record that fails validation is never written.
- Depth chart rows with a `dt` after the capture time are ignored.

### Append-only storage and duplicate suppression

- A run writes at most one new file per record type, named by `captured_at_utc` (colon-free UTC). Existing files are never opened for writing; a name collision fails.
- Per game, the new records are compared with the latest stored records of that game, ignoring `captured_at_utc` and `raw_sha256`. Equal content writes nothing: unchanged upstream data adds no file under `pit/` and no raw artifact. Only games whose content changed are written.
- Raw artifacts are written only for records that are written, content-addressed, and an existing file is left as is.
- Injury and depth chart raw artifacts are the canonical JSON of the fetched rows of the game's two teams, all columns as received (for `starting_qb`, the full pre-cutoff depth chart snapshot of both teams before filtering to `QB`). The weather raw artifact is the Open-Meteo response body byte for byte.
- **Empty-snapshot semantics:** PIT files are append-only positive capture snapshots, not full medical-clearance lists. When a capture yields zero normalized records for a game (e.g. no rows with a recognized injury/practice status or no depth chart snapshot yet), nothing is written for that game and the absence of a new file does **not** mean a previously listed player is healthy or active. Before any downstream consumer treats the latest stored file as current live state, absence-handling rules or an explicit empty-snapshot tombstone must be defined.

### Fail-soft

`ensemblitz pit-capture [--season S] [--week W] [--out DIR] [--raw-dir DIR] [--fail-soft]`. Without `--season` and `--week` it takes the current season and the first week with a game still before kickoff.

- Any upstream fetch, network, timeout or parse error is isolated to its source (`schedule`, `depth_charts`, `injury`, `starting_qb`, `weather`). Nothing is written for the failed source, so no partial output reaches `pit/` (weather is all or nothing per run). The other sources still run.
- With `--fail-soft` the upstream error is printed as `WARNING pit: <source> failed, nothing written for it: <reason>` and the command exits 0 (local storage write errors still raise). Without it, the same run exits 1.
- A forward-only violation is a usage error: exit 2 in both modes.
- The command is standalone. A failure in it never affects the weekly predictions, which do not depend on it.

### Repo-size guardrails

- Normalized records only; raw dumps stay out of Git.
- A capture file larger than 2 MiB is refused (`MAX_FILE_BYTES`).
- Measured on 2026 week 14 (15 games, dry run, 3 Dec 2026): `starting_qb` 47 KB and `weather` 11 KB per capture. Injury reports of 2025 week 10 had 320 rows with a status, about 0.14 MB per full capture. Duplicate suppression means a repeat run with no new information adds nothing.

## Display-only Matchup Card v2

Additive, display-only historical context rendered on `game.html` by `src/ensemblitz/site/matchup_v2.py` and `src/ensemblitz/site/build.py`. It is independent of `predictions.v1` and `pit.v1`.

### Source and CC BY 4.0 attribution

- **Upstream source:** nflverse regular-season play-by-play (`https://github.com/nflverse`), licensed under **CC BY 4.0** (`https://creativecommons.org/licenses/by/4.0/`).
- **Transformation notice:** every game page that renders Matchup Card v2 carries visible attribution linking both nflverse and CC BY 4.0 and stating the transformation applied (nflverse play-by-play data aggregated by team and week to compute descriptive historical rates).
- **Excluded CC BY-SA families:** `true pressure`, `man/zone`, `coverage shell`, and `blitz` are prohibited here and must not be added to Matchup Card v2 unless their ShareAlike licensing implications are explicitly resolved beforehand.

### Count-table file and metadata schema

`src/ensemblitz/site/matchup_v2_counts.json` is a committed, offline JSON file so `ensemblitz site` and `pytest` make zero network calls and zero calls to The Odds API:

| Top-level field | Type | Rule |
|---|---|---|
| `source`, `license`, `url`, `season_type` | string | Provenance metadata (`nflverse play-by-play`, `CC BY 4.0`, `https://github.com/nflverse`, `REG`). |
| `season` | integer | Single regular season covered by the file (e.g. `2026`). |
| `weeks` | list of integers | Strictly contiguous completed weeks `1..max_week_included` with no gaps or duplicates. |
| `max_week_included` | integer | Must equal `max(weeks)`. No row may have `week > max_week_included`. |
| `n_team_games` | integer | Must equal `len(team_games)`. |
| `team_games` | list of objects | One row per `(season, week, team)` with `game_id`, `season`, `week`, `team`, `opp`, and integer count fields `n_dropbacks`, `n_sacks`, `n_qb_hits`, `n_scrim`, `n_explosive`, `n_third`, `n_third_conv`, `n_rz_trips`, `n_rz_td`, `n_plays`, `n_neutral`. |

### Five metric families and denominators

Defense rates for a team are aggregated from opponent offensive rows (`opp == team`). All definitions match `scripts/diag_matchup_signals_audit.py`:

| Family | Metric | Numerator / denominator |
|---|---|---|
| 1. Sack / QB-hit | Sack rate, QB-hit rate | `n_sacks / n_dropbacks`, `n_qb_hits / n_dropbacks` (`qb_dropback == 1`). |
| 2. Explosive plays | Explosive-play rate | `n_explosive / n_scrim` (scrimmage pass `>= 20` yards or rush `>= 10` yards; excludes kneels, spikes, and special teams). |
| 3. Third down | Third-down conversion | `n_third_conv / n_third` (scrimmage 3rd-down plays with `third_down_converted == 1` or `third_down_failed == 1`). |
| 4. Red zone | Red-zone trip touchdown rate | `n_rz_td / n_rz_trips` (offensive drives reaching `yardline_100 <= 20` that end in a touchdown). |
| 5. Pace | Scrimmage and neutral plays per game | `n_plays / n_games` and `n_neutral / n_games` (neutral = scrimmage plays in quarters 1 to 3 with `wp` in `[0.20, 0.80]`). |

### Temporal rule, full-coverage gate, and omission

- **Strict lag:** rates for a game in `(season, game_week)` use only regular-season rows from the same `season` with `1 <= week < game_week`. Same-week and future-week rows are never read.
- **Integrity validation:** `validate_counts` rejects malformed files, inconsistent `max_week_included` or `n_team_games`, rows with `week > max_week_included` or mismatched `season`, declared week gaps, and duplicate `(season, week, team)` keys.
- **Complete-coverage omission rule:** `build_card_v2` computes `target_through_week = game_week - 1`, `actual_through_week`, and `coverage_complete` (every week `1..target_through_week` is declared in `weeks`, present in `team_games`, and `<= max_week_included`). If `game_week <= 1`, if `not coverage_complete` (such as a week gap or a future week beyond `max_week_included`), or if either team has zero prior games, Matchup Card v2 is omitted completely with zero placeholder numbers.

### Exclusion from modeling and frozen predictions

Matchup Card v2 is strictly display-only historical context. These counts and rates do **not** enter `predict.py`, `models/`, `features/build.py::feature_columns`, frozen `predictions/`, or `schemas/predictions.v1.schema.json`, and every rendered card states that exclusion plainly.

