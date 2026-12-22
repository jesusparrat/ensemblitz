# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#51**, `fix: method copy, duplicate metrics, and a root bilingual 404` (last `src/` change). GitHub **#49**, `fix(pit): audit infer_week failures in unresolved execution log`. GitHub **#52**, `diag: Phase A PBP vintage parity (read-only)`, closed Phase A with a limited GO (`docs/audit/pbp-vintage-phase-a.md`). GitHub **#50**, `diag: weather imputation in MODEL_ONLY (read-only)` (`docs/audit/weather-imputation.md`). GitHub **#47** (`feat: append a per-attempt pit execution log`) and **#48** (`fix(site): state playoff coverage, freeze time, and market source`) are on `main`.

## Maintenance

`scripts/check_baseline.py --full` (GitHub **#36**) prints per-column drift and checks closed-season PBP hashes against `reports/pbp_closed_hashes.json` (no seasons pinned; cache unchanged). Phase B waits on a read-only attribution prep audit: real `ensemble` path, `2015` warm-up check, and `schedules` isolation.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-15 and live week-16 snapshot `predictions/2026/week16/20261222T144132Z.json`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#52** is on `main`. `run_capture` appends `pit/<season>/execution_log.jsonl` (`written`, `unchanged`, `failed`, `unavailable`, `skipped`, `post_kickoff`). If `infer_week` fails before `run_capture`, one `failed` line goes to `pit/unresolved_execution_log.jsonl`. A second PIT status manifest is not planned; extend `execution_log.jsonl` if a later consumer needs more fields. `P3.1` (#43) remains NO-GO. `P3.0b` / E2 (#38) remains FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Priority 1 Phase B prep:** read-only attribution audit (real `ensemble` path, `2015` warm-up, `schedules` isolation) before regenerating the baseline cache. Blocks `P3.x`.
2. **Weather temporal-validity and train/serve consistency audit**, separate from parked `P3.4` (`#50`: 2026 outdoor missing weather `56.6%` vs `5.9%` in 2015-2025; nflverse `temp`/`wind` lack a pre-game timestamp).
3. **P4.3a** static `/feed.xml` RSS. **P4.3b** scoped PIT timeline for `starting_qb` and `weather` with captured-at timestamps. Injury timeline waits for `>= 2` multi-capture weeks. `P2c` stays gated.
4. **Priority 3 - Conditioned P3.2** after Phase B and the LightGBM overlap plus non-QB `#40` residual audit.

## Site

Playoff coverage uses `proj.cutoff_week` and the games that projection ingested. The record shows earliest pre-kickoff publication separately from grading time. The 2026 log loss label names the model alone. Week-page market is the pre-game consensus; the record market is the line saved with the pick. Method pages state that 2026 weather columns use default values and print no repository paths. One root `404.html` is bilingual and absent from `sitemap.xml`. A success-rate row is omitted when every cell is `n/d` or `n/a`. Step 0 visual direction is locked in `DESIGN.md` and is not yet implemented on the site.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-22
