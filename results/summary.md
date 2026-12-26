# Results of the frozen picks

Graded games (pick saved before kickoff): 77

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 76 | 65.8% | 0.595 |
| elo | 76 | 63.2% | 0.574 |
| kf | 76 | 64.5% | 0.592 |
| lgbm | 76 | 67.1% | 0.596 |
| lgbm_mkt | 76 | 67.1% | 0.592 |
| model blended with the market | 76 | 65.8% | 0.595 |
| model only (headline) | 76 | 67.1% | 0.586 |

Against the spread (headline margin): 43-33

## Outcome bands

Graded games that stored a top 3: 59. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 11 | 18.6% |
| Top 2 | 21 | 35.6% |
| Top 3 | 28 | 47.5% |
| Outside the top 3 | 31 | 52.5% |
