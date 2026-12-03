# Audit P2b.1: temporal provenance of `models/kf_params.json`

Scope: read-only audit of the Kalman hyper-parameters for seasons 2015 to 2026. Audited tree: `main` at `f26a088`. No code, parameter, report or prediction was changed. The Odds API was not called (the only network access was `ensemblitz update`, which downloads nflverse data).

## 1. Executive Verdict

**No temporal leakage was found in the walk-forward tuning logic. For 2018 to 2026, current code reproduces every stored parameter bit-exactly using strictly prior seasons, and a `cut=2023` corruption control confirms the cutoff empirically; however, the absence of the original 2026-11-17 data snapshot hash and generating command prevents certifying the historical generating run. For 2015 to 2017, the stored values are undocumented `KFParams` defaults whose 2016 to 2017 `kf_prob` outputs feed the ensemble warm-up training pool, leaving an unquantified indirect influence on evaluated seasons.**

| Seasons | Classification | Decisive evidence |
|---|---|---|
| 2018 to 2026 | No temporal leakage found in walk-forward logic; historical generation uncertified | Bit-exact refit from scratch with current code and 2026-12-03 nflverse data (max abs diff `0.000e+00` on all six parameters); empirical corruption control at `cut=2023` leaves 2015 to 2023 unchanged and moves 2024 to 2026 by up to `2.430` (section 5); generalization to other seasons rests on `kalman.py:162,166` and `tests/test_features_leakage.py:85-95`; original 2026-11-17 snapshot hash is not stored |
| 2015 to 2017 | Insufficient provenance to establish either conclusion | Values equal the `KFParams` defaults (`kalman.py:32-37`); no data-driven code path produces them; who chose those constants and from what information is not recorded; 2016 to 2017 `kf_prob` outputs enter the ensemble warm-up pool (`config.py:24`, `pipeline.py:115,119-120`) and 2018 `tune` warm-starts from them (`pipeline.py:38,42-43`) |
| Any season | Confirmed temporal leakage | None |

Impact quantification was not run: zero games are confirmed directly affected by future-season leakage, while indirect influence from the undocumented 2015 to 2017 defaults in the ensemble warm-up is unquantified because no alternative prior is defined (section 5).

## 2. Provenance Map & Parameter-Generation Timeline

| Date | Commit | Event |
|---|---|---|
| 2026-11-17 | `2237091` | Adds `src/ensemblitz/models/kalman.py` including `tune` (`kalman.py:153-170`) |
| 2026-11-17 | `58526f1` | Adds `src/ensemblitz/pipeline.py` with `add_kf`, `load_kf_params`, `save_kf_params` |
| 2026-11-17 | `bc6f467` | Adds the cutoff test `test_kalman_tuning_truncates_at_the_requested_season` (`tests/test_features_leakage.py:85-95`) |
| 2026-11-17 | `22f65ff` | Only commit that ever touched `models/kf_params.json` (new file, 12 seasons, 98 lines). Message: `docs: README, backtest report, Kalman hyper-parameters and first 2026 predictions` |
| 2026-11-26 | `23fd02b` | PR2 audit. `docs/audit/pr2-statistical-audit.md:115` states the file has no per-season training-window metadata |
| 2026-11-27 | `c777fdc` | Only later change to `kalman.py`: adds extra output columns to `run_kf`. `tune`, `_neg_loglik`, `_from_theta` unchanged |

Commands used: `git log --follow -p -- models/kf_params.json` returns one commit (`22f65ff`). `git log --follow -p -- src/ensemblitz/models/kalman.py` returns two (`2237091`, `c777fdc`). The `c777fdc` hunks touch only lines 81-120 of the current file.

Code path, all in the current tree:

- Parameter source: `pipeline.add_kf` (`pipeline.py:29-50`). For each season `s` from `C.FIRST_SEASON` (2015, `config.py:20`): if `s` is in the stored dict (`pipeline.py:40`), the stored values are assigned (`pipeline.py:41`); otherwise, if `s >= C.FIRST_BACKTEST_SEASON` (2018, `config.py:21`), `kalman.tune(feats, before_season=s, start=params)` runs (`pipeline.py:42-43`); otherwise the previous `params` stay, which for 2015 to 2017 are the `KFParams()` defaults (`pipeline.py:38`).
- Fitting window: `tune` keeps `games[games["season"] < before_season]` (`kalman.py:162`) and evaluates the filter with `until_season = before_season - 1` (`kalman.py:166`). Objective: mean Gaussian negative log-likelihood of final margins from `first_eval=2016` (`kalman.py:128-134`). Optimiser: Nelder-Mead, `maxiter=45` (`kalman.py:163-169`). Warm start: each season starts from the previous season's tuned values (`pipeline.py:43`); 2018 starts from the defaults.
- Ensemble warm-up dependency: `config.py:24` sets `WARMUP_SEASON = 2016`, `pipeline.py:115` includes `kf_prob` in the required columns, and `pipeline.py:119-120` builds the walk-forward ensemble training pool from all played earlier games with `season >= C.WARMUP_SEASON`. Consequently, 2016 and 2017 `kf_prob` predictions generated from the `KFParams` defaults enter the ensemble training pool for the evaluated 2018 to 2025 seasons.
- Source dataset: nflverse games, via `P.make_features()` from `data/` (`ensemblitz update`).
- Consumers: `backtest.run` (`backtest.py:57-60`, which also rewrites the file with `save_kf_params`), `baseline.components_from_pipeline` (`baseline.py:75`), `predict` (`predict.py:124`). All pass `stored=load_kf_params()` except `backtest --refit`.
- Generation of the checked-in file: it was committed once as part of a docs commit. The commit records neither the command nor the data snapshot. The generating run is therefore not documented; section 5 reproduces the file with current code and data.

