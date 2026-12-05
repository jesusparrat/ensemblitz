# Results of the frozen picks

Graded games (pick saved before kickoff): 30

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 30 | 70.0% | 0.569 |
| elo | 30 | 63.3% | 0.583 |
| kf | 30 | 63.3% | 0.594 |
| lgbm | 30 | 66.7% | 0.575 |
| lgbm_mkt | 30 | 70.0% | 0.547 |
| model blended with the market | 30 | 70.0% | 0.566 |
| model only (headline) | 30 | 63.3% | 0.581 |

Against the spread (headline margin): 18-11

## Outcome bands

Graded games that stored a top 3: 12. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 2 | 16.7% |
| Top 2 | 5 | 41.7% |
| Top 3 | 7 | 58.3% |
| Outside the top 3 | 5 | 41.7% |
