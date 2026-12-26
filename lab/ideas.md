# Ideas for prediction markets

Last round: 2026-12-26. One test: the likelier answer in political questions. Three ideas turned down

## Waiting, best first
- **The likelier answer in politics, on the other half.** `favourites.py` used every second question of 2026. If it passes or comes close, the other half has never been looked at.
- **Official numbers, all together, with a real forecasting model.** Counted on 26 December 2026: not yet. The weekly and monthly numbers not used so far have about 300 questions since their series began, so at most 150 bets, and at 5 cents a bet that passes about 1 time in 14. Look again in summer. Airports, mortgages and pump prices were each tested alone with a simple rule and had too few bets to pass (`power.py`: 114 bets need 9 cents to be found 1 time in 5). Put every weekly or monthly number that Kalshi asks about and that has a free, first-published history
  into ONE test: one free forecasting model (Chronos or TimesFM, both open), the full history, one set of rules, one bet per question. Only questions and months not used before count.
- **Weekly power prices.** Asked since October 2026 for seven regions (`KXERCOTNORTHW`, `KXERCOTWESTW`, `KXERCOTHOUW`, `KXMISOINDW`, three for PJM). The answer is a plain average of a week's real-time prices, Friday 22:00 to Friday 22:00 UTC, so by Wednesday most of it is known, and the day-ahead price says a lot about the rest. A sum of two sources, with little trading. Free, no login: ERCOT report 13061 (real-time by year), 13060 and 12331 (day-ahead) through `misapp/servlets/IceDocListJsonWS?reportTypeId=`, MISO's `marketreports/YYYYMMDD_rt_lmp_final.csv`. Only nine weeks so far, and the regions move together, so write the rules now, follow it live, and find a free source for this week's real-time prices first.
- **Texas's peak demand, live.** `peak.py`: the data agree with 99.8% of 1,196 past answers, and it came out 8 cents ahead, but only 20 bets were cheap enough and could be filled. Little is traded in the morning. Follow it live with the same rules.
- **Rain by the end of the month, again.** `wet_month.py` came out 6 cents ahead on 82 bets, with our records matching all 1,004 past answers, but from only ten or so different months. Look again when there are more, on new months only. It takes a sum of two sources, which is what we were looking for.
- **The Treasury's cash balance.** The Daily Treasury Statement is out every afternoon and taxes and bond payments fall on known dates. Asked weekly since October 2026, so too few until spring.
- **Ships, without Hormuz.** `ships.py` was 9 cents ahead on the seven quieter passages, but on 27 bets, and picking them out afterwards proves nothing. Look again when there are 100 new weeks, using new weeks only.
- **Jobless claims and leftover season patterns.** The seasonal adjustment is multiplicative and known to go wrong around holidays (BLS method notes, Dallas Fed 2022). Needs first releases, not revised numbers.
- **Which polls drop out of an average next.** `polls.py` only used the last value and broke even. The list of polls in the average would say more, if it can be read freely.

## Turned down
- **The likelier answer in anything but politics, far from the end.** The same study (arXiv 2602.19520) finds prices pressed towards the middle there too, but only 114 such bets with two weeks or more to go could be filled before July 2025, sports left out. Too few to pass.
- **Always "no", because nothing ever happens.** 73% of Polymarket's questions end in no, but the bot everybody writes about has shown no real results, and prices already know. Of what is left of the idea, `favourites.py` tests the part with evidence.
- **Against the likelier answer in weather questions.** The same study finds those a little too dear in the last two days. That is temperatures again, where four careful tests lost to the price.
- **Open-weight models' share of AI use.** The same page as `aishares.py`, which came out 6 cents behind.
- **The overnight lending rate (SOFR) by the day.** 97 questions, and the rate mostly moves by a hundredth of a point or not at all. At most 50 or so bets, which can't pass.
- **Jobless claims, oil stocks, the oil reserve and mortgage applications, together.** Counted on 25 December 2026: 71, 17, 27 and 10 questions since Kalshi's present series began. At 5 cents a bet that passes about 1 time in 14. Nothing found says the crowd is far enough off: a study of 52 weeks of claims (CEI, November 2026)
  calls them one of its weaker numbers, but names no forecast that beat it. Back on the list when there are 400 questions.