## 3. Evidence vs. Missing Evidence

Proven by code, git and execution:

- `tune` truncates its input to `season < before_season` (`kalman.py:162`, covered by `tests/test_features_leakage.py:85-95`) and passes `until_season = before_season - 1` (`kalman.py:166`).
- The file was never edited after creation (single commit in the `--follow` history).
- Running the current code on 2026-12-03 nflverse data reproduces every stored value bit-exactly (section 5, run A).
- In the empirical corruption control at `cut=2023` (section 5, run B), randomizing results from 2023 onward leaves 2015 to 2023 parameters unchanged (`0.000e+00`) and moves 2024 to 2026 by up to `2.430`, confirming both strict cutoff at 2023 and sensitivity of the test. Generalization to other cut seasons rests on `kalman.py:162,166`, the truncation unit test, and run A.
- Seasons 2015 to 2017 equal `KFParams` defaults (`kalman.py:32-37`: q 0.03, s0 1.2, rho 0.72, hfa 1.8, sigma 9.3, p0 6.0) and `add_kf` never fits them.
- `p0 = 6.0` is never tuned in any season (`_from_theta` at `kalman.py:143-149` returns no `p0`).

Not verifiable from the repository:

- The exact command, code state, and 2026-11-17 data snapshot that originally wrote the checked-in file. Run A proves the current walk-forward code produces identical bytes on current data, which makes an alternative historical procedure unlikely, but does not certify the historical generating run.
- Who chose the default constants (`kalman.py:32-37`) and from which data. Beyond serving as the warm start for 2018 `tune` (`pipeline.py:38,42-43`), their 2016 and 2017 `kf_prob` outputs feed the ensemble training pool (`config.py:24`, `pipeline.py:115,119-120`).
- Whether the Nelder-Mead budget, bounds (`kalman.py:145-149`) or `first_eval=2016` were picked after viewing 2018 to 2025 results. Same limitation as the PR2 note on manual model selection (`docs/audit/pr2-statistical-audit.md:119-121`). Only parameter values, not choices of procedure, are covered here.

## 4. Season-by-Season Leakage Assessment (2015-2026)

Training window is "seasons strictly before S, from 2015" for tuned seasons (the likelihood is scored from 2016). For 2018 to 2026, current walk-forward code and bit-exact reproduction show no temporal leakage, with the caveat that the original 2026-11-17 generating snapshot is uncertified.

