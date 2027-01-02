# Results of the frozen picks

Graded games (pick saved before kickoff): 91

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 90 | 68.9% | 0.584 |
| elo | 90 | 63.3% | 0.587 |
| kf | 90 | 65.6% | 0.595 |
| lgbm | 90 | 68.9% | 0.596 |
| lgbm_mkt | 90 | 67.8% | 0.587 |
| model blended with the market | 90 | 68.9% | 0.585 |
| model only (headline) | 90 | 67.8% | 0.591 |

Against the spread (headline margin): 48-41

## Outcome bands

Graded games that stored a top 3: 73. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 11 | 15.1% |
| Top 2 | 23 | 31.5% |
| Top 3 | 33 | 45.2% |
| Outside the top 3 | 40 | 54.8% |
