# Results of the frozen picks

Graded games (pick saved before kickoff): 59

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 59 | 67.8% | 0.568 |
| elo | 59 | 64.4% | 0.560 |
| kf | 59 | 64.4% | 0.586 |
| lgbm | 59 | 67.8% | 0.583 |
| lgbm_mkt | 59 | 69.5% | 0.564 |
| model blended with the market | 59 | 67.8% | 0.569 |
| model only (headline) | 59 | 67.8% | 0.575 |

Against the spread (headline margin): 34-24

## Outcome bands

Graded games that stored a top 3: 41. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 9 | 22.0% |
| Top 2 | 15 | 36.6% |
| Top 3 | 21 | 51.2% |
| Outside the top 3 | 20 | 48.8% |
