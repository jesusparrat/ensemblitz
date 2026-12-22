# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#57**, `feat(baseline): adopt 2015-2025 PBP vintage cache and hash manifest`. GitHub **#56**, `feat(site): Direction A visual system, metric explanations, and progressive enhancement` (last `src/` change; Direction A live). GitHub **#55**, `feat: P4.3a static RSS 2.0 feed (/feed.xml)`. GitHub **#54**, `diag: Phase B PBP vintage attribution prep (read-only)`.

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` and writes the cache only after diagnostics and the gate pass. Adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104` (`docs/audit/pbp-vintage-phase-b.md`). E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage. `P3.x` is unblocked on `main` from the Phase B gate.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-15 and live week-16 snapshot `predictions/2026/week16/20261222T144132Z.json`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#57** is on `main`, including Phase B prep (**#54**), RSS (**#55**), and Direction A (**#56**). `run_capture` appends `pit/<season>/execution_log.jsonl` (`written`, `unchanged`, `failed`, `unavailable`, `skipped`, `post_kickoff`). If `infer_week` fails before `run_capture`, one `failed` line goes to `pit/unresolved_execution_log.jsonl`. A second PIT status manifest is not planned. `P3.1` (#43) remains NO-GO. `P3.0b` / E2 (#38) remains FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Weather temporal-validity and train/serve consistency audit**, separate from parked `P3.4` (`#50`: 2026 outdoor missing weather `56.6%` vs `5.9%` in 2015-2025; nflverse `temp`/`wind` lack a pre-game timestamp).
2. **P4.3b** scoped PIT timeline for `starting_qb` and `weather` with captured-at timestamps. **P4.3a** (`#55`) is merged. Injury timeline waits for `>= 2` multi-capture weeks. `P2c` stays gated.
3. **Priority 3 - Conditioned P3.2** after the LightGBM overlap plus non-QB `#40` residual audit and a pre-registered design. Phase B no longer blocks this gate.

## Site

Playoff coverage uses `proj.cutoff_week` and the games that projection ingested. The record shows earliest pre-kickoff publication separately from grading time. The 2026 log loss label names the model alone. Week-page market is the pre-game consensus; the record market is the line saved with the pick. Method pages state that 2026 weather columns use default values and print no repository paths. One root `404.html` is bilingual and absent from `sitemap.xml`. A success-rate row is omitted when every cell is `n/d` or `n/a`. Static RSS 2.0 lives at `/feed.xml` (Spanish) and `/en/feed.xml` (English), one item per published week, newest first, with autodiscovery in each page head. Direction A is live: IBM Plex Sans and Paper Mono, cobalt for the model and slate for the market, games-first week pages, native `<details>` metric cards, glossary anchors on `/metodo`, and pure-CSS EPA bars. Optional `app.js` and `theme.js` add filters, theme, copy-link and browser SHA-256; every page still reads without JavaScript.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-22
