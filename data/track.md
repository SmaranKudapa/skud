# Skud's track record

Predictions written down the evening before, then scored. 31 so far since 2026-12-30, 0 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 11 | 0 | too early |
| Heat | 8 | 0 | too early |
| Markets | 12 | 0 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| Rain in AUS on 2026-12-31 | 2% | waiting |
| Rain in DFW on 2026-12-31 | 3% | waiting |
| Rain in HOU on 2026-12-31 | 2% | waiting |
| Rain in MSY on 2026-12-31 | 4% | waiting |
| Rain in TPA on 2026-12-31 | 3% | waiting |
| Rain in MIA on 2026-12-31 | 5% | waiting |
| Rain in ATL on 2026-12-31 | 3% | waiting |
| Rain in DCA on 2026-12-31 | 4% | waiting |
| Rain in PHL on 2026-12-31 | 4% | waiting |
| Rain in BOS on 2026-12-31 | 5% | waiting |
| Rain in NYC on 2026-12-31 | 6% | waiting |
| Above 77°F in HOU on 2026-12-31 | 4% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `29a8b9263987c479a13d`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
