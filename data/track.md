# Skud's track record

Predictions written down the evening before, then scored. 108 so far since 2026-12-30, 40 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 60 | 20 | too early |
| Heat | 24 | 8 | too early |
| Markets | 24 | 12 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| Rain in PDX on 2027-01-02 | 96% | waiting |
| Rain in LAX on 2027-01-02 | 1% | waiting |
| Rain in SFO on 2027-01-02 | 98% | waiting |
| Rain in SEA on 2027-01-02 | 79% | waiting |
| Rain in DEN on 2027-01-02 | 4% | waiting |
| Rain in MSP on 2027-01-02 | 4% | waiting |
| Rain in DTW on 2027-01-02 | 7% | waiting |
| Rain in ORD on 2027-01-02 | 4% | waiting |
| Rain in SAT on 2027-01-02 | 16% | waiting |
| Rain in AUS on 2027-01-02 | 35% | waiting |
| Rain in DFW on 2027-01-02 | 69% | waiting |
| Rain in HOU on 2027-01-02 | 7% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `69a2c83eae588c3d09e5`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
