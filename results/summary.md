# Results of the frozen picks

Graded games (pick saved before kickoff): 90

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 89 | 68.5% | 0.588 |
| elo | 89 | 62.9% | 0.590 |
| kf | 89 | 65.2% | 0.597 |
| lgbm | 89 | 68.5% | 0.600 |
| lgbm_mkt | 89 | 67.4% | 0.591 |
| model blended with the market | 89 | 68.5% | 0.589 |
| model only (headline) | 89 | 67.4% | 0.595 |

Against the spread (headline margin): 47-41

## Outcome bands

Graded games that stored a top 3: 72. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 11 | 15.3% |
| Top 2 | 23 | 31.9% |
| Top 3 | 33 | 45.8% |
| Outside the top 3 | 39 | 54.2% |
