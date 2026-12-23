# ensemblitz

NFL game predictions from three statistical models and a possession-level score simulator, with picks frozen before kickoff in an append-only SHA-256 ledger and attested via Sigstore so they can be graded honestly. The static site is bilingual (Spanish at `/`, English under `/en/`), follows **Direction A** (Field Telemetry / Swiss Press: `IBM Plex Sans` + `Paper Mono`, cobalt vs slate), and reads in full with zero JavaScript on the core reading path.

**Status:** Walk-forward pipeline on adopted PBP vintage `nflverse-pbp-2015-2025-2ba7582de4753104` (PRs `#9` through `#65` merged), canonical v1 prediction contract ([`docs/CONTRACT.md`](docs/CONTRACT.md)), append-only ledger ([`docs/LEDGER.md`](docs/LEDGER.md)), Direction A static site on GitHub Pages ([`DESIGN.md`](DESIGN.md)), point-in-time capture archive (`pit/`), and live 2026 grading. No edge over the closing line is claimed.

## What is in production

- **Leak-free data and features:** Downloads [nflverse](https://github.com/nflverse) data (schedules with lines, play-by-play, injuries, snaps, player stats) via `nflreadpy` under CC BY 4.0 and caches closed seasons 2015-2025 pinned by SHA-256 in `reports/pbp_closed_hashes.json`. Pre-game features include opponent-adjusted EPA (pass, rush, success rate) with exponential decay, margin-of-victory Elo, QB ratings, rest, travel, division, roof, and weather.
- **Headline number: the model on its own.** A walk-forward logistic stack of **Elo**, **Kalman** (state-space team strength with per-season MLE hyper-parameters), and **LightGBM** (heavily regularised margin trees), refitted weekly on earlier out-of-sample predictions only with zero market input.
- **Reference market and blended ensemble:** The pre-game consensus probability is displayed only as a reference. Individual bookmaker prices, operator names, and expected value are deliberately excluded by product decision ([`DESIGN.md`](DESIGN.md)). The market-blended ensemble stays in the prediction records for comparison and historical grading.
- **Score simulator:** Vectorised NumPy possession-level Monte Carlo producing expected points per team with 80% ranges (q10 to q90), margin and total distributions, and 11-band `outcome_bands` (7-band legacy records still validate and grade).
- **Playoffs projection:** Deterministic 10,000-trial regular-season Monte Carlo (`src/ensemblitz/playoffs.py`, seed `20260`, zero odds) using locked results, frozen `model_only` probabilities for the first unplayed week, and Elo + home field thereafter, with documented simplified tiebreakers.
- **Matchup Card v1 and v2 (display-only):** v1 compares ingested opponent-adjusted unit and QB metrics with effective sample size `n` and shrinkage. v2 adds 5 lagged CC BY 4.0 PBP rate families (`src/ensemblitz/site/matchup_v2.py`, pure-CSS `table.fit`, native `<details>`, zero new JS) with strict full-coverage omission when lagged counts are incomplete.
- **Point-in-time archive and timeline:** Automated `pit.v1` capture (`src/ensemblitz/pit/`) records keyless nflverse `starting_qb` and Open-Meteo `weather` (CC BY 4.0) with per-attempt execution logs (`pit/<season>/execution_log.jsonl`) and bounded HTTP 429 retry/backoff. `game.html` renders a read-only PIT timeline for `starting_qb` and `weather`; `injury` stays deferred until enough multi-capture weeks exist.
- **Bilingual Direction A site and feeds:** Spanish at `/` (Europe/Madrid times, decimal commas, C and km/h) and English at `/en/` (ET times, decimal points, F and mph). Includes the homepage 2026 Proof Strip, History ledger, Verify page, bilingual `404.html`, and static RSS 2.0 feeds (`/feed.xml` and `/en/feed.xml`) with strict `:week:` `<guid>` validation. Optional `app.js` and `theme.js` add progressive enhancements only.
- **Immutable ledger and CI gates:** Weekly runs (`weekly.yml`) freeze started games per kickoff, append SHA-256 digests to `predictions/MANIFEST.json`, and write Sigstore-backed SLSA attestations. Every PR is gated by `ruff`, `pytest`, `scripts/check_site.py`, `scripts/validate_outputs.py`, `scripts/verify_integrity.py`, and `scripts/check_baseline.py`.

```mermaid
flowchart LR
  NV[nflverse CC BY 4.0<br/>schedules, pbp, injuries] --> D[data/ Parquet<br/>2015-2025 pinned]
  D --> F[leak-free features<br/>EPA, Elo, QB, rest, travel, weather]
  F --> K[Kalman]
  F --> G[LightGBM]
  F --> E[Elo]
  K --> MO[Model only<br/>logistic stack, no market]
  G --> MO
  E --> MO
  D --> M[Market consensus<br/>reference only]
  MO --> S[Blended ensemble<br/>comparison record]
  M --> S
  MO --> SIM[Monte Carlo simulator<br/>points, bands, margin, total]
  MO --> P[predictions/YYYY/weekWW/<br/>append-only ledger + SHA-256 + Sigstore]
  S --> P
  SIM --> P
  P --> GR[grade, results/]
  P --> PO[playoffs.py<br/>10,000-trial MC]
  OM[Open-Meteo CC BY 4.0<br/>+ nflverse starting_qb] --> PIT[pit/ v1 archive<br/>execution_log.jsonl]
  P --> W[Direction A static site<br/>ES / EN, RSS, zero core JS]
  GR --> W
  PO --> W
  PIT --> W
```

## Backtest baseline (2018 to 2025)

Strict walk-forward using the historical cache `reports/baseline_components.parquet`, which holds **2,133 decided games** from 2018-2025 (2,141 played; 8 ties excluded from probabilistic scoring), including 14 wild-card games from 2018-2020 (4 in 2018, 4 in 2019, 6 in 2020) entered via the historical `week <= 18` filter. Analyses restricted to regular season exclude those 14 games and use 2,119 decided games; the frozen baseline is untouched pending a separate read-only impact audit. Adopted PBP vintage: `nflverse-pbp-2015-2025-2ba7582de4753104` ([`reports/BASELINE.md`](reports/BASELINE.md), [`reports/baseline_2018_2025.json`](reports/baseline_2018_2025.json)):

| Source | Accuracy | Brier | Log loss |
|---|---:|---:|---:|
| Model only (no market, headline) | 64.7% | 0.2213 | 0.6337 |
| Blended ensemble (models + market) | 66.3% | 0.2116 | 0.6111 |
| Market (historical closing, no vig) | 66.4% | 0.2111 | 0.6097 |

Paired difference vs closing market (2-week stratified block bootstrap, 10,000 reps, seed `20260`):

- **Model only minus market:** delta log loss `+0.0240`, 95% CI `[+0.0166, +0.0316]`; delta Brier `+0.0103`, 95% CI `[+0.0069, +0.0137]`.
- **Blended ensemble minus market:** delta log loss `+0.0014`, 95% CI `[-0.0001, +0.0029]`; delta Brier `+0.0005`, 95% CI `[-0.0002, +0.0011]`.
- Against the spread, the model alone goes `1020-1061-52` (`49.0%`, 95% CI `46.9%` to `51.2%`), below the `52.38%` break-even mark at `-110`.
- The prior unpinned baseline (`0.6344` / `0.2217` model-only, `0.6113` / `0.2117` ensemble) was superseded by the controlled Phase B adoption in PR `#57` ([`docs/audit/pbp-vintage-phase-b.md`](docs/audit/pbp-vintage-phase-b.md)).

## What we tested and rejected (NO-GO)

Under [`AGENTS.md`](AGENTS.md), a model candidate is wired into production only when its paired log-loss difference (`candidate - reference`) clears zero with the 95% CI upper bound strictly below `0.0000` (plus Holm-Bonferroni `p < 0.05` across pre-registered arms). Every candidate below was evaluated offline and left unwired:

| Candidate / audit | PR | Paired delta LL | 95% CI | Reference / outcome |
|---|---|---:|---|---|
| Phase 1 injuries ([`reports/PHASE1.md`](reports/PHASE1.md)) | n/a | `-0.0028` | `[-0.0056, +0.0000]` | Model margin without injuries (`n = 2,133`); CI touches zero, shown as context only |
| PR 5b / E3 `mo_cap1` (`sum(w) <= 1`) ([audit](docs/audit/pr5b-calibration-experiment.md)) | `#16` | `-0.0007` | `[-0.00190, +0.00052]` | `model_only` (`n = 2,133`, 2-week block); not wired; E3 recalibration excluded |
| Play-by-play simulator ([`reports/PBP_SIM.md`](reports/PBP_SIM.md)) | n/a | `+0.0130` | `[+0.0046, +0.0214]` | `model_only` (`n = 2,119`, seed `202603`); strictly worse, ineligible as predictor |
| E2 `stern_normal` margin model ([audit](docs/audit/e2-margin-model.md)) | `#38` | `-0.0005` | `[-0.0034, +0.0023]` | `model_only` (`n = 2,133`, seed `20260`, prior vintage `af7d6ab19259fb2a`); **FAIL** |
| P3.1 QB valuation, best arm C ([audit](docs/audit/p3-1-qb-valuation.md)) | `#43` | `-0.0002` | `[-0.0009, +0.0005]` | `model_only` (`n = 2,133`, Holm `p = 1.0000`, prior vintage `af7d6ab19259fb2a`); **NO-GO** |
| P3.2 redundant unit family ([audit](docs/audit/p3-2-feature-overlap-residuals.md)) | `#58` | n/a | Spearman `[-0.032, +0.009]` | Read-only audit (`n = 2,133`, adopted vintage); stable-QB slice `n = 1,666` carries `56.5%` of excess (`+0.0174`); **NO-GO** for redundant pass/rush/SR copies |
| Weather temporal validity ([audit](docs/audit/weather-temporal-validity.md)) | `#59` | n/a | n/a | Read-only audit; confirmed historical PFR lookahead and 2026 outdoor missingness (`56.25%`); `P3.4` parked |
| Weather ablation: `arm_a` drop `temp`/`wind` ([audit](docs/audit/weather-ablation.md)) | `#63` | `+0.0002` | `[-0.0003, +0.0008]` | `model_only` (`n = 2,133`, adopted vintage); **NO-GO** (keep provisionally) |
| Weather ablation: `arm_b` `58 F / 7 mph` fill ([audit](docs/audit/weather-ablation.md)) | `#63` | `+0.0005` | `[+0.0001, +0.0008]` | `model_only` (`n = 2,133`, adopted vintage); **NO-GO** (keep provisionally) |
| P3.2b PBP rates & CC BY-SA families ([audit](docs/audit/matchup-signals-audit.md)) | `#64` | n/a | All 95% CIs cross zero | Read-only audit; **NO-GO** for `P3.2b` modeling and CC BY-SA families (`true pressure`, `man/zone`, `coverage shell`, `blitz`); display-only GO for 5 CC BY 4.0 families (`#65`) |

In addition, `#40` ([error decomposition](docs/audit/model-only-error-decomposition.md)) found no support for extra rest/travel features (`P3.3`, dropped: short-week games carry `9.0%` of excess log loss).

## Usage

```bash
make install                    # uv lock --check && uv sync --frozen --extra dev (Python 3.12)
source .venv/bin/activate       # or prefix each command with `uv run --frozen`
ensemblitz update               # download nflverse data 2015 to today
ensemblitz backtest             # walk-forward backtest 2018-2025
ensemblitz predict              # next unplayed week -> predictions/<year>/weekWW/<UTC>.json
ensemblitz grade                # grade frozen picks saved before kickoff -> results/
ensemblitz pit-capture          # capture pit.v1 starting_qb + weather (--fail-soft)
ensemblitz site                 # build the static site into site/_build
make check                      # lock-check, ruff, pytest, site, check_site, validate_outputs, check_baseline
```

Mandatory verification gates (exact CI order):

```bash
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest -q
uv run --frozen ensemblitz site
uv run --frozen python scripts/check_site.py
uv run --frozen python scripts/validate_outputs.py --site site/_build
uv run --frozen python scripts/verify_integrity.py --base-ref origin/main
uv run --frozen python scripts/check_baseline.py --ref origin/main
```

## Limitations

- Realistic ceiling on public data is roughly **65 to 70% straight-up accuracy**; there is **no demonstrated edge over the closing line**.
- Historical nflverse `temp` and `wind` are retrospective observations with unknown pre-game timestamps; 2026 outdoor unplayed games use default values (`58 F / 7 mph`). This is documented as known technical debt (`#59`, `#63`).
- Starting QBs on future weeks come from the schedule until kickoff; late Thursday to Sunday changes arrive after the Tuesday run.
- The simulator models possessions, not individual plays (no safeties, defensive touchdowns, clock management, or in-game injuries).
- Matchup Card v2 reads `src/ensemblitz/site/matchup_v2_counts.json`. The isolated `matchup` job in `weekly.yml` refreshes that file after every fully completed regular-season week so lagged `1..week-1` coverage stays complete.

## Documentation and forward plan

All merged history, measured exclusions, and active maintenance gates live in the canonical docs:

- [`docs/ROADMAP.md`](docs/ROADMAP.md): complete PR log (`#9` through `#65`), operational checks, and parked/dropped items (`P3.4`, `P3.0a/E1`, `P4.4`, `P2c`).
- [`docs/CONTRACT.md`](docs/CONTRACT.md): prediction contract v1, `pit.v1`, and Matchup Card v2 contracts.
- [`docs/LEDGER.md`](docs/LEDGER.md): append-only snapshot procedure, SHA-256 manifest, and Sigstore attestations.
- [`DESIGN.md`](DESIGN.md): locked Direction A visual tokens, typography, and Step 0 exclusions.
- [`docs/HANDOFF.md`](docs/HANDOFF.md): short operational state entry point.

## Layout

```text
src/ensemblitz/
  data/         download, pbp aggregation, stadiums
  features/     leak-free ratings (EPA, Elo, QB) and the feature table
  models/       kalman, gbm, market, ensemble
  pit/          pit.v1 capture, validation, storage, execution log
  sim/          possession-level Monte Carlo simulator (and PBP research code)
  odds/         optional Shin de-vig consensus report (no individual prices)
  site/         Direction A static site: build.py, i18n.py, strings.py,
                matchup.py, matchup_v2.py, pit_timeline.py, charts.py, og.py,
                templates/, static/
  contract.py   canonical v1 schema validation and provenance
  contract_io.py unified v0/v1 reader
  ledger.py     append-only snapshot writer and SHA-256 manifest
  playoffs.py   deterministic 10,000-trial season projection
  feed.py       static RSS 2.0 feed generator (/feed.xml, /en/feed.xml)
  backtest.py   baseline.py   phase1.py   predict.py   grade.py   cli.py
docs/           CONTRACT.md, LEDGER.md, ROADMAP.md, HANDOFF.md, audit/
models/         kf_params.json (Kalman hyper-parameters per season, past data only)
predictions/    immutable snapshots and MANIFEST.json
pit/            live point-in-time JSONL archive and execution_log.jsonl
results/        graded live picks
reports/        baseline, backtest, Phase 1, PBP hashes, audit JSONs
scripts/        CI checks (check_site, validate_outputs, verify_integrity, check_baseline)
```

MIT license. NFL data from [nflverse](https://github.com/nflverse) under CC BY 4.0. Weather archive from [Open-Meteo](https://open-meteo.com/) under CC BY 4.0.
