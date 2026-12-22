# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#65**, `feat(site): display-only Matchup Card v2 lagged PBP rates` (last `src/` change; live on `game.html`). GitHub **#64**, `diag: Matchup Card v2 data-source, license, and signal audit (read-only)`. GitHub **#63**, `diag: offline weather feature ablation under the adopted PBP vintage`. GitHub **#61**, `fix(pit): add per-game execution log lists, Open-Meteo 429 retry/backoff, and step summary warnings`.

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` (adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104`, `docs/audit/pbp-vintage-phase-b.md`); E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage. Before publishing Week 17+, regenerate `src/ensemblitz/site/matchup_v2_counts.json` with completed PBP through Week 16 (and similarly before Week 18) or Matchup Card v2 omits incomplete weeks.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-15 and live week-16 snapshot `predictions/2026/week16/20261222T144132Z.json`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#65** is on `main`: offline weather ablation (**#63**, NO-GO to production changes; `temp`/`wind` kept provisionally and historical PFR lookahead recorded as known technical debt that future PIT does not retroactively fix), matchup signals audit (**#64**, NO-GO to `P3.2b` and CC BY-SA families `true pressure`, `man/zone`, `coverage shell`, `blitz`; display-only GO for 5 CC BY 4.0 PBP families), and Matchup Card v2 (**#65**). `run_capture` logs per-game `unchanged_game_ids`/`empty_game_ids`, retries Open-Meteo 429 with bounded backoff (aborting if `Retry-After > 30 s`), and posts sanitized fail-soft warnings to `$GITHUB_STEP_SUMMARY`. `P3.1` (#43), `P3.2` redundant family (#58), `P3.2b` (#64), and weather ablation (#63) are NO-GO; `P3.0b` / E2 (#38) is FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Operational maintenance before Week 17+:** regenerate `src/ensemblitz/site/matchup_v2_counts.json` with PBP through Week 16 so Matchup Card v2 renders with complete lagged coverage.
2. **PIT follow-ups:** post-4-to-6-week read-only PIT data-quality/coverage checkpoint; `injury` timeline waits for `>= 2` multi-capture weeks; `P2c` stays gated on an explicit contract/schema design review.
3. **Parked until 2027 / offseason:** `P3.4` weather modeling, `P3.0a/E1`, further QB valuation, and `P4.4` explainer simulator.

## Site

Direction A is live (IBM Plex Sans, Paper Mono, cobalt vs slate, games-first pages, `<details>` metric cards, `/metodo` glossary anchors, pure-CSS EPA bars, optional `app.js`/`theme.js`, bilingual `404.html`, static RSS at `/feed.xml` and `/en/feed.xml` with strict `:week:` `<guid>` check). `game.html` renders both a read-only PIT timeline (`starting_qb` + `weather` with per-source timestamps and Open-Meteo CC BY 4.0 credit; `injury` deferred) and display-only Matchup Card v2 (5 CC BY 4.0 PBP families, zero new JS, offline via `src/ensemblitz/site/matchup_v2_counts.json`, strict full-coverage omission, independent contract in `docs/CONTRACT.md`).

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-22
