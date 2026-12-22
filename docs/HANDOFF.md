# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#44**, `fix(tests): handle partial mid-week results in playoff and site tests` (tests only, zero `src/` change; a partial result record now fails with its `game_id`, and the week-page leverage test follows the projection cutoff week). Latest docs merge: GitHub **#45**, `docs(agents): scope and verification rules for agents`. Last `src/` change: GitHub **#42**, `fix(grade): skip rewriting graded weeks that differ only by float jitter`. Wave P4 (`#37`, `#39`, `#41`) is complete; `grade.py` skips rewriting a graded week whose only change is float jitter within `1e-12` or a run timestamp (validated live on the Saturday 2026-12-05 catch-up cron, GitHub **#23**).

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` and writes the cache only after diagnostics and the gate pass. Adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104` is current code + environment + data, not a PBP-only attribution (`docs/audit/pbp-vintage-phase-b.md`). E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games and published week-13 snapshot `predictions/2026/week13/20261202T034349Z.json` (subsequent automated `[skip ci]` runs refreshed week 13 without modifying this file).

## Active phase

All work through GitHub **#45** is closed on `main`; see reconciled `docs/ROADMAP.md` for the `#31`-#45 decision log, live Week 13 / Week 14 operational checks, and parked or dropped items. `run_capture` appends `pit/<season>/execution_log.jsonl` for every attempt (`written`, `unchanged`, `failed`, `unavailable`, `skipped`, `post_kickoff`). When `pit-capture` omits `--week` and `infer_week` fails before `run_capture`, one execution-level `failed` line with `source: infer_week` appends to `pit/unresolved_execution_log.jsonl` (`week: null`). `--fail-soft` still exits 0 when logging succeeds; a logging I/O error exits non-zero. Earlier captures are not backfilled. **P3.1 (GitHub #43, `audit: P3.1 QB valuation pre-registered offline experiment (NO-GO)`) is closed NO-GO on `main`** (`docs/audit/p3-1-qb-valuation.md`, zero `src/` change: best delta `-0.0002`, all unadjusted 95% CI upper bounds `> 0`, Holm `p = 1.0000`, none surviving the prior-game carry-forward starter baseline). **P3.0b / E2 (GitHub #38) is closed FAIL** (`-0.0005`, 95% CI `[-0.0034, +0.0023]`, zero `src/` change; `docs/audit/e2-margin-model.md`). **P2b.1 (#34)**, **P2b.2 (#33, #35)**, **#40** error decomposition, and **P4.1 / P4.2a / P4.2b (#37, #39, #41)** are complete.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Priority 1 - Controlled PBP vintage adoption:** Phase A (**#52**) and Phase B prep (**#54**) are on `main`. Phase B cache and 2015-2025 manifest for `nflverse-pbp-2015-2025-2ba7582de4753104` need `check_baseline.py --full` green. Blocks all future `P3.x` until that adoption is on `main`.
2. **Priority 2 - PIT consumers:** per-attempt outcomes are appended to `pit/<season>/execution_log.jsonl` (`written`, `unchanged`, `failed`, `unavailable`, `skipped`, `post_kickoff`). `P4.3` still waits on `>= 2` clean PIT weeks and a verified multi-snapshot cadence (else RSS-only). `P2c` stays behind that gate. The post-4-to-6-week PIT check is a quality/coverage audit only (modeling moves to 2027).
3. **Priority 3 - Conditioned P3.2 (team unit strength):** single pre-registered experiment only after Priority 1 and a LightGBM unit-feature overlap + non-QB `#40` residual audit (same `n = 2,133`, 2-week bootstrap, CI `< 0` and Holm `p < 0.05` gate as `#43`).

## Site

Playoff coverage uses `proj.cutoff_week` and the games that projection ingested, so a partial open week is named with the completed count. The record shows the earliest pre-kickoff publication separately from the results-file grading time. The 2026 log loss label names the model alone. The week page's market is the pre-game consensus; the record's market is the line saved with the pick. Method pages state that 2026 weather columns use default values and do not print repository paths. One root `404.html` carries Spanish and English, with links to `/` and `/en/`, and is absent from `sitemap.xml`. A success-rate row is omitted when every cell is `n/d` or `n/a`. Static RSS 2.0 lives at `/feed.xml` (Spanish) and `/en/feed.xml` (English), one item per published week, newest first, with autodiscovery in each page head. Direction A uses IBM Plex Sans and Paper Mono, cobalt for the model and slate for the market, games-first week pages, native `<details>` metric cards, glossary anchors on `/metodo`, and pure-CSS EPA bars. Optional `app.js` and `theme.js` add filters, theme, copy-link and browser SHA-256; every page still reads without JavaScript.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-22
