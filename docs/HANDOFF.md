# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#29**, `fix: restore week table layout by fixing grid-template-areas`. Corrects a typo in `.game` grid-template-areas that stacked week-card content in the margin column on viewports wider than 640px.

## Last weekly publication

`b80f41e` (2026-11-28T12:50:27Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Week 12 snapshot `predictions/2026/week12/20261128T124938Z.json`.

## Active phase

**P0. Week-12 close audit (read-only).** Pre-close checks passed on 2026-11-28. Still pending:

- Week-12 grading of the Sunday and Monday games, including the outcome-band rank. Tuesday 2026-12-01.
- Saturday catch-up cron (GitHub #23) proven not to create empty commits. First fire Saturday 2026-12-05 (week 13).

## Next authorized phases

- After the Tuesday 2026-12-01 week-12 grading passes, Wave 1 may run in parallel on disjoint files: **P2a. Two-level discrepancy warning** (UI, Cursor) and **P2b.1. `kf_params` provenance audit** (Antigravity). They do not wait for the Saturday 2026-12-05 cron check, which closes P0 in parallel and blocks neither.
- **P2b.2a. PIT capture contract** may start Wednesday 2026-12-02 in parallel (disjoint files). **P2b.2b. Isolated `pit` job** follows, with `needs: predict` and `predict` left byte-identical. Both land before Thursday 2026-12-10 so PIT archives from week 14.
- Mid-December, in parallel: **P4.1. Extend the existing track-record page** and a homepage proof strip (Cursor; official frozen record is 2026 weeks 11-12 onward only, never the 2018-2025 backtest) and **P3.0b. E2 margin-model audit** (Antigravity, offline). **P4.2. Season projection** follows P4.1 and is new scope (standings and NFL tiebreakers, or a documented simplification, before publishing playoff odds).
- Then **P3.1. QB valuation**, **P3.2. Team unit strength**, and **P3.3. Rest/travel features** (Antigravity, same log-loss gate). **P4.3. Intra-week movement and RSS/Atom** (Cursor) once P2b.2 has at least two weeks of PIT. Email alerts are out of scope.
- Deferred until timestamped PIT data accumulates (>=4-6 weeks): **P3.0a (E1 market-anchored blend)** and **P3.4 weather**. **E3 recalibration** is dropped. **P4.4. Drive/PBP simulator** is offseason, explanation layer only.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then. It replaced the token that was due to expire on 2026-12-17.

Last updated: 2026-11-28
