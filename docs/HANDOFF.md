# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#33**, `feat: point-in-time capture contract pit.v1 (schema, package, CLI, tests, docs)`.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games and published week-13 snapshot `predictions/2026/week13/20261202T034349Z.json`.

## Active phase

**P2b.2 (P2b.2a capture contract and P2b.2b isolated `pit` job) is complete and active from Week 14 forward.** P0 closed (PASS) on 2026-12-03. P2b.1 (`kf_params` provenance audit) is complete: no leakage found in walk-forward logic (2018 to 2026 reproduce bit-exactly, original snapshot uncertified); 2015 to 2017 are undocumented defaults that feed 2016 to 2017 ensemble warm-up (`docs/audit/kf-params-provenance.md`). **P3.0b (E2 margin-model audit) is complete: FAIL on the primary win log loss gate** (candidate minus production -0.0005, 95% CI [-0.0034, +0.0023], 2133 games, one PBP vintage, 2-week block bootstrap, 10,000 reps, seed 20260). No `src/` change is warranted; the 11-band and legacy 7-band results are secondary and non-gating (`docs/audit/e2-margin-model.md`). The next authorized parallel phase is **P4.1**. The Saturday 2026-12-05 catch-up cron check (GitHub #23) is an independent operational check.

## Next authorized phases

- Mid-December: **P4.1. Extend the existing track-record page** and a homepage proof strip (Cursor; official frozen record is 2026 weeks 11-12 onward only, never the 2018-2025 backtest). **P4.2. Season projection** follows P4.1 and is new scope (standings and NFL tiebreakers, or a documented simplification, before publishing playoff odds).
- Then **P3.1. QB valuation**, **P3.2. Team unit strength**, and **P3.3. Rest/travel features** (Antigravity, same log-loss gate). **P4.3. Intra-week movement and RSS/Atom** (Cursor) once P2b.2 has at least two weeks of PIT. Email alerts are out of scope.
- Deferred until timestamped PIT data accumulates (>=4-6 weeks): **P3.0a (E1 market-anchored blend)** and **P3.4 weather**. **E3 recalibration** is dropped. **P4.4. Drive/PBP simulator** is offseason, explanation layer only.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then. It replaced the token that was due to expire on 2026-12-17.

Last updated: 2026-12-03