| Season | Source | Fitting window | Classification |
|---|---|---|---|
| 2015 | `KFParams` defaults, not fitted | none | Insufficient provenance (constants' origin) |
| 2016 | defaults, not fitted (feeds ensemble warm-up) | none | Insufficient provenance (constants' origin) |
| 2017 | defaults, not fitted (feeds ensemble warm-up) | none | Insufficient provenance (constants' origin) |
| 2018 | `tune`, start = defaults | 2015 to 2017 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2019 | `tune`, warm start 2018 | 2015 to 2018 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2020 | `tune`, warm start 2019 | 2015 to 2019 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2021 | `tune`, warm start 2020 | 2015 to 2020 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2022 | `tune`, warm start 2021 | 2015 to 2021 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2023 | `tune`, warm start 2022 | 2015 to 2022 | No leakage in code/reproduction (historical snapshot uncertified; `cut=2023` control passed) |
| 2024 | `tune`, warm start 2023 | 2015 to 2023 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2025 | `tune`, warm start 2024 | 2015 to 2024 | No leakage in code/reproduction (historical snapshot uncertified) |
| 2026 | `tune`, warm start 2025 | 2015 to 2025 | No leakage in code/reproduction (historical snapshot uncertified) |

Note on 2020 and 2021: `s0` rises (1.67, 3.03) and then stays near 4.3 to 4.9. Those shifts come from the 2020 season entering the training window, not from future data.

## 5. Affected Evaluation Periods & Impact Quantification

Evaluation window: 2018 to 2025 regular season, 2,141 games (260, 260, 262, 272, 271, 272, 272, 272 by season, from the filter in `backtest.py:65-70` run on current data).

- **Directly affected games (confirmed future-season leakage):** 0. None of the tuned 2018 to 2025 entries exhibit temporal leakage in code or reproduction.
- **Indirect, unquantified warm-up influence:** Although 2015 to 2017 are outside the 2,141 scored games, `config.py:24` (`WARMUP_SEASON = 2016`) and `pipeline.py:115,119-120` include 2016 and 2017 `kf_prob` predictions in the walk-forward ensemble training pool for the 2018 to 2025 evaluation window, and 2018 `tune` warm-starts from the same `KFParams` defaults (`pipeline.py:38,42-43`). Because the origin of those defaults is undocumented, indirect influence on the 2,141 evaluated games cannot be declared zero. There is no evidence that the defaults were chosen using future outcomes, and a numerical impact estimate is not possible without specifying an alternative a priori default set.

Reproduction scripts (read-only; nothing is committed; `data/` is git-ignored). The script is stored at `/tmp/kf/repro.py` and reproduced verbatim:

```python
import json, sys, time
import numpy as np
from ensemblitz import pipeline as P

CUT = int(sys.argv[1]) if len(sys.argv) > 1 else None  # corrupt results from this season on
stored = {int(k): v for k, v in json.load(open("models/kf_params.json")).items()}
feats = P.make_features()
last = int(feats["season"].max())
if CUT:
    m = feats["season"] >= CUT
    rng = np.random.default_rng(0)
    for c in ("home_score", "away_score"):
        feats.loc[m & feats["played"], c] = rng.integers(0, 50, int((m & feats["played"]).sum()))
    feats["result"] = feats["home_score"] - feats["away_score"]
t = time.time()
_, used = P.add_kf(feats, last, stored=None)
print(f"refit seconds={time.time() - t:.0f} cut={CUT}")
for s in sorted(used):
    d = max(abs(used[s][k] - stored[s][k]) for k in stored[s])
    print(s, "max_abs_diff_vs_stored=%.3e" % d)
```

Commands, from the repository root (about 8 minutes each):

```bash
.venv/bin/ensemblitz update          # nflverse only
.venv/bin/python /tmp/kf/repro.py    # run A: full refit, stored=None
.venv/bin/python /tmp/kf/repro.py 2023   # run B: results from 2023 on replaced by random scores
```

Observed output, run A (`refit seconds=471`): `max_abs_diff_vs_stored=0.000e+00` for every season 2015 to 2026.

Observed output, run B (`refit seconds=486`, `cut=2023`): `0.000e+00` for 2015 to 2023; `1.827e+00` (2024), `2.430e+00` (2025), `2.429e+00` (2026).

Reading: A shows the stored file is exactly what the current walk-forward code generates from 2026-12-03 nflverse data. B empirically shows at `cut=2023` that 2023's parameters do not depend on 2023 results (they depend on seasons before 2023 only) and that the test detects downstream sensitivity. Run B was executed for `cut=2023` only; generalization to the remaining tuned seasons rests on the structural code cutoff (`kalman.py:162,166`), the truncation unit test (`tests/test_features_leakage.py:85-95`), and run A.

## 6. Limitations & Recommended Next Action

Limitations:

- Run A was done with data downloaded on 2026-12-03, not the snapshot of 2026-11-17. Exact equality makes a difference in the used rows unlikely, but without the original snapshot hash the historical generating run cannot be certified.
- The `KFParams` defaults used in 2015 to 2017 have undocumented provenance and indirectly enter the 2018 to 2025 evaluation through the 2016 to 2017 ensemble warm-up pool (`config.py:24`, `pipeline.py:115,119-120`) and 2018 warm-start.
- Only parameter values are audited, not the choice of procedure (optimiser, bounds, `first_eval`, the defaults), which may have been tuned by hand.
- Point-in-time inputs (injuries, weather, starting QB) are out of scope; they belong to P2b.2.

Recommended next action:

- No fix is needed in `models/kf_params.json`; the baseline stays as is.
- A separate pre-registered experiment PR is **not warranted** for confirmed leakage. If a later phase wants to close the remaining uncertainty on the undocumented defaults, it can document their a priori origin or pre-register a sensitivity check varying the 2015 to 2017 defaults (affecting both the 2016 to 2017 ensemble warm-up and the 2018 warm-start) and reporting the paired log-loss difference; that is optional and is not implemented here.
- Optional hardening for a later PR: store the training window and data hash with each season entry, and add a unit test that corrupts results from season S and asserts parameters up to S are unchanged (run B as a fast unit test).
