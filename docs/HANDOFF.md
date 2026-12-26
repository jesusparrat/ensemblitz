# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#76**, `feat(site): playoffs win/loss swing chart, cutoff-only stakes context and PR #75 cleanups`. GitHub **#75**, `feat(site): Tale of the Tape Matchup Card v2, radar-card link and Paper Mono spacing`. GitHub **#74**, `feat(site): PR 1b-1 design rules, 32 team accents, and blend heading fix`. GitHub **#73**, `Add week radar and LightGBM waterfall charts`. GitHub **#72**, `chore: automate weekly Matchup Card v2 count refresh`.

## Maintenance

`scripts/check_baseline.py --full` pins closed-season PBP hashes for 2015-2025 in `reports/pbp_closed_hashes.json` (adopted vintage `nflverse-pbp-2015-2025-2ba7582de4753104`, `docs/audit/pbp-vintage-phase-b.md`); E2 (**#38**) and P3.1 (**#43**) stay immutable under the prior vintage. `weekly.yml` runs an isolated fail-soft `matchup` job (**#72**, `scripts/refresh_matchup_v2_counts.py --fail-soft`) that rebuilds `src/ensemblitz/site/matchup_v2_counts.json` from fully completed `REG` weeks without touching predictions, attestations, or The Odds API.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games. Live `main` has graded weeks 13-16 and week-16 prediction snapshots under `predictions/2026/week16/`. Week 15 stored 3 intra-week prediction snapshots. Automated `[skip ci]` runs do not modify this file.

## Active phase

Work through GitHub **#76** is on `main`: automated weekly Matchup Card v2 count refresh (**#72**), week radar and LightGBM waterfall/blend charts with WCAG tooltips (**#73**), PR 1b-1 design rules with 32 curated team accents and CI contrast gates (**#74**), Tale of the Tape Matchup Card v2 and radar-card link (**#75**), and playoffs win/loss swing chart plus cutoff-only approximate stakes context (**#76**). Prior audits (**#67**-**#70**): Matchup Card v2 refresh CLI (**#67**), `README.md` reconciliation and `/metodo` `#changelog` (**#68**), playoff-leverage audit (**#69**, Display-only GO, Modeling NO-GO), and 14 wild-card audit (**#70**, frozen baseline untouched). Closed NO-GO lines: `P3.1` (#43), `P3.2` redundant family (#58), weather ablation (#63), `P3.2b` (#64), playoff-leverage modeling (#69); `P3.0b` / E2 (#38) is FAIL.

## Next authorized phases

Ordered with entry and exit gates in `docs/ROADMAP.md`:
1. **PIT follow-ups:** post-4-to-6-week read-only PIT data-quality/coverage checkpoint; `injury` timeline waits for `>= 2` multi-capture weeks; `P2c` stays gated on an explicit contract/schema design review.
2. **Post-2026 / offseason:** versioned v2 baseline scoring `game_type == "REG"` only (**#70**), `P3.4` weather modeling, `P3.0a/E1`, further QB valuation, and `P4.4` explainer simulator.

## Site

Direction A is live (`IBM Plex Sans`, `Paper Mono`, cobalt vs slate, games-first pages, `<details>` metric cards, `/metodo` and `/en/method` glossary anchors plus `#changelog` NO-GO summary, pure-CSS EPA bars, optional `app.js`/`theme.js`, bilingual `404.html`, static RSS at `/feed.xml` and `/en/feed.xml` with strict `:week:` `<guid>` check). `week.html` adds the HTML/CSS week radar (**#73**, linked to game cards in **#75**); `game.html` renders the LightGBM SHAP waterfall and stack blend bars (**#73**), read-only PIT timeline (`starting_qb` + `weather`, Open-Meteo CC BY 4.0 credit; `injury` deferred), and Tale of the Tape Matchup Card v2 (**#75**, automated counts via **#72**). Curated 32-team franchise accents (`--tm`, `--tm-ink`) carry light/dark CI contrast gates (**#74**). `playoffs.html` adds the win/loss swing chart and cutoff-only approximate stakes context (**#76**, `game.html` and `week.html` surface the cutoff-only caveat).

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then.

Last updated: 2026-12-26
