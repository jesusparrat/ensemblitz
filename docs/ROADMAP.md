# Roadmap

Record of what is on `main`, what stays out of production, and the approved work after that. Phase labels such as PR 1a or PR7 are planning names. GitHub pull request numbers are a different sequence. This file does not change the model, the site, or any published probability.

Checked against `git log origin/main` on 2026-12-03, with `origin/main` at `79c101f`. Figures below are copied from the cited file in this repository. A figure with no file here is marked **reported**. Line citations in this revision were re-verified on that tip.

## Tip of main vs the last functional change

The last functional change on `origin/main` remains GitHub **#29** (`8f9f9f5`, 2026-11-28), `fix: restore week table layout by fixing grid-template-areas (#29)`.

`HEAD` of `origin/main` is `79c101f` (2026-12-02), an automated weekly commit: `chore: weekly predictions and results [skip ci]`. Directly under it is documentation merge **#30** (`50f94bf`, 2026-11-28), `docs: re-lock roadmap after Neon and Astra planning review`. Weekly commits refresh `predictions/` and results. They are not feature merges.

Earlier weekly commits with the same subject are `b80f41e` (2026-11-28), between **#25** and **#26**; `c62262b` (2026-11-28), directly under #25; and `3cd857e` (2026-11-28), between GitHub **#22** (`8b6f2f3`) and GitHub **#23** (`95f0ad9`).

## Merged work

Dates are the committer dates of the commits on `main`. Pull requests **#9** through **#20** are merge commits. **#22** through **#30** are squash commits on `main`. Issue **#21** is the bug **#22** closes (`Fixes #21` in `8b6f2f3`). It is not a merged pull request in this log.

