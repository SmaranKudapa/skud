# Skud

Looks for trading strategies, throws out the fakes, paper trades the rest, and learns from what goes wrong. Pretend money only: the one place that sends orders (`skud/lives.py`) can reach nothing but Alpaca's practice account. Not financial advice.

## The agents
| Agent | Job |
|---|---|
| Scout | Six separate islands (trend, rebound, steady, wild, funds, companies) each think up strategies in their own way |
| Tester | Backtests each one, runs six checks and measures why each failure failed |
| Judge | Opens the sealed years, once per family of strategies |
| Trader | Paper trades every different idea worth watching on today's market, every trading day, benched ones included |
| Coach | Benches what slips, brings back what recovers, and learns which fix cures which failure |

They run four times a day. A price check during market hours updates today's gains, hourly from GitHub and every ten minutes from a computer.

## How it learns
- Every failure gets a measured **cause**: costs, luck, a falling market, a wild market, one good spell, a useless exit, fragile numbers.
- Each cause has a list of possible **fixes**. Fixes are tried on real failures and scored, and the ones that work are used more.
- Code is on `main`. Results are on the `data` branch, saved after every agent, and the dashboard reads them from there.
- Scout starts from 26 published ideas, most of them found in public libraries ([QuantConnect](https://github.com/QuantConnect/Tutorials), [je-suis-tm](https://github.com/je-suis-tm/quant-trading)) and rewritten here from their descriptions. They get no head start in the checks.
- When a strategy slips on paper it is **benched**, not deleted. It is studied, up to three repaired copies are tested, and it comes back if it recovers.
- Everything on paper is a **different bet**. Of two strategies that mostly own the same things, only the stronger is tracked. The more are tracked, the stricter the test for being called proven, because luck gets more tries. The best 20, at least three from every island, are the core that the practice accounts follow.
- A paper slot goes to strategies that passed, then to the closest others. Those must still beat plain savings (4% a year) and work on $300. And they must have decided well: at least one standard error ahead of always holding their own usual mix, except for one in twenty, drawn by lot, for comparison. Older ones that don't may finish 60 days.
- **Ideas with a reason.** Besides random parts there is one short list, fixed beforehand: whichever of stocks and bonds fell behind is bought for the last days of a month, when funds with a fixed mix must buy it. These ideas must also beat the same rule on other days and their own usual mix at every month's end. Their hidden years are used up, so they never sit that exam.
- The **companies** island searches the 1,000 most traded US companies. The list is made fresh for each year from what was known the day before it began, so companies that later failed are in it. It starts in 2017.
- Older prices come from Tiingo and stay in the runner's private cache, never in this repo.
- **The team** shares one pot between up to eight strategies that earn at different times. The recipe is tested year by year using only earlier years, on ideas that were never bred from results, and only when the pool has doubled.
- At least a quarter of ideas stay **random**, as a control group. If learned ideas stop beating them, the random share rises to half.
- Sealed results never steer the search. A strategy bred from an opened family can only be called good by passing a paper exam: every 60 days, ahead of SPY and 99.8% of random picks.

## Nine practice accounts
`skud/lives.py` trades nine ways side by side in one Alpaca paper account, $10,000 of practice money each, so every order goes out at its true size:
- **Skud only**, **Top three**, **Near misses** and **Half SPY** follow the research in different ways.
- **Full send** buys any stock as soon as strongly good news about it lands and sells at the close of the next trading day. **Quick news** sells after half an hour. **Bad news** buys after bad news instead. A free language model reads the headlines, which come in batches every half hour.
- **Mix** is half Skud, half Full send.
- **Monkey** buys random stocks. Whoever can't beat it knows nothing.

An account that has lost 30% is sold, stays on the record, and starts over. Fees are taken off on top of what Alpaca charges, which is nothing. Every order is checked against what Alpaca really holds before the next one, and any mismatch stops everything. The workflow **practice switch** stops them within a minute. Only the lab's tests can make an idea count as passed. `lab/instant.py` tested the news rules on eight months of headlines, all there is for free: none beat SPY.

## Six lives on Kalshi's questions
`lab/stakes.py` bets pretend money at the prices and amounts really on offer, $10,000 a life: **Weather**, **Forecaster** (a dozen questions a day, answered without seeing a price), **Careful**, **Full send**, **Favourites** and **Monkey**. Nothing is ever sent to Kalshi. Its book is kept encrypted, because Kalshi's data may not be passed on, and only totals are shown.

### From $5
`lab/climb.py` starts with $5 and tries to get as high as it can, five tries at a time, each betting in another way. Below $1 a try is over, stays on the record, and the next begins. It learns how far to trust Skud's opinion on each subject and at each kind of price, and which way climbs highest. The coach passes that on. In a fair game one try in ten reaches $50 by luck alone, so a high one proves little.

### On average, not just this one life
`lab/replay.py` starts every kind of life on hundreds of past days and follows it with the same rules: a year for stocks, three months for Kalshi's questions, never touching the hidden years. The dashboard shows the average, the range eight in ten fall into, and how far off the average may be. News can only be replayed for half a year, and the forecaster not at all.

## The forecasting contest

`metac/` enters [Metaculus's tournaments for programs](https://www.metaculus.com/futureeval/participate/): the Spring 2027 season from 25 January, and the two-week MiniBench. No money is staked. Three times Claude answers each question: once from how often such things happen, once from what is going on now, and once arguing against both. The three are mixed. The part that reads the web can only search and read, and never sees the key that hands answers in. Which questions were answered is public at once, how they were answered only on Metaculus, once a question is over.

## The track record
`lab/track.py` writes some forty predictions down every evening (rain, heat, how much prices will move), each chained to the one before by a fingerprint, and scores them in public: [what it said and what happened](https://github.com/SmaranKudapa/skud/blob/data/data/track.md).

## The breaker
Whatever passes every check is attacked at once by `lab/breaker.py` (mills) or `skud/breaker.py` (strategies), with marks fixed beforehand: equal stretches of time, without its best stretches, close relatives, bought late, at real costs, at other times, and whether a simpler rule does as well. It ends as survived, cracked or broke. It can only take away, never prove. Paper trading and the breaker use what practice orders have really cost (`skud/real.py`), counted by day and with purchases and sales averaged apart.

## The formula mill
`lab/mill.py` tries short stock-picking formulas from `lab/mill.txt` by the dozen. Years 2017 to 2020 decide who may go on, 2021 and 2022 are the exam, and 2023 on is opened once for whoever passes it.

## Prediction markets
`lab/bets.py` and the experiments that use it test yes-or-no questions the same way: rules first, real prices somebody paid, fees, luck, and months kept hidden. Past prices are [a published record of every Kalshi trade](https://huggingface.co/datasets/TrevorJS/kalshi-trades) (CC-BY 4.0). `lab/live.py` makes paper bets on tomorrow's highs from offers on Polymarket, and `lab/club.py` on rain, airport passengers and mortgage rates from offers on Kalshi, of which only totals are shown. `lab/ask.py` has a language model answer a dozen questions a day without seeing the price. No code here can place a bet.

New ideas are looked for every day by the method in `lab/SCOUT.md` (and `lab/SCOUT-stocks.md` for stock experiments). A coach (`lab/coach.py`) works out after every test which kinds of idea come closest and where to look next. The method: evidence that the answer is predictable, and a reason the crowd may miss it, before anything is tested. Ideas and what was learned are in `lab/ideas.md`. Adding a name to `lab/queue.txt` gets it tested. The luck bar rises with every idea.

## The checks
Fixed in `skud/checks.py` before anything was scored: costs (double trading costs, and penny fees on a $300 account), luck, SPY (better than just holding it, or steadier when mixed with it), eras, exit (selling early must beat not doing so), nudge, sealed years. The luck bar rises with every idea tried, and the sealed bar with every family that sits it.

## Run it
```bash
pip install -r requirements.txt
python -m pytest -q tests
python -m skud.run all --practice    # bundled prices, no keys
python -m skud.run prove             # made-up markets: does it tell real from fake, and does learning help?
```
Real runs need `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY` as Actions secrets. A Trading account's paper keys work, and so do a Broker sandbox's client ID and secret. The practice accounts need `ALPACA_NEWS_ID` and `ALPACA_NEWS_SECRET`, the paper keys of a Trading account.

It can also run in the background on a Windows computer, with GitHub as the backup: see [`pc/`](pc). Whichever finishes a run first counts: `save.sh` refuses results that started from an older state.

## Left alone for a long time
`skud/uptodate.py` looks every day at how old each result on the `data` branch is, whether prices, forecasts, counts and trials in them still move, and how big everything has grown. If something has stopped, the workflow `up to date` fails. Research rounds may only add: `.github/scouts/allowed.py` refuses one that changes an old test, a rule that has run, a judge or a judge's numbers.

## Built on
- Fixing the part that failed, rather than starting over: QuantaAlpha (2026).
- A control group, because self-improving searches often don't beat fixed ones: EverMine (2026).
- Islands that rarely mix, to keep ideas different: QuantEvolve (2025), MadEvolve (2026).
- Expecting 26% less than the backtest: McLean and Pontiff (2016).
- Exits only where they suit the idea: Kaminski and Lo (2014).

## Limits
- The 1,000 companies only have prices since 2016, so six research years. The last fall of a company that goes bust can be missing from its prices.
- The list of 30 big stocks was picked today, so it leans towards winners. Random controls swap like for like, which removes most of that.
- Paper fills are simulated at the next day's close plus 0.05% a side and penny fees. The practice accounts send real orders to a paper account, which fills any size at the quoted price.
- Small real edges are usually rejected. See `data/proof.json`.
- "On trial" means not proven.
