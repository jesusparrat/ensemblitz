# Results of the frozen picks

Graded games (pick saved before kickoff): 58

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 58 | 67.2% | 0.575 |
| elo | 58 | 63.8% | 0.567 |
| kf | 58 | 63.8% | 0.592 |
| lgbm | 58 | 67.2% | 0.588 |
| lgbm_mkt | 58 | 69.0% | 0.570 |
| model blended with the market | 58 | 67.2% | 0.576 |
| model only (headline) | 58 | 67.2% | 0.582 |

Against the spread (headline margin): 33-24

## Outcome bands

Graded games that stored a top 3: 40. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 9 | 22.5% |
| Top 2 | 14 | 35.0% |
| Top 3 | 20 | 50.0% |
| Outside the top 3 | 20 | 50.0% |
