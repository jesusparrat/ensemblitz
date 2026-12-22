# PBP vintage Phase B adoption

Controlled execution of Phase B after the read-only prep in
`docs/audit/pbp-vintage-phase-b-prep.md` (GitHub **#54**). This page records the
cache and manifest that were written, the input hashes of that run, and the
acceptance gate. It does not rewrite E2 or P3.1.

## Verdict

**ADOPTED as current code + environment + data vintage**

The candidate cache and `reports/pbp_closed_hashes.json` were written only after
diagnostics, population checks, bit-exact `market`/`elo`/`kf`, and the
`origin/main` gate passed. Observed PBP byte vintage:
`nflverse-pbp-2015-2025-2ba7582de4753104`. This is not a PBP-only attribution:
`src/` after cache commit `5c91f79`, Python 3.12, `uv.lock`, schedules and
injuries all sit next to the PBP bytes. GitHub **#38** (E2) and GitHub **#43**
(P3.1) stay immutable and remain documented as run under the prior vintage
`nflverse-pbp-2015-2025-af7d6ab19259fb2a`.

## 1. Write-order fix

`scripts/check_baseline.py --full --write-pbp-manifest` now:

1. computes candidate hashes for `range(FIRST_SEASON, LAST_BACKTEST_SEASON + 1)`
   (2015-2025);
2. generates fresh components, then a second recompute for diagnostics;
3. runs `full_diagnostics`;
4. runs population, duplicate, scored-id SHA-256, bit-exact hard-parity and
   `gate_metrics` checks (`log_loss` tolerance 0.0015, `brier` tolerance 0.0007
   versus `origin/main`);
5. writes the candidate cache and manifest only if every check passes.

Offline tests in `tests/test_check_baseline.py` show that a failing diagnostic
or a failing gate leaves the previous cache and manifest bytes unchanged.

`--write-pbp-manifest` requires `--ref`.

## 2. Input provenance of this run

Recorded in `reports/pbp_closed_hashes.json` at write time.

- code commit: `30928e4729b46fe947c784aa32c022e0f28f9a48`
- PBP vintage: `nflverse-pbp-2015-2025-2ba7582de4753104`
- `reports/baseline_components.parquet` SHA-256:
  `d497500e3c47329fab0dd40ca1537a761b894af1a9ce3d25682f405cafdf358a`
- previous cache SHA-256:
  `b25826889c288cf0766b73ff52807c9036c845bbcbd99d27511b6dc2c50eecd6`
- `uv.lock` SHA-256:
  `8a8f898d1a905e71fe2fd9ba126da96b05b88b9d247a7dd68cb40f7f27112d5b`
- `models/kf_params.json` SHA-256:
  `dc2c3ee7f46589d37e0ca2538128d2e9b0db4fba00483db4bb4f9a672404a6bd`
- schedules SHA-256:
  `8e1e8f0c92348bd0168cd484343c29f883e557aa1a9c4780c98d4e7d76fdf815`
  (3300 rows)
- injuries SHA-256:
  `761182bd9ba7875b47a2ccb051d140c1045fe0ff957dbb7c5891f248d816b5d2`
  (65653 rows)
- Python: `3.12.3`
- lightgbm: `4.7.0`
- numpy: `2.5.5`
- pandas: `3.1.1`
- scikit-learn: `1.9.1`
- Odds API calls: 0
- download: `ensemblitz update` into `data/` (nflverse only)

The original write recorded `code_commit` `30928e4729b46fe947c784aa32c022e0f28f9a48`.
That committed manifest is unchanged by the later polish. `collect_input_provenance()`
now also records `git_working_tree_clean` from `git status --porcelain` and
`git_status_short` from `git status --short`, so a later write can prove whether
the tree was clean. After merging `origin/main` and applying that polish,
`git status --short` on this branch was empty.

Phase B prep recorded schedules
`59f09b86abb40d043a532ae67ed48a7dbbf4164e6a5edab0b7c0240f2bc627b7` and injuries
`560379465fb710a97c5fa937da27d2de991eac68b4cdf503f3d225596186af4c`. This run
downloaded later nflverse bytes. The injuries file now includes 2026 rows
(65653 versus 60788). `market`/`elo`/`kf` stayed bit-equal to the previous cache.

### PBP 2015-2025

Canonical content hash is `season_pbp_hash`. Schema hash is `schema_hash`.

| season | file SHA-256 | content hash | schema_hash | rows | bytes |
| --- | --- | --- | --- | --- | --- |
| 2015 | `8be9506f8179f16b55527c46aaa4e23243635597a2fa7da5b53b56daa4723936` | `cc425bb801a576a0adee6cd5a9c0d919cc8c7343e3ead31e7437f3ccf3b871bc` | `82accb216a792c15` | 48122 | 631716 |
| 2016 | `ec5918036ae021414a18e478793352709972ab355798fde5285590e5ebf1ee03` | `b432286790327a7e90d547ba2ebc3df9f274ba24bbddb3b06773c92fe0e9d3a5` | `82accb216a792c15` | 47651 | 615156 |
| 2017 | `4c740bda6d657b3abce4ff0176c1b15f44abf61e979eebdf1199bfeed1957cdc` | `963634488b683124a4763f3c5fc6102c5210721774b52778c647de9bc0436deb` | `82accb216a792c15` | 47245 | 611853 |
| 2018 | `aecf9d5e4271526ac98cc562fc02708e8d89e7ee9f63f8a4b903507812191e09` | `5d33e1162a436e7d44517706bce30c37347717ed9759d3be2e7091146ef196e6` | `82accb216a792c15` | 47109 | 608162 |
| 2019 | `2670687bd6510010923fc2f654d601ccf5ceff13abe1d02791244564a7c3fe42` | `e39aa5b0d07704e269cce11356c2ba260e7d76e299fc661d10cb9d5308b03513` | `82accb216a792c15` | 47260 | 608925 |
| 2020 | `6ea6dc9cafeb57081e1315da894850f3f51698a154e98dde444c710dec0e7214` | `9d4a2f85fffadfe4e51385b27794772ab040d18f40c7728a1b52487cdfb34854` | `82accb216a792c15` | 47705 | 612019 |
| 2021 | `eb2ed0a57284e0f77190a87ce54ff776dd9321c9757caea1f3986a2565684c26` | `23991f84dbd4729c74868e1ad5686b1f3ede1b244cefc25a73cb4cbfcd7a7306` | `82accb216a792c15` | 49922 | 642038 |
| 2022 | `55f6fe611f5dc68f20e22839b3ccfdf7e51e396d271ce7d691d3fb55143d9101` | `072f1e596f95cbf415b7d9d03fb9d37d4dee514d5246d10030c254338f67c88e` | `82accb216a792c15` | 49434 | 635325 |
| 2023 | `40639dd9677d93202d6c76b936777c40c19b17921bd5c4ba2b0118ec71b48ac5` | `004f2e37929db32b6ee58d547677c5801d7a8e6b283eb10445100dc8921a4199` | `82accb216a792c15` | 49665 | 637977 |
| 2024 | `06d38ba8c30357dff7182c3391abfd8f265f73e0ac1e3f121a15e14e2573c7a1` | `b497a94234088a57528b1ddc5b50e1acc532d31005372fd9d32d0dd4bb34fe5b` | `82accb216a792c15` | 49492 | 634957 |
| 2025 | `5dbc82e9f183c3fe5dc11cb103754c1eda5befa6e3733680ac0f69b99a95d504` | `308b376ba9aca897cbf31b84c222a974e3418d94e382778480a272935a3978fa` | `82accb216a792c15` | 48771 | 638584 |

2015 is pinned because GitHub **#54** showed that dropping it moves 2016+ Elo
and Kalman and that 267 games from 2015 enter the LightGBM fold for 2016 week 1.

## 3. Regenerated baseline artifacts

Commands:

```
uv run python scripts/check_baseline.py --full --write-pbp-manifest --ref origin/main
uv run ensemblitz baseline
```

- `reports/baseline_components.parquet`
- `reports/baseline_2018_2025.json`
- `reports/BASELINE.md`
- `reports/baseline_calibration.png`
- `reports/pbp_closed_hashes.json`

`src/`, `models/`, `predictions/`, `results/`, `pit/` and `ledger.py` were not
edited. E2 and P3.1 audit files were not edited.

## 4. Acceptance

Command after the write, without `--write-pbp-manifest`:

```
uv run python scripts/check_baseline.py --full --ref origin/main
```

Exit 0. Observed:

- closed seasons hashed: 2015 through 2025
- recomputed components vs cache: max difference `0.00e+00`
- population: rows=2761 duplicates=0 scored=2133
  sha256=`6c02e4792fce8c947492fc0d0e9db839b830b12f5cc712655ec55bc4d99cd144`
- `market` / `elo` / `kf`: included in that `0.00e+00` max difference, so bit-exact

Gate versus `origin/main` (fresh minus origin/main):

| source | metric | origin/main | now | delta | tolerance |
| --- | --- | --- | --- | --- | --- |
| `model_only` | log_loss | 0.6343967389 | 0.6336686920 | -0.0007280469 | 0.0015 |
| `model_only` | brier | 0.2216782466 | 0.2213412176 | -0.0003370290 | 0.0007 |
| `ens` | log_loss | 0.6112502607 | 0.6110811041 | -0.0001691566 | 0.0015 |
| `ens` | brier | 0.2116532888 | 0.2115640273 | -0.0000892615 | 0.0007 |

These deltas match the Phase B prep recompute. They sit inside the gate. With
2133 games, a log-loss move of this size is not a claim that the model improved.

Regenerated JSON bootstrap versus market (`n_boot = 10000`, seed `20260`,
2-week blocks): `model_only` log loss `+0.0239872133`, 95% CI
`[+0.0166236279, +0.0315845390]`; `ens` log loss `+0.0013996254`, 95% CI
`[-0.0001450337, +0.0029094135]`.

## Proven vs guessed

Proven by command: write-order tests, PBP file hashes, vintage id, input SHAs,
library versions, code commit, cache SHA-256, population counts, scored-id SHA,
`--full --ref origin/main` exit 0, gate deltas, and the regenerated JSON
metrics.

Guessed, not proven: which schedule or injury cells moved versus the Phase B
prep files, because those earlier parquet bytes are not in git.
