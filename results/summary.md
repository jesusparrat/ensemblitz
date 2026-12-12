# Results of the frozen picks

Graded games (pick saved before kickoff): 44

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 44 | 68.2% | 0.587 |
| elo | 44 | 63.6% | 0.583 |
| kf | 44 | 61.4% | 0.608 |
| lgbm | 44 | 65.9% | 0.602 |
| lgbm_mkt | 44 | 70.5% | 0.570 |
| model blended with the market | 44 | 68.2% | 0.589 |
| model only (headline) | 44 | 65.9% | 0.599 |

Against the spread (headline margin): 26-17

## Outcome bands

Graded games that stored a top 3: 26. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 8 | 30.8% |
| Top 2 | 12 | 46.2% |
| Top 3 | 14 | 53.8% |
| Outside the top 3 | 12 | 46.2% |
