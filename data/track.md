# Skud's track record

Predictions written down the evening before, then scored. 40 so far since 2026-12-30, 0 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 20 | 0 | too early |
| Heat | 8 | 0 | too early |
| Markets | 12 | 0 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| Rain in PDX on 2026-12-31 | 45% | waiting |
| Rain in LAX on 2026-12-31 | 96% | waiting |
| Rain in SFO on 2026-12-31 | 97% | waiting |
| Rain in SEA on 2026-12-31 | 28% | waiting |
| Rain in DEN on 2026-12-31 | 2% | waiting |
| Rain in MSP on 2026-12-31 | 4% | waiting |
| Rain in DTW on 2026-12-31 | 7% | waiting |
| Rain in ORD on 2026-12-31 | 5% | waiting |
| Rain in SAT on 2026-12-31 | 4% | waiting |
| Rain in AUS on 2026-12-31 | 2% | waiting |
| Rain in DFW on 2026-12-31 | 3% | waiting |
| Rain in HOU on 2026-12-31 | 2% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `4994bc9bd2d7d6c97a8f`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
