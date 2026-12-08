# Results of the frozen picks

Graded games (pick saved before kickoff): 43

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 43 | 67.4% | 0.592 |
| elo | 43 | 65.1% | 0.580 |
| kf | 43 | 62.8% | 0.604 |
| lgbm | 43 | 67.4% | 0.599 |
| lgbm_mkt | 43 | 69.8% | 0.569 |
| model blended with the market | 43 | 67.4% | 0.593 |
| model only (headline) | 43 | 65.1% | 0.597 |

Against the spread (headline margin): 25-17

## Outcome bands

Graded games that stored a top 3: 25. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 8 | 32.0% |
| Top 2 | 12 | 48.0% |
| Top 3 | 14 | 56.0% |
| Outside the top 3 | 11 | 44.0% |
