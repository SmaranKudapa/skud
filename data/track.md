# Skud's track record

Predictions written down the evening before, then scored. 73 so far since 2026-12-30, 5 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 40 | 0 | too early |
| Heat | 16 | 0 | too early |
| Markets | 17 | 5 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| XOM moves more than 2% on the trading day after 2026-12-31 | 21% | waiting |
| AMZN moves more than 2% on the trading day after 2026-12-31 | 17% | waiting |
| AAPL moves more than 2% on the trading day after 2026-12-31 | 10% | waiting |
| QQQ moves more than 1% on the trading day after 2026-12-31 | 51% | waiting |
| SPY moves more than 1% on the trading day after 2026-12-31 | 39% | waiting |
| Rain in PDX on 2027-01-01 | 5% | waiting |
| Rain in LAX on 2027-01-01 | 96% | waiting |
| Rain in SFO on 2027-01-01 | 62% | waiting |
| Rain in SEA on 2027-01-01 | 8% | waiting |
| Rain in DEN on 2027-01-01 | 1% | waiting |
| Rain in MSP on 2027-01-01 | 5% | waiting |
| Rain in DTW on 2027-01-01 | 7% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `0fe37f8b9cd1335fd8e5`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
