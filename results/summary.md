# Results of the frozen picks

Graded games (pick saved before kickoff): 29

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 29 | 69.0% | 0.567 |
| elo | 29 | 65.5% | 0.569 |
| kf | 29 | 65.5% | 0.584 |
| lgbm | 29 | 69.0% | 0.562 |
| lgbm_mkt | 29 | 69.0% | 0.544 |
| model blended with the market | 29 | 69.0% | 0.565 |
| model only (headline) | 29 | 65.5% | 0.568 |

Against the spread (headline margin): 18-10

## Outcome bands

Graded games that stored a top 3: 11. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 2 | 18.2% |
| Top 2 | 5 | 45.5% |
| Top 3 | 6 | 54.5% |
| Outside the top 3 | 5 | 45.5% |
