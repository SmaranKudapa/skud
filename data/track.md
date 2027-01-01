# Skud's track record

Predictions written down the evening before, then scored. 91 so far since 2026-12-30, 40 answered.

![Of the times it said 70%, how often did it happen? On the dashed line is perfect.](track.svg)

| | Predicted | Answered | Better than knowing only the past |
|---|---|---|---|
| Rain | 43 | 20 | too early |
| Heat | 24 | 8 | too early |
| Markets | 24 | 12 | too early |

"Better" compares the average squared miss with that of somebody who only knows how often it usually happens. Below 0 is worse. Fewer than 30 answers say nothing.

| Newest | Chance | Happened |
|---|---|---|
| Rain in PHL on 2027-01-02 | 61% | waiting |
| Rain in BOS on 2027-01-02 | 12% | waiting |
| Rain in NYC on 2027-01-02 | 52% | waiting |
| Above 74°F in HOU on 2027-01-02 | 78% | waiting |
| Above 62°F in LAX on 2027-01-02 | 51% | waiting |
| Above 39°F in PHIL on 2027-01-02 | 92% | waiting |
| Above 61°F in DEN on 2027-01-02 | 16% | waiting |
| Above 77°F in AUS on 2027-01-02 | 79% | waiting |
| Above 70°F in MIA on 2027-01-02 | 83% | waiting |
| Above 37°F in CHI on 2027-01-02 | 92% | waiting |
| Above 45°F in NY on 2027-01-02 | 6% | waiting |
| KO moves more than 2% on the trading day after 2026-12-31 | 2% | waiting |

**Can it be checked?** Every line of [track.jsonl](track.jsonl) holds a fingerprint of the line before it, so no prediction can be changed or taken out later without breaking all that follow, and the history of this branch shows when each one arrived. The newest is `8d0e45cf90ea4cc26fa8`. `python -m lab.track check` goes through all of them. The rules are in [lab/track.py](https://github.com/SmaranKudapa/skud/blob/main/lab/track.py).