- **Shares of AI use on OpenRouter by the week.** 19 weeks for four companies, too few on their own. Whether the data may be used was not checked.
- **The same question on Kalshi and Polymarket.** Three 2026 measurements: real gaps have a middle value of 0.78 cents, 0 of 1,080 checks paid after fees, and which one leads depends on the subject. For the Fed it is Kalshi.
- **Copying one good account's trades live.** Reichenbach and Walther (2026): worth nothing after one to three blocks, a few seconds. `wallets.py` tests the slower version, where several agree.
- **Letting an AI trade freely.** Six models lost 16 to 31% on Kalshi in 57 days (arXiv 2604.07355). One that wrote its chance down first made 80% in a month (arXiv 2607.06166), which is one month. So `ask.py` keeps score before anything else.
- **Temperatures, once and for all.** Four people published careful tests in 2026 (ethanliii, MiguelTheGamer, SomeGuy966 and MaxKrupnick on GitHub), with better forecasts than ours and thousands of questions. All of them lost to the price, by 2 cents a bet or 6 to 21%. Our live bets on tomorrow's high run on as they are, with little hope.
- **Flights cancelled this week.** A sum that is mostly known by Wednesday, which is what we look for. But the count comes from FlightAware, which objected to its use for betting, and the official count is out months later.
- **Order books: which side is waiting, how wide the gap is.** Tested on 766 million Polymarket trades (arXiv 2612.15568): lost 14 to 53% after costs, and what looked like a doubling in the past lost half on new months.
- **Inflation and jobs numbers against the experts.** A Federal Reserve paper and Bloomberg (2026) find the crowd about as good as Wall Street's forecasts. `inflation.py` broke even.
- **Tomorrow's high from a better mix of forecasts, or bets made in the afternoon.** A 2026 paper (arXiv 2609.23969) finds the crowd beats every public forecast on tomorrow's high, and an open project with 19,549 station days finds its lead largest in the late afternoon.
- **Diesel by the day, gas by the week.** `pump.py` showed the crowd already prices in where gas is going. The same page shows diesel.
- **Flu hospital stays.** A study (Dudley and Magdaleno, Epidemics, 2026) found the CDC's combined forecast beats Polymarket's prices, but Polymarket stopped asking in September 2026. If it asks again, this goes to the top: the forecasts are free on GitHub (cdcepi/FluSight-forecast-hub).
- **S&P 500 and Bitcoin levels against option prices.** Five independent projects in 2026 found Kalshi about as good as options, or an edge that vanished once real fills were simulated.
- **Rotten Tomatoes scores fall as more reviews arrive.** Plausible, but there is no free, allowed history of scores by hour.
- **Anything on sports.** Biggest crowds, professional prices.
- **Rain tomorrow.** Four looks: 15 cents ahead, then 2.5, then 1.9 cents behind in sixteen cities never used before. The live bets run on, but no more variations.
- **Posting offers and waiting.** `patient.py` lost 9 cents a bet on 9,409 offers, `house.py` 4 cents. Our offers are only taken when the price is about to go through them.

## Learned
- 2026-12-26: How a study counts matters more than its size. Political prices look badly off when every trade has a voice (slope 1.8), and much less when every answer has one (1.28). Expect the smaller number.
- 2026-12-26: Kalshi's list of settled questions holds long questions only if they ended early. "Before 2027" is in it when it happened and missing when it hasn't yet. Leave out every deadline after the data end.
- 2026-12-26: Politics is where the bets are: 6,300 questions settled between February and December 2026, about one in four with a bet that could be filled.
- 2026-12-25: Which AI is used most today (`aishares.py`): 6 cents a bet behind, on 62 bets from 374 questions, though our data matched 99.2% of 2,888 past answers. Too few to say how bad it is, but nothing speaks for it. The first draft beat somebody who only knew yesterday's number by 12 cents. The real crowd wasn't that naive, and on most questions no price looked wrong enough. Beating a made-up crowd says little, and once more what stands on the page itself was in the price.
- 2026-12-25: Repeated Time Seventeen's paper on 118 million of their trades (`seventeen.py`). Same as theirs: answers under 10 cents pay 0.2 cents less than they cost, answers over 60 cents pay 0.5 to 0.8 cents more. Fees eat that. Not the same: the direction of a trade can be guessed from the price move
  67% of the time here, 50% in the paper, however we counted. New: the first big trade in a question is no better than its price, 0.4 cents ahead, give or take 0.3, on 16,519 before any fee.
- 2026-12-25: Even accounts with a long proven record were only 1.5 cents a bet ahead at their own price when three of them agreed. Half a day later it was 1 cent, and after fees 1 cent behind, on 974 bets. Seeing what winners do is not enough.
- 2026-12-25: The bot that made $5,516 betting "they won't say it" came too late to copy: 2 cents a bet ahead from February to June, nothing from July on, over 3,041 bets. Once an edge is told, it goes.
- 2026-12-25: People who show real results made money in narrow places for a short time: words in speeches ($5,516 in two months, then the edge shrank), or picking single questions by hand after a scan. The scan alone broke even on 263 questions.
- 2026-12-25: Learning from each kind of question's own past mistakes was 2 cents a bet ahead on 819 bets, 7% likely to be luck, and most of it was New York and Chicago temperatures. Not enough, and it leaned on half the years.
- 2026-12-25: A step out of line with its neighbours was usually right: 1 cent behind on 735 bets. Most were Bitcoin and stock index levels, where professionals keep the ladder straight.
- 2026-12-24: The largest study so far (766 million trades, arXiv 2612.15568) found no way to profit from Polymarket's prices alone at any real size. Edges have to come from knowing something, such as a number that is nearly decided.
- 2026-12-24: Numbers from official sources that are mostly decided early (rain, airport passengers, mortgage rates) all came out 10 to 15 cents a bet ahead, but on fewer than 100 bets each.
- 2026-12-24: Charts have a memory and the crowd knows it: betting on or against yesterday's number one broke even.
- 2026-12-24: "They won't say it" was a little ahead, on 33 bets. Too few to say anything.
- 2026-12-24: Kalshi keeps its older trades, so months after the archive can be tested (`later.py`). Prices from there are never kept or shown.
- 2026-12-24: On new months, airport passengers stayed ahead (+5.5 cents, 29 bets) and mortgage rates did not (-18 cents, 12 bets). Being 14 cents ahead on 46 bets meant very little.
- 2026-12-24: Weekly poll averages broke even, on only 25 bets: most weeks no range looked wrong enough.
- 2026-12-24: First looks at quakes and at airport passengers by the day lost money. Ships were 3 cents ahead on 59 bets, well within luck.
- 2026-12-24: Gas prices keep their direction 86% of the time, and betting on that still lost 2 cents a bet on 285 bets. A pattern anybody can see on the source's own page is already in the price. Look for answers that need two sources put together, or a sum.
- 2026-12-24: Rain on 658 new bets in twenty cities: 2.5 cents ahead, 9% likely to be luck. In the old months it had been 15 cents. Real edges, if any, are far smaller than a first look suggests.
- 2026-12-24: The published gains of people who post offers don't carry over to somebody who posts a day ahead and walks away.
