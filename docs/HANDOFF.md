# Shared state handoff

Short, factual status of `main`. This is the shared state entry point for agents. Update it in every functional PR before merge. Automated `weekly.yml` commits never modify this file. Keep it to 40 lines or fewer. Never write merge SHAs, author attribution, or self-references to the PR being merged; refer to PRs by number and title.

## Last functional merge

GitHub **#42**, `fix(grade): skip rewriting graded weeks that differ only by float jitter`. Wave P4 is complete; `grade.py` no longer rewrites a graded week whose only change is float jitter within 1e-12 (or a run timestamp).

## Maintenance

`scripts/check_baseline.py --full` now prints per-column drift with the worst cell, and compares per-season closed-season PBP hashes against `reports/pbp_closed_hashes.json` to flag an upstream nflverse EPA revision. The manifest has no seasons pinned yet. `reports/baseline_components.parquet` is unchanged; adopting revised EPA stays a separate documented PR.

## Last weekly publication

`79c101f` (2026-12-02T03:45:14Z), automated `weekly.yml` commit: `chore: weekly predictions and results [skip ci]`. Graded all 16 week-12 games and published week-13 snapshot `predictions/2026/week13/20261202T034349Z.json`.

## Active phase

**P4.1 is closed.** **P3.1 (QB valuation offline experiment) is complete: NO-GO.** Three pre-registered arms (replacement-level prior with k = 200, the same with k = 100, and the prior plus pre-game QB continuity features) were run in one single-PBP-vintage harness against the production QB pipeline. None passes the n = 2,133 gate: the largest improvement is -0.0002 and every unadjusted 95% CI upper bound is above zero (+0.0005 to +0.0008); Holm p = 1.0000; none survives the prior-game carry-forward starter baseline. The oracle-versus-carry-forward control gap (+0.0035) exceeds every arm effect. No `src/` change (`docs/audit/p3-1-qb-valuation.md`). **P3.0b (E2 margin-model offline audit) is complete: FAIL** on the primary win log-loss gate (candidate minus production -0.0005, 95% CI [-0.0034, +0.0023], 2133 games; `docs/audit/e2-margin-model.md`). No `src/` change is warranted. **P2b.2 (P2b.2a capture contract and P2b.2b isolated `pit` job) is complete and active from Week 14 forward.** P0 closed (PASS) on 2026-12-03. P2b.1 (`kf_params` provenance audit) is complete: no leakage found in walk-forward logic (2018 to 2026 reproduce bit-exactly, original snapshot uncertified); 2015 to 2017 are undocumented defaults that feed 2016 to 2017 ensemble warm-up (`docs/audit/kf-params-provenance.md`). **P4.2 (season projection) adds a deterministic 10,000-trial Monte Carlo of the remaining regular season** (`src/ensemblitz/playoffs.py`, seed 20260, offline, no odds): locked results, frozen model-only probabilities for the first unplayed week, Elo plus home field afterwards, simplified NFL tiebreakers stated on the page. It feeds the Playoffs page and the playoff-leverage strip on the current week page, and changes no prediction, pick or baseline figure. The Saturday 2026-12-05 catch-up cron check (GitHub #23) is an independent operational check.

## Next authorized phases

- **P3.2. Team unit strength** and **P3.3. Rest/travel features** (Antigravity, same log-loss gate; the error decomposition in `docs/audit/model-only-error-decomposition.md` did not support P3.3). **P4.3. Intra-week movement and RSS/Atom** (Cursor) once P2b.2 has at least two weeks of PIT. Email alerts are out of scope.
- Deferred until timestamped PIT data accumulates (>=4-6 weeks): **P3.0a (E1 market-anchored blend)** and **P3.4 weather**. **E3 recalibration** is dropped. **P4.4. Drive/PBP simulator** is offseason, explanation layer only.

## Token

`ENSEMBLITZ_GITHUB_TOKEN` is a fine-grained PAT scoped to this repo. It expires 2027-02-26. Renew it before then. It replaced the token that was due to expire on 2026-12-17.

Last updated: 2026-12-03
