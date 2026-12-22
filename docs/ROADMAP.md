# Roadmap

Record of what is on `main`, live operational checks, authorized next work with entry and exit gates, and parked or dropped items. Phase labels such as PR 1a, P2a, or P4.1 are planning names; GitHub pull request numbers are a separate sequence. This file changes no model, site output, or published probability.

Reconciled against `origin/main` at `d2a3da4` (2026-12-22, GitHub **#57**), with PRs `#9` through `#57` merged, `1` open pull request, and `0` open issues. Last functional merge on `main` is GitHub **#57** (`d2a3da4`, 2026-12-22); last `src/` change is GitHub **#56** (`8611a7f`, 2026-12-22); last offline audit merge is GitHub **#54** (`bd84bb9`, 2026-12-22). Adopted baseline vintage is `nflverse-pbp-2015-2025-2ba7582de4753104`. E2 (`#38`) and P3.1 (`#43`) remain immutable under the prior vintage `nflverse-pbp-2015-2025-af7d6ab19259fb2a`. `P3.x` is unblocked on `main` from the Phase B gate. Live slate: weeks 13-15 graded, week 16 published, week 15 stored 3 intra-week prediction snapshots.

## 1. Completed

### Decision log (#31-#57 and P0 close)

**P0 (Week-12 close audit, read-only): PASS (closed 2026-12-03).** Scheduled `weekly.yml` run `46804643919` pushed `79c101f` (2026-12-02), grading all 16 week-12 games once (5 Thursday/Friday games against `20261124T182645Z`, 11 Sunday/Monday games against `20261128T124938Z` with 11-band `outcome_band_rank`), publishing Week 13 (`predictions/2026/week13/20261202T034349Z.json`), appending `predictions/MANIFEST.json` from 14 to 15 entries, and passing `verify_integrity.py`, Sigstore attestation verification, and Pages deploy (`46804897629`).

| Phase / topic | GitHub | Commit | Date | Outcome, evidence, and `src/` impact |
|---|---|---|---|---|
| Roadmap alignment + P0 close | [#31](https://github.com/jesusparrat/ensemblitz/pull/31) | `31afb5b` | 2026-12-03 | Folded 2026-12-03 planning agreements into `docs/ROADMAP.md` and recorded P0 as closed (PASS). Docs only. |
| P2a: >=10-point discrepancy warning | [#32](https://github.com/jesusparrat/ensemblitz/pull/32) | `f26a088` | 2026-12-03 | Bilingual two-level warning on week cards (plain words, no `pp` jargon) and game pages backed by `explain.py::DISCREPANCY_10PP_HISTORY` (`n = 506`, model-only `59.9%` vs market `65.8%`, gap `-5.9` points, 95% CI `[-11.5, -0.4]`), with registered contrast pairs in `scripts/check_site.py`. |
| P2b.2a: `pit.v1` capture contract | [#33](https://github.com/jesusparrat/ensemblitz/pull/33) | `6c3c281` | 2026-12-03 | Additive point-in-time contract (`schemas/pit_capture.v1.schema.json`, `src/ensemblitz/pit/`, `ensemblitz pit-capture --fail-soft`, `pit/.gitkeep`, 90-day raw artifact policy in `docs/CONTRACT.md`) for keyless nflverse and Open-Meteo feeds. Zero coupling to `predict.py` or `predictions/`. |
| P2b.1: `kf_params` provenance audit | [#34](https://github.com/jesusparrat/ensemblitz/pull/34) | `99a77b8` | 2026-12-03 | Read-only temporal provenance audit (`docs/audit/kf-params-provenance.md`). 2018-2026 reproduce bit-exactly from strictly prior seasons (`cut=2023` corruption control verified; original 2026-11-17 snapshot hash unrecorded). 2015-2017 equal undocumented `KFParams` defaults feeding 2016-2017 ensemble warm-up. Docs only. |
| P2b.2b: isolated `pit` CI job | [#35](https://github.com/jesusparrat/ensemblitz/pull/35) | `857fce6` | 2026-12-03 | Downstream `pit` job in `.github/workflows/weekly.yml` (`needs: predict`, `predict` job byte-identical, `--fail-soft`, 90-day `upload-artifact` with `continue-on-error: true`, independent diff guard, fetch + rebase + 1-retry push). |
| Baseline cell drift + PBP manifest | [#36](https://github.com/jesusparrat/ensemblitz/pull/36) | `2784904` | 2026-12-03 | `scripts/check_baseline.py --full` prints per-column drift with the worst cell and checks closed-season Parquet schema and SHA-256 hashes against `reports/pbp_closed_hashes.json`. Seasons were unpinned at that merge; `#57` later pinned 2015-2025. |
| P4.1: Proof Strip + track record | [#37](https://github.com/jesusparrat/ensemblitz/pull/37) | `5fef711` | 2026-12-03 | Homepage official-record Proof Strip (locked to 2026 frozen snapshots), extended History ledger (`historial.html` and `en/history.html`), reliability diagram, and explicit per-source denominators (`nflverse_line` vs sportsbook consensus). |
| P3.0b / E2: margin-model audit | [#38](https://github.com/jesusparrat/ensemblitz/pull/38) | `972ea3e` | 2026-12-03 | **FAIL on primary gate; zero `src/` change.** Offline walk-forward Stern-normal audit (`docs/audit/e2-margin-model.md`, `reports/e2_margin_model_summary.json`) on `nflverse-pbp-2015-2025-af7d6ab19259fb2a`: win log-loss delta `-0.0005`, 95% CI `[-0.0034, +0.0023]` (`n = 2,133`, 2-week block bootstrap, 10,000 reps, seed `20260`). This record stays immutable under that prior vintage. |
| P4.2a: season projection + Playoffs | [#39](https://github.com/jesusparrat/ensemblitz/pull/39) | `e3e042f` | 2026-12-03 | Deterministic 10,000-trial regular-season Monte Carlo (`src/ensemblitz/playoffs.py`, seed `20260`, offline, zero odds), Playoffs page, and current-week playoff-leverage strip using locked results, frozen `model_only` probabilities for the first unplayed week, Elo + home field thereafter, and documented simplified tiebreakers. |
| Error decomposition (`MODEL_ONLY` vs market) | [#40](https://github.com/jesusparrat/ensemblitz/pull/40) | `25beed4` | 2026-12-03 | Offline audit (`docs/audit/model-only-error-decomposition.md`, `reports/model_only_error_decomposition.json`): overall excess log loss `+0.0247` (`[+0.0173, +0.0324]`, `n = 2,133`). Realized-starter QB changes (`n = 467`) carry `42.8%` of total excess (`+0.0483`); prioritized P3.1 first and found no support for rest/travel (`P3.3`). Zero `src/` change. |
| P4.2b: Matchup Card v1 | [#41](https://github.com/jesusparrat/ensemblitz/pull/41) | `e6d3dda` | 2026-12-03 | Display-only unit and QB comparison card on `game.html` (`src/ensemblitz/site/matchup.py`) restricted to already-ingested metrics, showing effective sample size `n` and league-mean shrinkage per metric. |
| Grading float-jitter guard | [#42](https://github.com/jesusparrat/ensemblitz/pull/42) | `26ffea0` | 2026-12-03 | `src/ensemblitz/grade.py` skips rewriting an already-graded week when differences are limited to `<= 1e-12` ULP float jitter or run timestamps. |
| P3.1: QB valuation experiment | [#43](https://github.com/jesusparrat/ensemblitz/pull/43) | `797273d` | 2026-12-03 | **NO-GO; zero `src/` change.** Pre-registered 3-arm offline experiment (`docs/audit/p3-1-qb-valuation.md`, `reports/p3_1_qb_valuation.json`) on `nflverse-pbp-2015-2025-af7d6ab19259fb2a` (`inputs_clean_at_run: true`): replacement-level prior `k = 200` (`+0.0002`, CI `[-0.0003, +0.0008]`), `k = 100` (`-0.0001`, CI `[-0.0006, +0.0005]`), and `k = 200` + QB continuity features (`-0.0002`, CI `[-0.0009, +0.0005]`). All Holm `p = 1.0000`; none survives the Regime 2 prior-game carry-forward starter baseline; oracle-vs-carry-forward gap (`+0.0035`) dominates every arm. This record stays immutable under that prior vintage. |
| Tests: partial mid-week results | [#44](https://github.com/jesusparrat/ensemblitz/pull/44) | `fd29554` | 2026-12-12 | Tests only, zero `src/` change. A partial result record (only `result` or only `total`) fails with its `game_id`; explicit tests for the complete, partial and unplayed states; the week-page leverage test derives its week from the projection cutoff week. |
| Agent rules | [#45](https://github.com/jesusparrat/ensemblitz/pull/45) | `8c75759` | 2026-12-12 | Docs only: scope and verification rules for agents in `AGENTS.md`. |
| Roadmap reconcile after P3.1 | [#46](https://github.com/jesusparrat/ensemblitz/pull/46) | `af27b57` | 2026-12-12 | Docs only: reconciled `docs/ROADMAP.md` and `docs/HANDOFF.md` through `#45`. |
| PIT per-attempt execution log | [#47](https://github.com/jesusparrat/ensemblitz/pull/47) | `a873aff` | 2026-12-12 | `run_capture` appends `pit/<season>/execution_log.jsonl` for every attempt (`written`, `unchanged`, `failed`, `unavailable`, `skipped`, `post_kickoff`). This log is the capture-status record. A second PIT status manifest is not planned. |
| Site data-truth copy | [#48](https://github.com/jesusparrat/ensemblitz/pull/48) | `3a03d29` | 2026-12-12 | Playoff coverage from `proj.cutoff_week`, first-save time separate from grading time, model-alone log-loss label, and week vs record market source named in plain language. |
| PIT `infer_week` unresolved log | [#49](https://github.com/jesusparrat/ensemblitz/pull/49) | `6480902` | 2026-12-17 | When `pit-capture` omits `--week` and `infer_week` fails before `run_capture`, one execution-level `failed` line (`source: infer_week`, `week: null`) appends to `pit/unresolved_execution_log.jsonl`. |
| Weather imputation diagnosis | [#50](https://github.com/jesusparrat/ensemblitz/pull/50) | `e55f90b` | 2026-12-17 | Read-only. Outdoor missing weather `56.6%` in 2026 vs `5.9%` in 2015-2025. nflverse `temp`/`wind` are observations with unknown pre-game timestamp provenance. Does not authorize `P3.4` or a production change. Report: `docs/audit/weather-imputation.md`. |
| Method copy, duplicate metrics, bilingual 404 | [#51](https://github.com/jesusparrat/ensemblitz/pull/51) | `1660f1c` | 2026-12-17 | Method pages drop repository paths and state 2026 weather defaults. Duplicate combined-EPA and stored QB-difference figures removed. Root bilingual `404.html` excluded from `sitemap.xml`. |
| PBP vintage Phase A | [#52](https://github.com/jesusparrat/ensemblitz/pull/52) | `a9cd26d` | 2026-12-17 | Read-only limited GO to propose Phase B only. Observed vintage `nflverse-pbp-2015-2025-2ba7582de4753104` is not reference `af7d6ab19259fb2a` (2022 slim-file mismatch). `market`/`elo`/`kf` bit-equal; `ensemble` unavailable. Report: `docs/audit/pbp-vintage-phase-a.md`. Does not authorize executing Phase B. |
| PBP vintage Phase B prep | [#54](https://github.com/jesusparrat/ensemblitz/pull/54) | `bd84bb9` | 2026-12-22 | Read-only attribution prep complete. 2015-2025 is the mandatory pin range. Real `Ensemble` passed `origin/main` tolerances (`ens` log loss `0.611250` to `0.611081`, Brier `0.211653` to `0.211564`; `model_only` log loss `0.634397` to `0.633669`, Brier `0.221678` to `0.221341`; bit-exact `market`/`elo`/`kf`). Schedules SHA differed and was not cell-diffed. `check_baseline.py --write-pbp-manifest` write order must be fixed first. Report: `docs/audit/pbp-vintage-phase-b-prep.md`. Cache unchanged (`b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6`). Does not regenerate the cache or write the manifest. |
| P4.3a static RSS | [#55](https://github.com/jesusparrat/ensemblitz/pull/55) | `e48cf3d` | 2026-12-22 | Static RSS 2.0 at `/feed.xml` (Spanish) and `/en/feed.xml` (English), one item per published week, newest first, with autodiscovery in each page head. |
| Direction A site redesign | [#56](https://github.com/jesusparrat/ensemblitz/pull/56) | `8611a7f` | 2026-12-22 | Direction A visual system, metric explanations, and progressive enhancement. IBM Plex Sans and Paper Mono, cobalt model versus slate market, games-first pages, native `<details>` metric cards, glossary anchors, and pure-CSS EPA bars. Optional `app.js` and `theme.js`; every page still reads without JavaScript. |
| PBP vintage Phase B adoption | [#57](https://github.com/jesusparrat/ensemblitz/pull/57) | `d2a3da4` | 2026-12-22 | Controlled adoption of the baseline cache and 2015-2025 hash manifest for vintage `nflverse-pbp-2015-2025-2ba7582de4753104`. Write order now pins only after diagnostics and the gate pass. Report: `docs/audit/pbp-vintage-phase-b.md`. E2 (`#38`) and P3.1 (`#43`) stay immutable under the prior vintage. `P3.x` is unblocked on `main` from this gate. |

### Earlier history (#9-#30), measured exclusions, and operating rules

Pull requests **#9** through **#20** are merge commits on `main`; **#22** through **#30** are squash commits (`#21` is the bug issue closed by `#22`). Automated `weekly.yml` commits (`3cd857e`, `c62262b`, `b80f41e`, `79c101f`, `ad3f004`, and `aeea640`) refresh `predictions/`, `results/`, and `reports/odds/` without touching `src/`.

| Plan label | GitHub | Commit | Date | Summary |
|---|---|---|---|---|
| PR 1a | [#9](https://github.com/jesusparrat/ensemblitz/pull/9) | `47b1148` | 2026-11-25 | `uv.lock`, Python 3.12, contract v1, governance in `AGENTS.md` |
| PR 1b | [#10](https://github.com/jesusparrat/ensemblitz/pull/10) | `d19d692` | 2026-11-25 | Append-only ledger, SHA-256 manifest, v0/v1 reader, v1 writer |
| PR 2 | [#11](https://github.com/jesusparrat/ensemblitz/pull/11) | `c908c27` | 2026-11-27 | Statistical audit (`docs/audit/pr2-statistical-audit.md`), block bootstrap, odds governance |
| PR 3 | [#12](https://github.com/jesusparrat/ensemblitz/pull/12) | `97aa1bb` | 2026-11-27 | ET on `/en/`, margin signs, single market figure, no false "closing", 375 px tables |
| PR 4 | [#13](https://github.com/jesusparrat/ensemblitz/pull/13) | `4b2d570` | 2026-11-27 | Visual identity: typography, cool palette, hero, CSS/SVG guards |
| PR 4.5 | [#14](https://github.com/jesusparrat/ensemblitz/pull/14) | `5b0f6ee` | 2026-11-27 | NTFS-safe ledger filenames, v1 dry-run hardening, weekly failure alert |
| PR 5 | [#15](https://github.com/jesusparrat/ensemblitz/pull/15) | `f9e7015` | 2026-11-27 | Component explanations, descriptive nflverse EPA matchups, >=10-point signal |
| PR 5b | [#16](https://github.com/jesusparrat/ensemblitz/pull/16) | `abce1f3` | 2026-11-27 | Walk-forward heavy-favourite calibration experiment (`docs/audit/pr5b-calibration-experiment.md`); not wired |
| PR 6a | [#17](https://github.com/jesusparrat/ensemblitz/pull/17) | `2c6b5fc` | 2026-11-27 | Per-game freeze immutability, grading fix, Sigstore attestations, PBP cache |
| PR 6b | [#19](https://github.com/jesusparrat/ensemblitz/pull/19) | `790f2d8` | 2026-11-27 | Verification page, favorite-team filter, copy link (merged before `#18`) |
| PR 6c | [#18](https://github.com/jesusparrat/ensemblitz/pull/18) | `18161b4` | 2026-11-27 | Open Graph cards, SEO metadata, sitemap/robots, opt-in GoatCounter |
| Deploy fix | [#20](https://github.com/jesusparrat/ensemblitz/pull/20) | `bfbe088` | 2026-11-27 | Matplotlib moved to runtime dependencies for Pages |
| v0 freeze map | [#22](https://github.com/jesusparrat/ensemblitz/pull/22) | `8b6f2f3` | 2026-11-28 | Map frozen v0 games with `game_from_v0`; historical v0 files stay untouched (`Fixes #21`) |
| Sat catch-up | [#23](https://github.com/jesusparrat/ensemblitz/pull/23) | `95f0ad9` | 2026-11-28 | Saturday 08:00 UTC catch-up cron on `weekly.yml` |
| 7-band margins | [#24](https://github.com/jesusparrat/ensemblitz/pull/24) | `ee87af3` | 2026-11-28 | Optional 7-band `outcome_bands` from the headline simulation |
| 11-band margins | [#25](https://github.com/jesusparrat/ensemblitz/pull/25) | `c5fea6a` | 2026-11-28 | New v1 snapshots store 11 margin bands; 7-band records still validate and grade |
| P1 docs sync | [#26](https://github.com/jesusparrat/ensemblitz/pull/26) | `27149fa` | 2026-11-28 | Synced `AGENTS.md` and `docs/CONTRACT.md` with `main` and added `docs/ROADMAP.md` |
| Shared handoff | [#27](https://github.com/jesusparrat/ensemblitz/pull/27) | `2574fba` | 2026-11-28 | Added `docs/HANDOFF.md` as the shared state entry point |
| Merge-safe handoff | [#28](https://github.com/jesusparrat/ensemblitz/pull/28) | `6463d93` | 2026-11-28 | Made `docs/HANDOFF.md` merge-safe across parallel branches |
| Week card grid | [#29](https://github.com/jesusparrat/ensemblitz/pull/29) | `8f9f9f5` | 2026-11-28 | Fixed `.game` `grid-template-areas` on week cards |
| Roadmap re-lock | [#30](https://github.com/jesusparrat/ensemblitz/pull/30) | `50f94bf` | 2026-11-28 | Locked post-P1 sequence after Neon and Astra review |

**Measured production exclusions (not wired).** Under `AGENTS.md`, a model candidate is wired only when its paired log-loss difference against production (`candidate - reference`) has a 95% CI strictly below zero:

| Candidate | Paired log-loss diff | 95% CI | Reference / sample | Evidence |
|---|---|---|---|---|
| Injuries (with minus without) | `-0.0028` | `[-0.0056, +0.0000]` | Model margin without injuries (`n = 2,133`) | `reports/PHASE1.md` (interval touches zero) |
| `mo_cap1` (`sum(w) <= 1`) | `-0.0007` | `[-0.00190, +0.00052]` | `model_only` (`n = 2,133`, 2-week block) | `docs/audit/pr5b-calibration-experiment.md` (`#16`) |
| Play-by-play simulator | `+0.0130` | `[+0.0046, +0.0214]` | `model_only` (`n = 2,119`, seed `202603`) | `reports/PBP_SIM.md` (interval strictly above zero) |
| E2 `stern_normal` margin model | `-0.0005` | `[-0.0034, +0.0023]` | `model_only` (`n = 2,133`, seed `20260`) | `docs/audit/e2-margin-model.md` (`#38`, FAIL) |
| P3.1 QB valuation (best arm C) | `-0.0002` | `[-0.0009, +0.0005]` | `model_only` (`n = 2,133`, Holm `p = 1.0000`) | `docs/audit/p3-1-qb-valuation.md` (`#43`, NO-GO) |

**Project principles and collaboration model:**
- **Hard limits:** Frozen `predictions/` snapshots and `predictions/MANIFEST.json` are immutable; zero calls to The Odds API in development, tests, offline audits, or PIT capture; model changes require passing the pre-registered paired log-loss gate; merges happen only on Jesús's explicit order.
- **Moat and craft:** The timestamped PIT archive and immutable frozen `predictions/` ledger are the project's moat. UI stays pure HTML/CSS under `DESIGN.md` and `.cursor/rules/antislop.mdc` (no em/en dashes, no animated backgrounds, zero JS framework). Note: `ensemble.margin_home` in 2026 weeks 11-12 carries weights `[1, 0, 0, 0, 0]` (`docs/CONTRACT.md:61`) and must never be presented as an independent model margin.
- **Roles and branch rules:** Jesús is the sole decision maker. Neon orchestrates phase prompts; Astra audits commits, workflows, and statistics; Grok Bot and Cursor run repo/site work; Antigravity runs self-contained branches with heavy tests and offline audits. One executor per branch; parallel branches must touch disjoint files (`docs/HANDOFF.md` is the only shared file, updated on functional PRs without merge SHAs or author attribution). Every functional PR passes `ruff check .`, `ruff format --check .`, `pytest -q`, `ensemblitz site && python scripts/check_site.py`, `python scripts/validate_outputs.py --site site/_build`, `python scripts/verify_integrity.py --base-ref origin/main`, and `python scripts/check_baseline.py --ref origin/main` (`+0.0000`).

## 2. Live Operational Checks

No code changes are attached to these checks unless an operational failure is observed:

1. **Saturday 2026-12-05 catch-up cron (`#23`): PASS.** Scheduled `weekly.yml` run `47544881433` pushed commit `aeea640` (`2026-12-05T16:58:04Z`, following Friday run `ad3f004`), writing `predictions/2026/week13/20261205T165645Z.json` and updating `predictions/MANIFEST.json` and `reports/odds/2026_week13.*` with `0` diffs in `results/2026/week11.json`, `results/2026/week12.json`, or `results/summary.*`. This confirms zero empty commits and validates the `#42` ULP float-jitter guard in production.
2. **Week 13 close: PASS (ledger).** `results/2026/week13.json` grades all 14 games (`headline` `model_only` on every row). `results/2026/week11.json` and `results/2026/week12.json` last changed at `79c101f`. Week 14 first snapshot is `predictions/2026/week14/20261208T191002Z.json` (commit `88426cc`, 2026-12-08). Homepage Proof Strip and History rendering were not re-opened in this docs reconcile.
3. **Week 14 first live `pit.v1` capture: PASS (ledger).** First file `pit/2026/week14/starting_qb/20261208T191121Z.jsonl` (`captured_at_utc` `2026-12-08T19:11:21Z`, `schema_version` `pit.v1`) is before the first Week 14 kickoff `2026-12-11T01:15:00Z`. Later Week 14 captures exist under `pit/2026/week14/`. Artifact-upload logs were not re-opened in this docs reconcile.
4. **Week 14 close: PASS (ledger).** `results/2026/week14.json` grades all 15 games. Three Week 14 prediction snapshots are on `main`.
5. **Week 15, three intra-week captures: PASS (ledger).** Prediction snapshots `predictions/2026/week15/20261216T024149Z.json`, `20261219T005907Z.json`, and `20261219T135802Z.json`. Matching PIT weather files at `20261216T024330Z`, `20261219T010027Z`, and `20261219T135921Z`. `results/2026/week15.json` grades all 16 games (commit `3790b90`, 2026-12-22).
6. **Week 16 live: published.** Snapshot `predictions/2026/week16/20261222T144132Z.json` (16 games, first kickoff `2026-12-25T01:15:00Z`). PIT `starting_qb` and `weather` written at `20261222T144230Z`; injury status `unavailable` on that attempt (`pit/2026/execution_log.jsonl`).

## 3. Authorized Next Work

Ordered strictly by priority. Do not start a lower-priority item whose entry gate is still open.

### Priority 1: Controlled PBP vintage adoption

Complete on `main` (`#57`). `reports/baseline_components.parquet`, `reports/pbp_closed_hashes.json`, and later offline audits share vintage `nflverse-pbp-2015-2025-2ba7582de4753104`. `P3.x` is unblocked on `main` from this gate. E2 (`#38`) and P3.1 (`#43`) remain immutable under the prior vintage `nflverse-pbp-2015-2025-af7d6ab19259fb2a`.

- **Phase A (isolated parity report, read-only): complete (`#52`).** Limited GO to propose Phase B only. Observed vintage `nflverse-pbp-2015-2025-2ba7582de4753104` is not the prior reference `af7d6ab19259fb2a`. `market_*`, `elo_*`, and `kf_*` have `max_abs = 0`. `ensemble` was `unavailable`. `lgbm_*` moved on every cached game, including seasons whose PBP bytes match the e2 files. Details: `docs/audit/pbp-vintage-phase-a.md`.
- **Phase B prep (read-only attribution audit): complete (`#54`).** 2015-2025 is the mandatory pin range. Real `Ensemble` passed `origin/main` tolerances: `ens` log loss `0.611250` to `0.611081`, Brier `0.211653` to `0.211564`; `model_only` log loss `0.634397` to `0.633669`, Brier `0.221678` to `0.221341`; bit-exact `market`/`elo`/`kf`. Schedules SHA differed and was not cell-diffed. Report: `docs/audit/pbp-vintage-phase-b-prep.md`.
- **Phase B (cache and manifest adoption): complete (`#57`).** Adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104`. Cache and `reports/pbp_closed_hashes.json` were written only after diagnostics and the gate passed. `check_baseline.py --full --ref origin/main` exited 0 with closed seasons 2015-2025 hashed. Report: `docs/audit/pbp-vintage-phase-b.md`. This adoption is current code, environment, and data, not a PBP-only attribution.

### Priority 2: PIT consumers (`P4.3b`) and weather temporal-validity audit

Per-attempt capture outcomes already land in `pit/<season>/execution_log.jsonl` (`#47`) and `pit/unresolved_execution_log.jsonl` (`#49`). Decision: if a later consumer needs more status fields, extend `execution_log.jsonl`. Do not add a second PIT status manifest.

- **`P4.3a` (static `/feed.xml` RSS): complete (`#55`).** `/feed.xml` (Spanish) and `/en/feed.xml` (English), one item per published week, newest first, with autodiscovery in each page head. Email alerts remain out of scope (no backend or secrets on static GitHub Pages).
- **`P4.3b` (scoped PIT timeline for `starting_qb` and `weather`):** next.
  - *Entry gate:* `>= 2` live PIT weeks with multi-capture cadence. Week 14 and Week 15 already store more than one `starting_qb` or `weather` capture. Each displayed value carries a captured-at timestamp from the PIT record. Defer the `injury` timeline until `>= 2` multi-capture weeks exist for injury (Week 14 has one injury file; Week 15 has two).
  - *Exit gate:* same site checks as `P4.3a`. `site/build.py` stays formatting-only. An omitted JSONL file is not medical clearance (`docs/CONTRACT.md`; status comes from `execution_log.jsonl`).
- **Weather temporal-validity and train/serve consistency audit** (separate from parked `P3.4`):
  - *Entry gate:* `#50` report on `main`.
  - *Scope:* Read-only. `#50` measured outdoor missing weather at `56.6%` in 2026 vs `5.9%` in 2015-2025, and classified nflverse `temp`/`wind` as observations with unknown pre-game timestamp provenance. This audit asks whether historical fills and 2026 default serving are temporally valid for Tuesday inference, and whether train and serve see the same weather contract. It does not fit a weather model and does not authorize `P3.4`.
  - *Exit gate:* Written findings with sources. Zero `src/` change unless a later PR is separately authorized.
- **Post-4-to-6-week PIT checkpoint:**
  - *Scope:* Read-only PIT data quality, schema, and coverage audit only. Live capture started in Week 14 (2026-12-08). Explicitly **not** a `src/` model-wiring gate (`64-96` games lack statistical power for paired log-loss gating; any PIT-backed modeling moves to 2027).
- **`P2c` (dual-track pre-kickoff freeze):** remains gated on an explicit contract/schema design review. Capture status is already in `execution_log.jsonl`.

### Priority 3: Conditioned `P3.2` team unit strength

- **Entry gate (all three required before running any model fit):**
  1. Priority 1 Phase B is merged on `main` (`#57`; adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104`). This gate is closed.
  2. A read-only feature-overlap and residual audit documents which team-unit EPA and success-rate features LightGBM already consumes (`src/ensemblitz/features/build.py`) and quantifies the remaining `#40` `MODEL_ONLY`-vs-market excess log loss outside the `42.8%` realized QB-change slice.
  3. A single pre-registered design with a closed arm menu is approved before execution.
- **Exit / adoption gate (same rule as `#43`):** Evaluated on `n = 2,133` games (2018-2025) on the adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104` with `inputs_clean_at_run: true`, isolated from market columns, using the 2-week stratified block bootstrap (`10,000` reps, seed `20260`). A `src/` follow-up PR is authorized only if an arm achieves **both** unadjusted 95% CI upper bound strictly `< 0.0000` **and** Holm-Bonferroni adjusted `p < 0.05` across pre-registered arms, with a week-`W` walk-forward non-leakage test. Otherwise close as NO-GO with zero `src/` changes.

## 4. Parked / Dropped

Do not re-open any item below without new empirical evidence or an explicit scope change from Jesús:

- **`P3.3` rest, short weeks, and travel features (dropped):** Rest, travel, timezone shift, and roof/dome already enter `src/ensemblitz/features/build.py:148-168`, and `#40` (`docs/audit/model-only-error-decomposition.md`) showed short-week games carry only `9.0%` of excess log loss while rest-advantage buckets match the overall baseline loss.
- **`P3.0a` (`E1` market-anchored blend) and `P3.4` weather modeling (blocked / parked to 2027):** `P3.0a/E1` is blocked by contract because `pit.v1` archives keyless nflverse and Open-Meteo sources only and includes no pre-kickoff odds feed (`docs/CONTRACT.md`), while historical `baseline.py` uses closing lines without pre-kickoff timestamps. `P3.4` weather modeling awaits a full-season PIT forecast archive in 2027. The Priority 2 weather temporal-validity audit is a separate read-only check and does not unpark `P3.4`. `P2c` remains gated on an explicit contract/schema design review.
- **Further QB valuation or `DecayedMean` hyper-parameter tweaks (parked):** Closed after `#43` (`P3.1` NO-GO across replacement priors and continuity features; oracle-vs-carry-forward starter gap `+0.0035` exceeds every rating-form effect). Re-evaluate only with multi-season live pre-kickoff starter/inactive PIT data.
- **`success_rate` in `predict.py` (opportunistic only):** Do not open a standalone PR; include only alongside a future substantive `predict.py` and `schemas/predictions.v1.schema.json` revision.
- **Deferred site extras (parked):** Matchup Card v2 (pressure, explosives, third down, red zone, pace, and coverage shell require a prior data-source and license audit), CSV/JSON download exports, and a copyable verification UI block.
- **`P4.4` play-by-play / drive simulator (offseason only, explanation layer only):** Ineligible as a prediction model (`reports/PBP_SIM.md`, `+0.0130` log-loss delta); parked until after Week 18 strictly as an optional game-page explainer.
- **Permanent exclusions:** `E3` probability recalibration (`docs/audit/pr5b-calibration-experiment.md`), parlays, a Rust rewrite, and ingesting news from X.
- **Repository token renewal:** `ENSEMBLITZ_GITHUB_TOKEN` (fine-grained PAT scoped to this repository) expires `2027-02-26`; renew before expiry.
