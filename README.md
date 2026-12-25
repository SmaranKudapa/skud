# Skud

Looks for trading strategies, throws out the fakes, paper trades the rest, and learns from what goes wrong. Pretend money only: the one place that sends orders (`skud/lives.py`) can reach nothing but Alpaca's practice account. Not financial advice.

## The agents
| Agent | Job |
|---|---|
| Scout | Six separate islands (trend, rebound, steady, wild, funds, companies) each think up strategies in their own way |
| Tester | Backtests each one, runs six checks and measures why each failure failed |
| Judge | Opens the sealed years, once per family of strategies |
| Trader | Paper trades the best 20 on today's market, every trading day, and keeps tracking benched ones |
| Coach | Benches what slips, brings back what recovers, and learns which fix cures which failure |

They run four times a day. A price check during market hours updates today's gains, hourly from GitHub and every ten minutes from a computer.

## How it learns
- Every failure gets a measured **cause**: costs, luck, a falling market, a wild market, one good spell, a useless exit, fragile numbers.
- Each cause has a list of possible **fixes**. Fixes are tried on real failures and scored, and the ones that work are used more.
- Code is on `main`. Results are on the `data` branch, saved after every agent, and the dashboard reads them from there.
- Scout starts from 26 published ideas, most of them found in public libraries ([QuantConnect](https://github.com/QuantConnect/Tutorials), [je-suis-tm](https://github.com/je-suis-tm/quant-trading)) and rewritten here from their descriptions. They get no head start in the checks.
- When a strategy slips on paper it is **benched**, not deleted. It is studied, up to three repaired copies are tested, and it comes back if it recovers.
- The twenty paper slots go to **different bets**. Two strategies that mostly own the same things share one slot. Every island may hold at least three.
- A paper slot goes to strategies that passed, then to the closest others. Those must still beat plain savings (4% a year) and work on $300.
- The **companies** island searches the 1,000 most traded US companies. The list is made fresh for each year from what was known the day before it began, so companies that later failed are in it. It starts in 2017.
- Older prices come from Tiingo and stay in the runner's private cache, never in this repo.
- **The team** shares one pot between up to eight strategies that earn at different times. The recipe is tested year by year using only earlier years, on ideas that were never bred from results, and only when the pool has doubled.
- At least a quarter of ideas stay **random**, as a control group. If learned ideas stop beating them, the random share rises to half.
- Sealed results never steer the search. A strategy bred from an opened family can only be called good by passing a paper exam: every 60 days, ahead of SPY and 99.8% of random picks.

## Three practice accounts
`skud/lives.py` trades three ways side by side in one Alpaca paper account, each with $33,000 of practice money:
- **Skud only** holds what the paper strategies hold, plus a small share for near misses from the watch list.
- **Full send** buys any stock as soon as strongly good news about it lands, and sells it at the close of the next trading day. It looks every minute, and a free language model reads the headlines. The free feed itself comes in batches every half hour.
- **Mix** does half of each.

An account that has lost 30% is sold, stays on the record, and starts over. Every order is checked against what Alpaca really holds before the next one, and any mismatch stops everything. The workflow **practice switch** stops them within a minute. What orders really cost, and which kinds of news paid, feed back into the research, but only the lab's tests can make an idea count as passed. `lab/instant.py` tests the news rule on eight months of headlines, which is all there is for free.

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
