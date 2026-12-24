# Ideas for prediction markets

## Running
- `rain_more` (rain in sixteen cities not used before) and `wet_month` (rain by the end of the month) were started by hand on 24 December. If one has no result, add its name to `queue.txt`.

## Waiting, best first
- **Texas's peak power demand.** Asked daily since late August 2026, settled by the grid operator. Demand follows temperature closely, and the temperature forecast is free. Check that hourly load can be read freely.
- **The Treasury's cash balance.** The Daily Treasury Statement is out every afternoon and taxes and bond payments fall on known dates. Asked weekly since October 2026, so too few until spring.
- **Ships, without Hormuz.** `ships.py` was 9 cents ahead on the seven quieter passages, but on 27 bets, and picking them out afterwards proves nothing. Look again when there are 100 new weeks, using new weeks only.
- **Jobless claims and leftover season patterns.** The seasonal adjustment is multiplicative and known to go wrong around holidays (BLS method notes, Dallas Fed 2022). Needs first releases, not revised numbers.
- **Which polls drop out of an average next.** `polls.py` only used the last value and broke even. The list of polls in the average would say more, if it can be read freely.

## Turned down
- **Tomorrow's high from a better mix of forecasts, or bets made in the afternoon.** A 2026 paper (arXiv 2609.23969) finds the crowd beats every public forecast on tomorrow's high, and an open project with 19,549 station days finds its lead largest in the late afternoon.
- **Diesel by the day, gas by the week.** `pump.py` showed the crowd already prices in where gas is going. The same page shows diesel.
- **S&P 500 and Bitcoin levels against option prices.** Five independent projects in 2026 found Kalshi about as good as options, or an edge that vanished once real fills were simulated.
- **Rotten Tomatoes scores fall as more reviews arrive.** Plausible, but there is no free, allowed history of scores by hour.
- **Anything on sports.** Biggest crowds, professional prices.

## Learned
- 2026-12-24: Numbers from official sources that are mostly decided early (rain, airport passengers, mortgage rates) all came out 10 to 15 cents a bet ahead, but on fewer than 100 bets each.
- 2026-12-24: Charts have a memory and the crowd knows it: betting on or against yesterday's number one broke even.
- 2026-12-24: "They won't say it" was a little ahead, on 33 bets. Too few to say anything.
- 2026-12-24: Kalshi keeps its older trades, so months after the archive can be tested (`later.py`). Prices from there are never kept or shown.
- 2026-12-24: On new months, airport passengers stayed ahead (+5.5 cents, 29 bets) and mortgage rates did not (-18 cents, 12 bets). Being 14 cents ahead on 46 bets meant very little.
- 2026-12-24: Weekly poll averages broke even, on only 25 bets: most weeks no range looked wrong enough.
- 2026-12-24: First looks at quakes and at airport passengers by the day lost money. Ships were 3 cents ahead on 59 bets, well within luck.
- 2026-12-24: Gas prices keep their direction 86% of the time, and betting on that still lost 2 cents a bet on 285 bets. A pattern anybody can see on the source's own page is already in the price. Look for answers that need two sources put together, or a sum.
- 2026-12-24: Rain on 658 new bets in twenty cities: 2.5 cents ahead, 9% likely to be luck. In the old months it had been 15 cents. Real edges, if any, are far smaller than a first look suggests.
