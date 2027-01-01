# Skud's track record

Predictions written down the evening before, then scored. 80 so far since 2026-12-30, 40 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 40 | 20 | too early |
| Heat | 16 | 8 | too early |
| Markets | 24 | 12 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| KO moves more than 2% on the trading day after 2026-12-31 | 2% | waiting |
| JNJ moves more than 2% on the trading day after 2026-12-31 | 6% | waiting |
| JPM moves more than 2% on the trading day after 2026-12-31 | 12% | waiting |
| TSLA moves more than 2% on the trading day after 2026-12-31 | 41% | waiting |
| NVDA moves more than 2% on the trading day after 2026-12-31 | 64% | waiting |
| GLD moves more than 1% on the trading day after 2026-12-31 | 45% | waiting |
| TLT moves more than 1% on the trading day after 2026-12-31 | 17% | waiting |
| XOM moves more than 2% on the trading day after 2026-12-31 | 21% | waiting |
| AMZN moves more than 2% on the trading day after 2026-12-31 | 17% | waiting |
| AAPL moves more than 2% on the trading day after 2026-12-31 | 10% | waiting |
| QQQ moves more than 1% on the trading day after 2026-12-31 | 51% | waiting |
| SPY moves more than 1% on the trading day after 2026-12-31 | 39% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `7ca182d5a69fc2054c9d`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
