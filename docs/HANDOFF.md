# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

`feat: two-level discrepancy warning for gaps of 10 points or more` (P2a). Week cards and game pages state that the market is historically more accurate on gaps of 10 points or more, with figures read from `DISCREPANCY_10PP_HISTORY`. Adds semantic state tokens (`--hit`, `--miss`, `--warn`, `--mkt`, `--model`) with contrast pairs in `scripts/check_site.py`. No model, snapshot or ledger change.

## Last weekly publication

`79c101f`, automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Week 12 snapshot `predictions/2026/week12/20261128T124938Z.json`.

## Active phase

**P2a. Two-level discrepancy warning (UI).** The week-12 grading gate passed on 2026-12-03. Wave 1 runs in parallel on disjoint files: P2a, P2b.1 and P2b.2a. Still pending: the Saturday 2026-12-05 catch-up cron check (GitHub #23), which closes P0.

## Next authorized phases

- Wave 1, in parallel on disjoint files: **P2b.1. `kf_params` provenance audit** (Antigravity) next to P2a. Neither waits for the Saturday 2026-12-05 cron check.
- **P2b.2a. PIT capture contract** may start Wednesday 2026-12-02 in parallel (disjoint files). **P2b.2b. Isolated `pit` job** follows, with `needs: predict` and `predict` left byte-identical. Both land before Thursday 2026-12-10 so PIT archives from week 14.
- Mid-December, in parallel: **P4.1. Extend the existing track-record page** and a homepage proof strip (Cursor; official frozen record is 2026 weeks 11-12 onward only, never the 2018-2025 backtest) and **P3.0b. E2 margin-model audit** (Antigravity, offline). **P4.2. Season projection** follows P4.1 and is new scope (standings and NFL tiebreakers, or a documented simplification, before publishing playoff odds).
- Then **P3.1. QB valuation**, **P3.2. Team unit strength**, and **P3.3. Rest/travel features** (Antigravity, same log-loss gate). **P4.3. Intra-week movement and RSS/Atom** (Cursor) once P2b.2 has at least two weeks of PIT. Email alerts are out of scope.
- Deferred until timestamped PIT data accumulates (>=4-6 weeks): **P3.0a (E1 market-anchored blend)** and **P3.4 weather**. **E3 recalibration** is dropped. **P4.4. Drive/PBP simulator** is offseason, explanation layer only.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then. It replaced the token that was due to expire on 2026-12-17.

Last updated: 2026-12-03
