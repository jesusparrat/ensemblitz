# Results of the frozen picks

Graded games (pick saved before kickoff): 74

Since web v2 the headline pick is the model on its own (`ensemble_model_only`). Earlier picks were the blended ensemble; each graded row records which one it was.

| Source | N | Acierto | Log loss |
|---|---|---|---|
| market | 73 | 64.4% | 0.602 |
| elo | 73 | 61.6% | 0.579 |
| kf | 73 | 63.0% | 0.597 |
| lgbm | 73 | 65.8% | 0.602 |
| lgbm_mkt | 73 | 65.8% | 0.597 |
| model blended with the market | 73 | 64.4% | 0.603 |
| model only (headline) | 73 | 65.8% | 0.592 |

Against the spread (headline margin): 42-31

## Outcome bands

Graded games that stored a top 3: 56. Top 2 and top 3 are cumulative (the result landed in the first two, or in the three).

| Where the result landed | N | Share |
|---|---|---|
| Top 1 | 11 | 19.6% |
| Top 2 | 19 | 33.9% |
| Top 3 | 26 | 46.4% |
| Outside the top 3 | 30 | 53.6% |
