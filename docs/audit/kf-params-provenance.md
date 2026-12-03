# Audit P2b.1: temporal provenance of `models/kf_params.json`

Scope: read-only audit of the Kalman hyper-parameters for seasons 2015 to 2026. Audited tree: `main` at `f26a088`. No code, parameter, report or prediction was changed. The Odds API was not called (the only network access was `ensemblitz update`, which downloads nflverse data).

## 1. Executive Verdict

**No temporal leakage found in any season. Nine seasons (2018 to 2026) are proven free of it by exact reproduction plus a corruption control. Three seasons (2015 to 2017) are not fitted from data at all, but the origin of their constants cannot be proven.**

| Seasons | Classification | Decisive evidence |
|---|---|---|
| 2018 to 2026 | Proven absence of temporal leakage | Bit-exact refit from scratch (max abs diff `0.000e+00` on all six parameters); corrupting results from season S leaves every parameter set up to S unchanged (section 5) |
| 2015 to 2017 | Insufficient provenance to establish either conclusion | Values equal the `KFParams` defaults; no data-driven code path produces them; who chose those constants, and with what information, is not recorded |
| Any season | Confirmed temporal leakage | None |

Impact quantification was not run, because leakage is neither confirmed nor materially plausible for the evaluation window (section 5).

## 2. Provenance Map & Parameter-Generation Timeline

| Date | Commit | Event |
|---|---|---|
| 2026-11-17 | `2237091` | Adds `src/ensemblitz/models/kalman.py` including `tune` (`kalman.py:153-170`) |
| 2026-11-17 | `58526f1` | Adds `src/ensemblitz/pipeline.py` with `add_kf`, `load_kf_params`, `save_kf_params` |
| 2026-11-17 | `bc6f467` | Adds the cutoff test `test_kalman_tuning_truncates_at_the_requested_season` (`tests/test_features_leakage.py:85`) |
| 2026-11-17 | `22f65ff` | Only commit that ever touched `models/kf_params.json` (new file, 12 seasons, 98 lines). Message: `docs: README, backtest report, Kalman hyper-parameters and first 2026 predictions` |
| 2026-11-26 | `23fd02b` | PR2 audit. `docs/audit/pr2-statistical-audit.md:115` states the file has no per-season training-window metadata |
| 2026-11-27 | `c777fdc` | Only later change to `kalman.py`: adds extra output columns to `run_kf`. `tune`, `_neg_loglik`, `_from_theta` unchanged |

Commands used: `git log --follow -p -- models/kf_params.json` returns one commit (`22f65ff`). `git log --follow -p -- src/ensemblitz/models/kalman.py` returns two (`2237091`, `c777fdc`). The `c777fdc` hunks touch only lines 81-120 of the current file.

Code path, all in the current tree:

- Parameter source: `pipeline.add_kf` (`pipeline.py:29-50`). For each season `s` from `C.FIRST_SEASON` (2015, `config.py:20`): if `s` is in the stored dict, the stored values are used (`pipeline.py:40`); otherwise, if `s >= C.FIRST_BACKTEST_SEASON` (2018, `config.py:21`), `kalman.tune(feats, before_season=s, start=params)` runs (`pipeline.py:42-43`); otherwise the previous `params` stay, which for 2015 to 2017 are the `KFParams()` defaults.
- Fitting window: `tune` keeps `games[games["season"] < before_season]` (`kalman.py:162`) and evaluates the filter with `until_season = before_season - 1` (`kalman.py:166`). Objective: mean Gaussian negative log-likelihood of final margins from `first_eval=2016` (`kalman.py:128-134`). Optimiser: Nelder-Mead, `maxiter=45` (`kalman.py:163-169`). Warm start: each season starts from the previous season's tuned values (`pipeline.py:43`); 2018 starts from the defaults.
- Source dataset: nflverse games, via `P.make_features()` from `data/` (`ensemblitz update`).
- Consumers: `backtest.run` (`backtest.py:57-60`, which also rewrites the file with `save_kf_params`), `baseline.components_from_pipeline` (`baseline.py:75`), `predict` (`predict.py:124`). All pass `stored=load_kf_params()` except `backtest --refit`.
- Generation of the checked-in file: it was committed once as part of a docs commit. The commit records neither the command nor the data snapshot. The generating run is therefore not documented; section 5 reconstructs it.

## 3. Evidence vs. Missing Evidence

Proven by code, git and execution:

