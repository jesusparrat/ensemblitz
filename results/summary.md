# Results of the frozen picks

Graded games (pick saved before kickoff): 78

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 77 | 66.2% | 0.593 |
| elo | 77 | 63.6% | 0.572 |
| kf | 77 | 64.9% | 0.590 |
| lgbm | 77 | 67.5% | 0.595 |
| lgbm_mkt | 77 | 67.5% | 0.591 |
| model blended with the market | 77 | 66.2% | 0.593 |
| model only (headline) | 77 | 67.5% | 0.584 |

Against the spread (headline margin): 44-33

## Outcome bands

Graded games that stored a top 3: 60. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 11 | 18.3% |
| Top 2 | 22 | 36.7% |
| Top 3 | 29 | 48.3% |
| Outside the top 3 | 31 | 51.7% |
