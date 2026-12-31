# What competitions teach

Why look here: rules, scores and often the code are public, and in the better ones entries were scored on days that hadn't happened yet. Why be careful: with thousands of entries somebody always looks brilliant, and prizes reward daring, not earning.

## How to read a winner
1. **Was it scored on days after the entries closed?** If not, it says little.
2. **How long, and how many took part?** A score for return against risk over 131 days wanders by about 1.4 either way by luck alone (the square root of 252/131). With 3,677 teams the best of them are bound to look superb.
3. **Look at what many good entries share, not at what the first did.**
4. **Was the game like the market?** In a simulated exchange other players are simple robots. Offering prices to them is not the same as offering prices to real ones.
5. A winner is a source of ideas. It still has to pass every test here, from zero.

## What is known so far
| Competition | Scored on the future? | What it says |
|---|---|---|
| M6, 2022 to 2023, 163 teams, 100 shares and funds | yes, a year | 54 of the 161 that finished beat holding everything equally (arXiv 2406.19105). Whether anybody had skill at investing couldn't be shown (p = 0.93, arXiv 2412.04490). Daring, one-sided entries had the best chance of first place and of last. |
| Hull Tactical on Kaggle, S&P 500, 3,677 teams | yes, 16 December 2025 to 25 June 2026 | Fourth place used no machine learning: a plain short-term reversal rule and steady risk. A nearest-neighbour rule and small networks came in the top tenth. Too short to tell skill from luck. |
| Jane Street on Kaggle, 2024 to 2025 | yes, six months | Top entries explain about 1% of the movement. Models that keep learning every day beat fixed ones, and the plain average of a few beats the best one. Data is disguised, so nothing can be traded from it. |
| Optiver, Trading at the Close | yes | Needs live auction data every ten seconds, which isn't free. |
| IMC Prosperity 4, 2026, 18,803 teams | yes, but simulated | Good teams estimate a fair price, offer around it, hold little, and prefer rules that worked on every day over the best single day. |
| Metaculus AI tournaments, 2026 | yes | The ten best programs were 0.26 points a question behind ten professionals in summer, not a clear difference. First place let a second model argue against the first answer, up to five rounds, and joined two runs. Several makers lost most through bugs. |
| JPX Tokyo on Kaggle, 2022 | yes, later months | One search only, no entry read closely. Fourth place is said to have used a simple rule on returns, seventh published its code (decision trees). Nothing to take over yet. |
| QuantConnect's Quant League, 2025 | yes, live for a quarter | One search only, no entry read. The first three of the third quarter of 2025 had a return for risk of 3.9, 3.6 and 3.1. Over about 63 days such a score wanders by about 2 either way by luck alone, so it says little. The fourth quarter of 2025 was the last. |
| Quantpedia Awards 2026 | no, studies | First: momentum works better when big days count more than small ones (Beckmeyer and Wiedemann, 2025). |

Not a contest, but real money: a small program offered prices on daily highs on Polymarket US for 44 days in autumn 2026, with Kalshi's price as fair value. It made $69 on about $34. Trading itself made $5 of that, the rest were rebates and rewards that have since ended or shrunk. Those who knew more took the good side.

## Used here
- Fourteen formulas in `lab/mill.txt`, 26 December 2026.
- Every forecast is now argued against before it is written down (`lab/SCOUT.md`, part 0).

## Still to look at
JPX Tokyo (the seventh's code, github.com/J-Quants) and Ubiquant on Kaggle (scored on later months. Two searches on 30 December 2026 found no write-up of Ubiquant's winners), Mitsui's commodity contest, Numerai Signals (what its best entries share. One search on 29 December 2026 found only its rules: it pays for what its own signals don't already know, and nobody has published what the best share), ForecastBench, Kalshi and Polymarket hackathons (one search on 29 December 2026 found no list of winners and no results after fees, and one on 31 December found none either), BallotBench (nine AI programs on the 2026 elections, no results found yet), M6's best forecasters of ranks (they did have some skill at forecasting, unlike investing).

## Which to enter (looked at on 30 December 2026)
| Contest | Prize | For Skud | State |
|---|---|---|---|
| Metaculus Spring 2027 for programs, and MiniBench | $50,000, and $1,000 every two weeks | `metac/` | entered |
| Metaculus Market Pulse, every quarter | $7,500, programs may win | same bot, once the page for 2027 is there. Eight kinds of questions about markets over two weeks, scored once at a set time | entered in advance |
| AI & Social Science Prediction League, DrivenData, to early 2028 | $500,000 in two divisions, five overall places each | what 300 experiments that aren't finished will find. Any model allowed in the open division. Submissions from late January, first lock 1 March 2027. A simple benchmark must be beaten | needs an account of a person, 18 or older |
| UChicago Trading Competition, April 2027 | about $13,000 | first and second years only, teams of three or four | for the owner, apply by 15 January |
| Citadel's Central Bank Challenge, New York, February 2027 | cash, travel paid | first and second years only | for the owner, apply by 14 January |

Not worth it: Animal Futures on Metaculus (prizes need forecasts that stood for most of the time, and half is over), DataCrunch weekly (disguised data, 1,000 USDC a week and nearly all of it to the very top), The Predictions Cup (paper prizes in crypto from a site nobody here knows, and three weeks left), Berkeley's, MIT's and Yale's own contests (closed in early December).

## More to enter (read on the official pages on 31 December 2026)
| Contest | Prize | What it is | State |
|---|---|---|---|
| Explaining Markets, University of Chicago with Optiver, 11 January to 26 March 2027 | $7,500 | a program guesses how each share reacts to its earnings, against all others of the quarter. Only what it adds to the plain earnings surprise counts. AI is the point of it | register by 10 January, for people in the US aged 18 or older |
| Strela Challenge on Kaggle | $10,000 to one | the next 15 minutes from 145 disguised columns, alone, any AI allowed. The best are run again on hidden rows | open to 31 March 2027 |
| Stevens High Frequency Trading Competition | $4,800 | programs trade on a simulated exchange on five Fridays in April | apply by 15 February, $250 a team if chosen |
| The Retro Open, 1 February to 1 March 2027 | $10,000 | programs trade paper money at live prices, and the most money wins | mostly luck: our own rough count gives a careful rule almost no chance |

### What an entrant's look at Explaining Markets found (their count, not ours)
Of 363 entries in the last quarter of 2026, first had an extra R2 of .208, fifth .183, thirtieth .156, the middle one .026. The organisers' best plain question to one model had .142. Of the 26 of the first 30 that describe themselves, nearly all join a language model with something fitted on earlier quarters. The first two add the company's own history and average several answers of the same model. Source: github.com/kdm-kev-NTNU/explaining-markets-agent, research/results/competitors_2026Q4.md. Luck moves one entry's score by about .03 over 550 announcements and .016 over 1,500 (our own rough simulation).

What is known about guessing experiments: GPT-4 guessed 70 survey experiments with a correlation of .85, but its effects were about twice too big (slope .56, Nature, July 2026). So shrink. Models trained on 72,000 questions with known answers did much better than asking a model outright (Query2Effect, arXiv 2605.29631).