- `tune` cannot see season `before_season` or later (`kalman.py:162`, guarded by the test at `tests/test_features_leakage.py:85-95`).
- The file was never edited after creation (single commit in the `--follow` history).
- Running the current code on current nflverse data reproduces every stored value exactly (section 5, run A).
- Results from season S onward have no influence on parameters of seasons up to S (run B), and the control shows the check can fail (parameters of 2024 to 2026 move by up to 2.43).
- Seasons 2015 to 2017 equal `KFParams` defaults (`kalman.py:32-37`: q 0.03, s0 1.2, rho 0.72, hfa 1.8, sigma 9.3, p0 6.0) and `add_kf` never fits them.
- `p0 = 6.0` is never tuned in any season (`_from_theta` returns no `p0`).

Not verifiable from the repository:

- The command, date and data snapshot that wrote the file. The first 2026 entry could in principle have been produced by an earlier code version; run A shows the present code yields the same bytes, which makes a different historical procedure unnecessary but does not prove it was not used.
- Who chose the default constants and from which data. They are also the starting point of the 2018 tune, so they can influence its result slightly through the warm start and the 45-iteration cap.
- Whether the Nelder-Mead budget, bounds (`kalman.py:145-149`) or `first_eval=2016` were picked after viewing 2018 to 2025 results. Same limitation as the PR2 note on manual model selection (`docs/audit/pr2-statistical-audit.md:119-121`). Only parameter values, not choices of procedure, are covered here.

## 4. Season-by-Season Leakage Assessment (2015-2026)

Training window is "seasons strictly before S, from 2015" for tuned seasons (the likelihood is scored from 2016).

| Season | Source | Fitting window | Classification |
|---|---|---|---|
| 2015 | `KFParams` defaults, not fitted | none | Insufficient provenance (constants' origin) |
| 2016 | defaults, not fitted | none | Insufficient provenance (constants' origin) |
| 2017 | defaults, not fitted | none | Insufficient provenance (constants' origin) |
| 2018 | `tune`, start = defaults | 2015 to 2017 | Proven absence |
| 2019 | `tune`, warm start 2018 | 2015 to 2018 | Proven absence |
| 2020 | `tune`, warm start 2019 | 2015 to 2019 | Proven absence |
| 2021 | `tune`, warm start 2020 | 2015 to 2020 | Proven absence |
| 2022 | `tune`, warm start 2021 | 2015 to 2021 | Proven absence |
| 2023 | `tune`, warm start 2022 | 2015 to 2022 | Proven absence |
| 2024 | `tune`, warm start 2023 | 2015 to 2023 | Proven absence |
| 2025 | `tune`, warm start 2024 | 2015 to 2024 | Proven absence |
| 2026 | `tune`, warm start 2025 | 2015 to 2025 | Proven absence |

Note on 2020 and 2021: `s0` rises (1.67, 3.03) and then stays near 4.3 to 4.9. Those shifts come from the 2020 season entering the training window, not from future data.

## 5. Affected Evaluation Periods & Impact Quantification

Evaluation window: 2018 to 2025 regular season, 2,141 games (260, 260, 262, 272, 271, 272, 272, 272 by season, from the filter in `backtest.py:65-70` run on current data). No season in it uses leaked parameters, so the affected game count is 0 and no metric (log loss, Brier, calibration) is attributable to leakage. Seasons 2016 and 2017 (defaults) only feed the ensemble warm-up, outside the 2,141 games. A numerical impact estimate for the defaults is not possible: it would require knowing which alternative they were chosen against.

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

Reading: A shows the stored file is exactly what the current walk-forward code generates from the data. B shows that 2023's parameters do not depend on 2023 results (they depend on seasons before 2023 only) and that the test would have detected a dependency. The corruption sits at the start of season 2023, so the 2023 entry is the boundary case. Run B was done for one cut only; the per-season code cutoff (`kalman.py:162`) and run A cover the others.

## 6. Limitations & Recommended Next Action

Limitations:

- Run A was done with data downloaded on 2026-12-03, not the snapshot of 2026-11-17. Exact equality makes a difference in the used rows unlikely, but the original snapshot hash is not stored.
- Only parameter values are audited, not the choice of procedure (optimiser, bounds, `first_eval`, the defaults), which may have been tuned by hand.
- Point-in-time inputs (injuries, weather, starting QB) are out of scope; they belong to P2b.2.

Recommended next action:

- No fix is needed in `models/kf_params.json`; the baseline stays as is.
- A separate pre-registered experiment PR is **not warranted** for leakage. If a later phase wants to bound the effect of the hand-chosen defaults, it could pre-register a run that starts the 2018 tune from other priors and reports the paired log-loss difference; that is optional and is not implemented here.
- Optional hardening for a later PR: store the training window and data hash with each season entry, and add a test that corrupts results from season S and asserts parameters up to S are unchanged (run B as a unit test).
