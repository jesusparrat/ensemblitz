# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#68**, `docs(site): refresh README and add /metodo NO-GO changelog` (last `src/` change; live on `/metodo` and `/en/method`). GitHub **#70**, `diag(baseline): read-only audit of 14 wild-card games in baseline cache`. GitHub **#69**, `diag: offline playoff-leverage audit of late-season MODEL_ONLY error`. GitHub **#67**, `chore(site): add reproducible script to refresh Matchup Card v2 counts`.

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` (adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104`, `docs/audit/pbp-vintage-phase-b.md`); E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage. Before publishing Week 17+, run `scripts/build_matchup_v2_counts.py --season 2026 --through-week 16 --out src/ensemblitz/site/matchup_v2_counts.json` (and `--through-week 17` before Week 18) or Matchup Card v2 omits incomplete weeks.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-15 and live week-16 snapshot `predictions/2026/week16/20261222T144132Z.json`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#70** is on `main`: reproducible Matchup Card v2 refresh script (**#67**, offline tests), `README.md` 2,133 vs 2,119 reconciliation plus bilingual `#changelog` NO-GO summary (**#68**), read-only playoff-leverage audit (**#69**, Display-only GO as approximate context, Modeling NO-GO; H1 `+0.0347`, H2 `-0.0290` driven by `eliminated_no_stakes`, H3 `+0.0766` `p < 0.0001`), and read-only 14 wild-card audit (**#70**, genuine 2018-2020 `WC` rows 4+4+6, 122 non-`REG` rows kept in cache/training, deltas vs market unchanged `+0.0240` vs `+0.0241` and `+0.0014` vs `+0.0014`, frozen baseline untouched). Closed NO-GO lines: `P3.1` (#43), `P3.2` redundant family (#58), weather ablation (#63), `P3.2b` (#64), playoff-leverage modeling (#69); `P3.0b` / E2 (#38) is FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **Operational maintenance before Week 17/18:** run `scripts/build_matchup_v2_counts.py --season 2026 --through-week 16` before Week 17 publication (and `--through-week 17` before Week 18) to refresh `src/ensemblitz/site/matchup_v2_counts.json`.
2. **Optional display-only site PR:** approximate Playoff Stakes / Rest-Risk flag from **#69** (GO for display-only context, not official clinch/elimination).
3. **PIT follow-ups:** post-4-to-6-week read-only PIT data-quality/coverage checkpoint; `injury` timeline waits for `>= 2` multi-capture weeks; `P2c` stays gated on an explicit contract/schema design review.
4. **Post-2026 / offseason:** versioned v2 baseline scoring `game_type == "REG"` only (**#70**), `P3.4` weather modeling, `P3.0a/E1`, further QB valuation, and `P4.4` explainer simulator.

## Site

Direction A is live (IBM Plex Sans, Paper Mono, cobalt vs slate, games-first pages, `<details>` metric cards, `/metodo` and `/en/method` glossary anchors plus `#changelog` NO-GO summary, pure-CSS EPA bars, optional `app.js`/`theme.js`, bilingual `404.html`, static RSS at `/feed.xml` and `/en/feed.xml` with strict `:week:` `<guid>` check). `game.html` renders a read-only PIT timeline (`starting_qb` + `weather`, Open-Meteo CC BY 4.0 credit; `injury` deferred) and display-only Matchup Card v2 (5 CC BY 4.0 PBP families, zero new JS, offline via `src/ensemblitz/site/matchup_v2_counts.json`, strict full-coverage omission, independent contract in `docs/CONTRACT.md`).

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-23