| Plan label | GitHub | Commit on `main` | Date | What the commit records |
|---|---|---|---|---|
| PR 1a | [#9](https://github.com/jesusparrat/ensemblitz/pull/9) | `47b1148` | 2026-11-25 | `uv.lock`, Python 3.12, contract v1, governance in `AGENTS.md` |
| PR 1b | [#10](https://github.com/jesusparrat/ensemblitz/pull/10) | `d19d692` | 2026-11-25 | Append-only ledger, SHA-256 manifest, v0/v1 reader, writer on v1 |
| PR 2 | [#11](https://github.com/jesusparrat/ensemblitz/pull/11) | `c908c27` | 2026-11-27 | Statistical audit, stratified block bootstrap, odds governance |
| PR 3 | [#12](https://github.com/jesusparrat/ensemblitz/pull/12) | `97aa1bb` | 2026-11-27 | ET on `/en/`, margin signs, one market figure, no false "closing", 375 px tables |
| PR 4 | [#13](https://github.com/jesusparrat/ensemblitz/pull/13) | `4b2d570` | 2026-11-27 | Visual identity: typography, cool palette, full-bleed hero, CSS/SVG guards |
| PR 4.5 | [#14](https://github.com/jesusparrat/ensemblitz/pull/14) | `5b0f6ee` | 2026-11-27 | NTFS-safe ledger filenames, v1 dry-run hardening, weekly failure alert. The merge body names this PR 4.5 |
| PR 5 | [#15](https://github.com/jesusparrat/ensemblitz/pull/15) | `f9e7015` | 2026-11-27 | Separated explanations, descriptive nflverse EPA match-ups, >=10 pp signal |
| PR 5b | [#16](https://github.com/jesusparrat/ensemblitz/pull/16) | `abce1f3` | 2026-11-27 | Walk-forward calibration experiment for heavy favourites. Not wired |
| PR 6a | [#17](https://github.com/jesusparrat/ensemblitz/pull/17) | `2c6b5fc` | 2026-11-27 | Per-game immutability, grading fix, Sigstore attestations, PBP cache, Node 24 actions |
| PR 6b | [#19](https://github.com/jesusparrat/ensemblitz/pull/19) | `790f2d8` | 2026-11-27 | Verification page, favorite-team filter, copy link. Merged before #18 |
| PR 6c | [#18](https://github.com/jesusparrat/ensemblitz/pull/18) | `18161b4` | 2026-11-27 | Open Graph cards, SEO metadata, sitemap/robots, opt-in GoatCounter |
| (deploy fix, not a phase) | [#20](https://github.com/jesusparrat/ensemblitz/pull/20) | `bfbe088` | 2026-11-27 | Matplotlib moved to runtime dependencies for Pages |
| (v0 freeze mapping) | [#22](https://github.com/jesusparrat/ensemblitz/pull/22) | `8b6f2f3` | 2026-11-28 | Map frozen v0 games with `game_from_v0` before writing a v1 snapshot. Historical files stay v0 |
| (Saturday catch-up) | [#23](https://github.com/jesusparrat/ensemblitz/pull/23) | `95f0ad9` | 2026-11-28 | Saturday 08:00 UTC cron on the weekly workflow |
| (margin bands) | [#24](https://github.com/jesusparrat/ensemblitz/pull/24) | `ee87af3` | 2026-11-28 | Optional `outcome_bands` from the headline simulation: seven bands, graded and shown on the game card |
| (finer margin bands) | [#25](https://github.com/jesusparrat/ensemblitz/pull/25) | `c5fea6a` | 2026-11-28 | New snapshots use eleven bands (1-3, 4-7, 8-14, 15-21, 22+ on each side, plus a tie). Seven-band records still validate and grade on their own edges |
| P1 | [#26](https://github.com/jesusparrat/ensemblitz/pull/26) | `27149fa` | 2026-11-28 | Sync `AGENTS.md` and `docs/CONTRACT.md` with `main`, and add this roadmap |
| (shared handoff) | [#27](https://github.com/jesusparrat/ensemblitz/pull/27) | `2574fba` | 2026-11-28 | Add `docs/HANDOFF.md` as the shared state entry point for agents |
| (handoff merge-safe) | [#28](https://github.com/jesusparrat/ensemblitz/pull/28) | `6463d93` | 2026-11-28 | Make `HANDOFF.md` merge-safe; start P2 after the Tuesday week-12 grading, not the Saturday cron |
| (week table layout) | [#29](https://github.com/jesusparrat/ensemblitz/pull/29) | `8f9f9f5` | 2026-11-28 | Restore week-card layout by fixing `.game` `grid-template-areas` |
| (roadmap re-lock) | [#30](https://github.com/jesusparrat/ensemblitz/pull/30) | `50f94bf` | 2026-11-28 | Re-lock the roadmap after the 2026-11-28 Neon and Astra planning review |

There is no GitHub pull request **#21** in `git log origin/main`. The only `#21` hit is `Fixes #21` inside the **#22** commit.

## Production exclusions (measured)

Wiring rule, from `AGENTS.md`: a change is wired only when the paired 95% confidence interval of log loss against the variant without the change lies strictly below zero. A negative difference means the candidate has lower log loss than the reference. These three stay out.

| Candidate | Paired log-loss difference | 95% CI | Reference | Source in this repo | Decision |
|---|---|---|---|---|---|
| Injuries (with minus without) | −0.0028 | [−0.0056, +0.0000] | model margin without injuries | `reports/PHASE1.md`, principal row | Not wired. The interval touches zero |
| `mo_cap1` (`sum(w) <= 1`) minus `model_only` | −0.0007 | [−0.00190, +0.00052] | `model_only` | `docs/audit/pr5b-calibration-experiment.md`, 2-week block row | Not wired. The interval crosses zero. PR 5b |
| Play-by-play simulator minus model-only | +0.0130 | [+0.0046, +0.0214] | model-only on the same 2119 games | `reports/PBP_SIM.md` (10000 paired resamples, seed 202603) | Not eligible. The interval is entirely above zero |

The injuries line in `reports/PHASE1.md` is the Spanish principal comparison ("Con lesiones menos sin lesiones"): log loss −0,0028, IC 95 % [−0,0056; +0,0000]. The `mo_cap1` point estimate in that audit's summary table is printed as `[-0.0019, +0.0005]`; the 2-week sensitivity row is the unrounded interval in the table above. `reports/PBP_SIM.md` also states the simulator failed the win-prob log-loss gate (0.6465, band "below 0.6344") on the 2127-game run; the paired interval cited here is the 2119-game comparison in that same file.

## Permanent exclusions

Decided, and unchanged by later results:

- Parlays.
- A Rust rewrite.
- Ingesting news from X.
- E3 recalibration (isotonic and conformal). See the deferred section below.

## Project principle

Nothing already built is protected: site design, the prediction surface, presentation, and even model choices may change, including 180° pivots, when evidence or a clear gain in value, usability or UX justifies it.

Hard limits, unchanged:

- Frozen `predictions/` history and `predictions/MANIFEST.json` are immutable.
- Zero calls to The Odds API in development, tests, offline audits, or PIT capture work.
- Model changes are adopted only through the paired log-loss gate: the upper bound of the 95% CI of the paired log-loss difference must lie strictly below 0 (2-week block bootstrap, 10000 reps, seed 20260).
- Merges happen only on Jesús's explicit order, whether he or Grok Bot clicks merge.

Operating principles, confirmed 2026-12-03:

- The timestamped PIT odds archive and the immutable frozen `predictions/` history are the project's moat. **P2b.2** must not slip past its hard deadline of Thursday 2026-12-10 (week 14 kickoff).
- Editorial, anti-"AI slop" UI craft: pure HTML/CSS, no animated backgrounds. Cadence stays human-gated: small bounded PRs, Jesús's approval before launching an agent or merging, no extra spend, and no automated nightly audit routine.

## Approved forward plan

These items are the re-locked plan after the Neon and Astra planning reviews of 2026-11-28 and 2026-12-03. They are not commits on `main` unless the merged table above already lists them. Wave 1 (P2a, P2b.1) stays as previously locked, with the P2a token and `check_site.py` constraints below. Later phases are reordered so the public track record and season projection can land in December, in parallel with P3 research, because Cursor (site) and Antigravity (offline scripts and audit docs) touch disjoint files. `git log origin/main` has no `kf_params` provenance audit commit and no week-14 capture schema commit. The finer margin bands shipped in **#25**. The P1 documentation sync shipped in **#26**. The earlier P4 label (product proposal after weeks 13 to 18, sometimes called PR7) is replaced by the P4.1-P4.4 sequence below, with P4.2 split into P4.2a and P4.2b. GitHub **#7** remains the earlier web v2 merge (`aff600c`, 2026-11-18) and is unrelated.

### P0. Week-12 close audit (read-only)

Read the published week-12 snapshots and grades. Do not rewrite a frozen pick. Executor: Grok Bot.

Pre-close checks passed on 2026-11-28: main state, per-game freeze hashes, MANIFEST continuity from `d19d692`, Sigstore attestations, histograms, and band coverage.

**P0 closed (PASS) on 2026-12-03.** The scheduled `weekly.yml` run `46804643919` (Wednesday 2026-12-02 04:43 CET, about 20h43 late versus the Tuesday 07:00 UTC cron) ran on `50f94bf` and pushed `79c101f` to `main`.

- All 16 week-12 games are graded once: 5 Thursday/Friday games against `20261124T182645Z`, and 11 Sunday/Monday games against `20261128T124938Z` with `outcome_band_rank` (top-3 54.5%).
- Week 13 is published (`predictions/2026/week13/20261202T034349Z.json`, 14 games with bands) before kickoff. `predictions/MANIFEST.json` grew append-only from 14 to 15 entries. `verify_integrity.py` is ok against `d19d692` and `origin/main`. The Sigstore attestation is verified. The Pages deploy (`46804897629`) is green.
- Known caveat: `week11.json` was rewritten by ULP noise on 3 log-loss values; picks and hits are unchanged.

Wave 1 (`P2a`, `P2b.1`) and `P2b.2a` are unblocked.

The Saturday catch-up cron (GitHub #23) remains an independent operational check: first fire Saturday 2026-12-05 (week 13), proven not to create empty commits. It does not block Wave 1.

Visible after P0-a: graded week-12 results and verified 11-band outcomes.

### Master sequence

| Phase | Executor | Timing / dependency | Objective and hard gate | Visible on the site after this phase |
|---|---|---|---|---|
| P0 | Grok Bot | Closed (PASS) 2026-12-03; Sat 2026-12-05 catch-up cron remains an independent operational check | Week-12 grading (including 11 bands), `verify_integrity.py`, and Sigstore verify all passed on `79c101f`. Saturday cron must still produce 0 empty commits; it does not block Wave 1. | Graded week-12 results and verified 11-band outcomes. |
| P2a | Cursor | Wave 1, after P0-a, parallel with P2b.1 | Bilingual >=10 percentage-point honest warning, reading `explain.py::DISCREPANCY_10PP_HISTORY` and reusing `site/strings.py`. Extend existing `:root` tokens in `style.css` and register new contrast pairs in `scripts/check_site.py` `PAIRS`. 375 px density audit (screenshots in the PR if a headless browser is too heavy for CI). No literal `pp` on `week.html`. | Compact warning on >=10-point week cards (plain words, no literal `pp`) and a full historical disclosure block on game pages. |
| P2b.1 | Antigravity | Wave 1, after P0-a, parallel with P2a | Read-only temporal provenance audit of `models/kf_params.json` (2015-2026), `git log --follow -p` per file. Docs only (no site build). Zero Odds API calls. | Nothing (internal `docs/audit/kf-params-provenance.md` only). |
| P2b.2a | Antigravity | May start Wed 2026-12-02 in parallel with Wave 1 (disjoint files) | Additive `pit.v1` contract: `schemas/pit_capture.v1.schema.json`, `src/ensemblitz/pit/`, CLI `--fail-soft`, `pit/.gitkeep`, raw under `data/pit_raw/`, `retention-days: 90` in `docs/CONTRACT.md`. `team` by `record_type` (not on weather). Keyless sources only (nflverse + Open-Meteo). Do not touch workflows. | Nothing (offline contract and CLI; zero production coupling). |
| P2b.2b | Antigravity | After P2b.2a; both land before Thu 2026-12-10 | Isolated `pit` job in `weekly.yml` with `needs: predict` and `predict` left byte-identical. `--fail-soft`, `timeout-minutes`, `upload-artifact` with `continue-on-error: true` and `retention-days: 90`, its own `git diff --cached --quiet` guard, and fetch + rebase + push (1 retry). | Nothing on the site. Live PIT archives start from week 14. |
| P2c | Antigravity | Post-week 14, strictly after P2b.2, gated on an architecture/contract design review | Late-news pre-kickoff dual freeze (~60-75 min before kickoff). Two independent tracks (`Tuesday Early` and `Pre-kickoff`) graded by `(game_id, track)`. See constraints below. | Dual-track grades and a pre-kickoff freeze once the contract lands. |
| P4.1 | Cursor | Mid-December, parallel with P3.0b | Extend the existing history page; add a homepage proof strip. Official frozen record only. Broader pure HTML/CSS patterns (segmented controls, clean tables and bars) live here, not in P2a. | Extended history page and a compact above-the-fold proof strip on the homepage. |
| P3.0b (E2) | Antigravity | After Wave 1 and after the open component-cache diagnosis, offline, parallel with P4.1 | Unified margin distribution audit (Stern normal primary, Skellam optional). See constraints below. | Nothing. A separate `src/` PR only if the win log-loss gate passes. |
| P4.2a | Cursor | After P4.1 | Season projection (playoff and division odds) by game-level Monte Carlo of the remaining 2026 schedule, plus playoff-leverage tags. New scope: see constraints below. | Season projection page and playoff-leverage tags on week cards, only after tiebreakers are implemented and tested or a documented simplification is scoped. |
| P4.2b | Cursor | After P4.1, alongside P4.2a only if write scopes stay disjoint | Per-game matchup card on `game.html`. Display/explanation only, with sample size `n` and league-mean shrinkage. v1 is limited to already-ingested metrics. See constraints below. | Unit-vs-unit matchup card on the game detail page, v1 metrics only. |
| P3.1 | Antigravity | After P3.0b, offline | Player valuation, QB only first. Same paired log-loss gate. A preregistered hypotheses document comes before any fit. | Nothing unless the gate passes and a follow-up `src/` PR merges. |
| P3.2 | Antigravity | After P3.1, offline | Team unit strength: EPA/play by unit, walk-forward learned weights, one unit family at a time, same gate. See data limits below. | Nothing unless the gate passes. Optional unit-matchup breakdown on game pages if promoted. |
| P3.3 | Antigravity | After P3.2, offline | Rest days, short weeks and travel as candidate features, same gate. Audit marginal value and specification of features that already exist; do not rebuild them. | Nothing unless the gate passes. |
| P4.3 | Cursor | Week 15+, once P2b.2 has >=2 weeks of PIT | Intra-week probability movement with reason tags, plus a static RSS/Atom feed (`/feed.xml`). Email alerts are out of scope (they need a backend and secrets, which would break the static GitHub Pages architecture). | Movement timeline with PIT reason tags on game pages, and a subscribable `/feed.xml`. |
| P3.0a (E1) / P3.4 | Antigravity | Deferred until >=4-6 weeks of timestamped PIT data (week 18+ / 2027) | Market-anchored blend and weather features, evaluated only on accumulated pre-kickoff PIT captures. | Nothing until that PIT sample clears the paired log-loss gate. |
| P4.4 | Cursor / Antigravity | Offseason, after week 18 | Play-by-play / drive simulator strictly as an interactive game-page explanation layer, never as the core model. Branch `feat/pbp-simulator` already exists. The simulator is not eligible as a model (`reports/PBP_SIM.md`, +0.0130). | Optional interactive drive-level explainer on game detail pages. |

### Phase notes and hard constraints

**P2a. Two-level discrepancy warning.** Editorial only, for a printed gap of 10 percentage points or more. It does not change any probability. Historical backing, verified in `src/ensemblitz/explain.py` (`DISCREPANCY_10PP_HISTORY`) and the English method string in `src/ensemblitz/site/strings.py`: 506 of 2133 decided 2018-2025 games, model-only accuracy 59.9%, market accuracy 65.8%, accuracy gap −5.9 percentage points, 95% CI [−11.5, −0.4]. The code comment records a stratified 2-week block bootstrap (10000 reps, seed 20260, 72 blocks). There is no separate report file for this row.

P2a also folds in semantic CSS design tokens by extending the existing `:root` tokens in `src/ensemblitz/site/static/style.css:7-25` (`--paper`, `--surface`, `--ink`, `--ink-2`, `--ink-3`, `--rule`, `--flag`, `--on-flag`) and the existing `.sig` / `.sig-swatch` pattern at `style.css:110-111`, rather than adding a parallel palette. New foreground/background contrast pairs must be registered in `PAIRS` in `scripts/check_site.py:25-36`. All `check_site.py` guards in `check_css_rules` (`scripts/check_site.py:162-213`) apply: no beige or purple tokens, no pills (no `.chipf`, no `border-radius >= 20px`), no `font-size` below 13px, and no new font family. Contrast must meet WCAG AA for every registered pair, and color is never used alone. The compact week-card warning on `week.html` must not contain the literal string `pp`: the week-page jargon ban in `scripts/check_site.py:38-59` includes `\bpp\b` (lines 42 and 51). Use plain words (for example "10 points" / "10-point gap"). Broader pure HTML/CSS patterns (segmented controls, clean tables and bars) belong to **P4.1**, not P2a.

**P2b.2 contract shape** (approved, not a schema file on `main` today). One envelope for raw captures. Common fields: `schema_version`, `record_type`, `source`, `published_at_utc` (nullable), `captured_at_utc`, `game_id`, `team`, `raw_sha256`, `kickoff_utc`, `cutoff_utc`. Typed payloads for injuries, QB starter and weather. Injury and roster payloads include `gsis_id`, `position`, `injury_status`, `practice_status` and `depth_chart_order`. Raw dumps are GitHub Actions artifacts. They are not committed under git.

**P2c. Late-news pre-kickoff dual freeze.** Post-week 14, and strictly separate from P2b.2. Implementation is gated on an explicit architecture/contract design review covering:

- Two independent tracks, `Tuesday Early` and `Pre-kickoff` (~60-75 min before kickoff), graded separately by `(game_id, track)`.
- An explicit schema version or extension. `schemas/predictions.v1.schema.json` enforces `additionalProperties: false` at the root (`:7`) and on nested objects, so new track fields cannot be slipped in without a schema change.
- `predictions/MANIFEST.json` stays unchanged in role: append-only artifact SHA-256 hashes only, with no track metadata (`docs/CONTRACT.md:126`).
- Dedicated live-status provenance fields. Do not reuse `h_out_lag` (lagged prior-week injury counts at `src/ensemblitz/features/build.py:175-177`, `:191`) and do not label a status `official` without an official source.
- A slate-batched Odds API policy. Do not poll every 15-30 minutes with the current client: `src/ensemblitz/odds/client.py` is locally throttled (`MIN_HOURS_BETWEEN_CALLS = 6` at `:28`, `:64-81`) and writes its cache under `data/odds/` (`:30-31`, `:111-114`), but `/data/` is gitignored (`.gitignore:184`) and is not cached in Actions, so a fresh runner would not see that throttle. Plus concurrency and rebase handling for the weekly push.

**P4.1. Extend the existing track-record page.** The site already loads frozen predictions and graded results and builds history by joining each result to the prediction saved before kickoff (`src/ensemblitz/site/build.py:79-110`, `:369-390`). The history routes are `historial.html` and `en/history.html` (`site/build.py:39-54`). Grading includes only picks published strictly before kickoff (`src/ensemblitz/grade.py:88-90`, `:181-183`). P4.1 extends that page (weekly log loss, accuracy, reliability diagram, clearer coverage) and adds a homepage proof strip (verified frozen record, last Sigstore-verified snapshot, link to the history page). It does not create a second track-record page. Broader pure HTML/CSS patterns (segmented controls, clean tables and bars), still with zero JS/React dependencies and no animated backgrounds, belong here rather than in P2a.

The official frozen record in the versioned tree at `79c101f` covers 2026 weeks 11-13 under `predictions/2026/` (`week11`, `week12`, and `week13`). Graded results under `results/2026/` are `week11.json` and `week12.json` (16 week-12 games). `docs/CONTRACT.md:125` describes the retained historical week-11 and week-12 snapshot files. Later weeks will extend that official record as they are published. The 2018-2025 backtest must never be presented as an official track record. If it is shown at all, it must be labelled as a backtest.

**P3.0b (E2). Unified margin-model audit.** Offline, and only after the open component-cache diagnosis below. Stern normal is the primary candidate; Skellam is optional. `mu` must come from `model_only_margin` produced by `baseline.walk_forward()` (`src/ensemblitz/baseline.py:150-158`, `:179`), which fits each fold without that week or later and excludes the market. Explicitly forbidden as `mu` or as any input: `market_margin`, `spread_line`, `market_prob`, or any field derived from closing lines (`baseline.py:1-8`, `:41-45`). The methodology section and the summary JSON must show, per evaluated season S, the training seasons used for the `mu` mapping, sigma and tie mass, so the < S cutoff is verifiable. Primary gate: win-probability log loss (95% CI upper bound < 0, 2-week block bootstrap, 10000 reps, seed 20260). Secondary, non-gating: 11-band and 7-band NLL/RPS (`docs/CONTRACT.md:137-155`).

**P4.2a. Season projection.** New scope. A schedule is available (`src/ensemblitz/data/load.py:38-39`). The existing simulator produces individual-game results and probabilities (`src/ensemblitz/backtest.py:32-50`). There is no standings module and no division or conference tiebreaker logic in the Python tree. Playoff odds must not be published until those rules are implemented and tested, or a documented simplification is explicitly scoped.

**P4.2b. Per-game matchup card.** A display and explanation layer on `game.html` only. Every shown metric includes sample size `n` and shrinkage toward the league mean. It is never a model input unless a component later passes the paired log-loss gate in P3.1 or P3.2. Scope of v1 is strictly the metrics already ingested: pass EPA, rush EPA, success rate, offensive and defensive ratings, and QB EPA/dropback (`src/ensemblitz/data/load.py:45`, `:56-66`, `:87`; `src/ensemblitz/features/build.py:120-125`, `:140-144`, `:208-223`; `src/ensemblitz/explain.py:173-225`). Pressure, explosives, third down, red zone, full turnovers, pace, and coverage shell are out of v1 until a prior data-source, coverage, and license audit.

**P3.2. Team unit strengths.** Play-level `epa` is already ingested from cached `pbp_*.parquet` files (`src/ensemblitz/data/load.py:42-108`). The local cache is not part of the versioned tree; an environment without those files would need a download, not a new data source. Current aggregation drops special-teams plays and keeps only `pass` or `rush` (`load.py:52-53`, `:60-68`). Special teams and a specific pass-rush metric need extended aggregation with validated definitions.

**P3.3. Rest, short weeks and travel.** Kickoff is carried into the feature row at `src/ensemblitz/features/build.py:109-115`. Rest, travel, timezone shift and roof or dome are already derived from the schedule and stadium coordinates (`features/build.py:148-168`). Those features are leak-free in 2018-2025 schedules under the batch-before-update rule (`features/build.py:3-5`). P3.3 audits their marginal value and specification rather than rebuilding them.

**Deferred: P3.0a (E1) and P3.4 weather.** Both wait for accumulated timestamped PIT data (>=4-6 weeks, from week 14 captures). Reasons, verified on `main`:

- E1: the historical baseline scores `market` as a "closing no-vig probability" (`src/ensemblitz/baseline.py:1-8`) and caches `spread_line` plus per-component `prob`/`margin` including `market_*` (`baseline.py:41-45`). That is not a pre-kickoff quote with a source-side timestamp. In the published contract, `captured_at_utc` for an nflverse line is the prediction-run read time, not an independently verified source-side quote timestamp, and `is_closing` is true only for a verified closing line (`docs/CONTRACT.md:54`).
- Weather: `features/build.py:170-173` uses schedule `temp` and `wind` and flags whether a reading exists (`weather_known`). That is not a forecast capture with an issue time, so it does not prove those values were available before kickoff in 2018-2025. Historical actual game weather would leak post-kickoff reality, the same class of trap as closing odds in E1.

**Dropped permanently: E3 recalibration.** Isotonic regression (`mo_iso`) was rejected in `docs/audit/pr5b-calibration-experiment.md`: paired log-loss difference +0.0206, 2-week 95% CI [+0.00827, +0.03508]. Conformal methods do not produce a scored point probability.

### Open maintenance item (before P3.0b)

The 2026-11-30 `Baseline full recompute` Actions run `46507357607` on `50f94bf` failed with a maximum component-cache difference of 5.61 against the `1e-3` (0.001) threshold in `scripts/check_baseline.py:73`, while all four performance metrics (`model_only` and `ens` log loss and Brier; `scripts/check_baseline.py:30`, `:84-90`) remained within cap.

The root cause is **unconfirmed**. Do not assume nflverse EPA drift; the mismatch could be `market_margin`, `spread_line`, or another margin column. This does not block Wave 1 (`P2a`, `P2b.1`) or `P2b.2`. It must be diagnosed before `P3.0b` with a read-only diagnostic that logs `game_id`, column, cached versus recomputed value, and source. Do not regenerate the cache blindly.

### UX direction (P4)

- The homepage leads with proof, not a wall of numbers: a compact strip above the fold for the verified frozen record, the last Sigstore-verified snapshot, and a link to the history page. The 2018-2025 backtest must not appear there as if it were the official record.
- Progressive disclosure on the week slate: week cards stay scannable (matchup, win %, expected margin, and the honest >=10-point warning when it triggers). Heavy diagnostics (11 outcome bands, unit EPA comparisons, intra-week movement timelines, verification hashes) move to the game detail page.
- Once P4.2a lands, highlight or filter the top playoff-leverage games and strong-discrepancy games rather than presenting 16 identical rows.

### Open review item

In 2026 weeks 11 and 12 the fitted `ensemble` margin weights were `[1, 0, 0, 0, 0]`, so `ensemble.margin_home` equals the nflverse spread exactly (`docs/CONTRACT.md:61`). P4 must either remove that margin from prominent UI or label it as market-derived. It must never be presented as an independent model output.

## Collaboration model

Jesús is the sole decision maker. Merges happen only on Jesús's explicit order, whether he or Grok Bot clicks the button. No agent merges on its own.

- Neon orchestrates the roadmap and writes one closed prompt per phase.
- Astra audits commits, workflows and statistics independently.
- Grok Bot and Cursor do fast execution near the repo (P0 checks, P2a UI, P4 site work).
- Antigravity runs self-contained branches with heavy tests (P2b.1, P2b.2, P2c, P3 experiments).

Rules:

- One executor per branch. Parallel work only when the branches touch disjoint files.
- The repo is the source of truth: `AGENTS.md`, `docs/ROADMAP.md`, `docs/HANDOFF.md`, and `main`.
- `docs/HANDOFF.md` is the only file shared across parallel branches. It never carries a merge SHA or a "last docs merge" line. Only a functional PR changes "Last functional merge". The second of two parallel PRs rebases onto `origin/main` and refreshes the shared fields just before merge.
- One cross-review round per phase. A blocker needs concrete evidence: a `file:line` citation, a test, or data.
- Common validation on every functional PR: `python scripts/check_baseline.py --ref origin/main` must report +0.0000, `ruff check .`, `ruff format --check .`, `pytest -q`, and `python scripts/verify_integrity.py --base-ref origin/main`.
