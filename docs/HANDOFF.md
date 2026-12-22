# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#61**, `fix(pit): add per-game execution log lists, Open-Meteo 429 retry/backoff, and step summary warnings` (last `src/` change). GitHub **#60**, `feat(site): P4.3b PIT timeline for starting QB and weather`. GitHub **#59**, `diag: weather temporal-validity and train/serve audit (read-only)`. GitHub **#58**, `diag: P3.2 Entry Gate 2 feature-overlap and residual audit`.

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` and writes the cache only after diagnostics and the gate pass. Adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104` (`docs/audit/pbp-vintage-phase-b.md`). E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage. `P3.x` is unblocked on `main` from the Phase B gate.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-15 and live week-16 snapshot `predictions/2026/week16/20261222T144132Z.json`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#61** is on `main`, including P3.2 Entry Gate 2 (**#58**, NO-GO for the redundant `pass`/`rush`/`success` unit family only), weather temporal-validity audit (**#59**), P4.3b PIT timeline (**#60**), and PIT hardening (**#61**). `run_capture` appends `pit/<season>/execution_log.jsonl` (`written` and `unchanged` rows carry `unchanged_game_ids` and `empty_game_ids`), Open-Meteo 429 retries use bounded backoff (aborting if `Retry-After > 30 s`), and `weekly.yml` posts sanitized fail-soft warnings to `$GITHUB_STEP_SUMMARY`. A second PIT status manifest is not planned. `P3.1` (#43) remains NO-GO. `P3.0b` / E2 (#38) remains FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Pre-registered offline `temp`/`wind` ablation** (Arm A without `temp`/`wind` vs Arm B with `58 F / 7 mph` imputation on the adopted vintage; `P3.4` stays parked).
2. **Data-source/license and orthogonal-signal audit for Matchup Card v2 / possible P3.2b** (the `#58` NO-GO applies only to the redundant `pass`/`rush`/`success` unit family, not the entire P3.2 line).
3. **PIT follow-ups:** `injury` timeline waits for `>= 2` multi-capture weeks; `P2c` stays gated on an explicit contract/schema design review.

## Site

Playoff coverage uses `proj.cutoff_week` and ingested games; the record separates earliest pre-kickoff publication from grading time; 2026 log loss names the model alone; week-page market is pre-game consensus while record market is the saved pick line; method pages note 2026 weather defaults with no repo paths; `404.html` is bilingual and excluded from `sitemap.xml`; empty success-rate rows are omitted. Static RSS 2.0 lives at `/feed.xml` and `/en/feed.xml` with autodiscovery and strict `:week:` `<guid>` validation in `check_feed()`. Direction A is live (IBM Plex Sans, Paper Mono, cobalt vs slate, games-first pages, `<details>` metric cards, `/metodo` glossary anchors, pure-CSS EPA bars; optional `app.js`/`theme.js`). `game.html` renders a read-only PIT timeline for `starting_qb` and `weather` with per-source captured-at timestamps and Open-Meteo CC BY 4.0 credit (`injury` deferred until `>= 2` multi-capture weeks).

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-22
