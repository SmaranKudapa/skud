# Research night, 31 December 2026 (until 9:00 New York)

The plan: first look at the research itself, then build what follows from it. Newest at the bottom.

## Where is there any signal at all?
The first-step scores of every mill were compared with what pure luck would give (spread 1.0). What is above 1.0 is real difference between rules.

| Mill | Rules | Spread of scores | Real part |
|---|---|---|---|
| Formulas, single companies | 399 | 0.97 | none (at most 0.26) |
| When to hold a fund | 206 | 0.94 | none (at most 0.24) |
| Which funds to hold | 149 | 0.89 | none |
| 49 industries since 1926 | 107 | 1.87 | 1.6, and it came back in the exam |
| Questions on prediction markets | 204 | 1.37 | 0.9, mostly rules that lose |
| Games | 126 | 1.38 | 0.95, mostly rules that lose |

- More single-company formulas of the same sort are close to worthless: 754 rules, no more spread than dice. Chen and Dim (arXiv 2311.10685) find the same way of looking, family by family, foretells later years about as well as anything, and that whatever was there has mostly gone since 2004.
- In industries the signal is real and has faded: all ten that passed the exam were still ahead after 2000, but by 1.2 standard errors on average instead of 5.

## Do the strategies that pass keep working?
No. 26 had their sealed years opened: 3.6 standard errors better than luck before, -0.3 after. The 26 are much alike, so this counts as a handful of looks, not 26. And strategies made at random look too good to the luck check, most of all those that choose among ten broad funds. So the check itself is on trial: `lab/ruler.py`.

**Result: a map on the page "Learning", made again after every test (`lab/signal_map.py`), and new marching orders for the researchers.** Winners beyond luck exist in two places: betting ideas that use facts from outside (7 of 23 more than 2 standard errors ahead) and industries since 1926. Everything built from stock prices alone is dice.

## Do many weak habits of the crowd add up?
No. One model with 25 signs from the price page, learned and tried five times on months before 2025, was no better than the price itself. Not worth a test, so none was used up.

## The verdict on the luck check
It was crooked. 120 blind strategies for each list, ranked by made-up noise. Luck alone should let 5% through.

| List | Got through before | With the new stick |
|---|---|---|
| Ten broad funds | 28% | 8% |
| Sectors | 18% | 6% |
| Asset classes | 13% | 10% |
| Countries | 4% | 5% |
| Industries | 2% | 5% |
| All, all funds, stocks | 3 to 8% | the same |

- Cause: a strategy that could only buy ten hand-picked funds was compared with all funds. We picked that list knowing how well SPY and QQQ would do, and it was credited with our hindsight.
- Second finding: 669 of Skud's own random strategies, early years against later ones. A good early score said little about the later years (rank correlation 0.13), and once a steady mix is taken out, the best tenth of the early years was BEHIND later. The decisions themselves have earned nothing, only the taste for certain names.
- By the rules fixed beforehand both changes were due: random picks now come from the strategy's own list, and a strategy must beat always holding its own average mix (`checks-5`). Everything ever tried is tested again with it. The number on paper will shrink.
- Proof on made-up markets with the new checks (`data/proof.json`): of 4,818 strategies on markets with nothing in them, none passed. A planted pattern was found in 9 of 10 markets, so the check is stricter and not blind.

## Twelve researchers at once (from 06:56 UTC)
Each on one question: other measuring sticks, words, weather, official numbers, culture, politics and deadlines, stocks with long histories, how to do research, bugs (the new year first), the forecasting bot, competitions, and the prediction league.

## What the researchers brought (round one)
- **Other judges** (auditor): retests let 3 to 5% of worthless ideas through instead of 0.3%, the live proof was fooled by open bets, timing rules in wild markets passed 3 to 11 times too often at 1%. All straightened for tests from now on. The one betting idea that counted as passed, what they said last time, is back to waiting.
- **How to do research** (method): new betting ideas are judged only on months they have never seen (`lab/fresh.py`). In simulations that finds 2 to 3 working ideas in 100 instead of 1 and lets no more useless ones through. Four kinds of rules are marked as searched out.
- **Bugs**: ten, five of them would have struck in the first days of January. All fixed.
- **Weather**: a mix of five weather models misses tomorrow's high by 1.52 degrees, the one we use by 1.75. Kalshi's price is probably still better than both. `degrees.py` measures it, `degrees_price.py` decides in April whether temperature bets go on.
- **Words**: Kalshi stopped asking about sports announcers and Trump. A new test on questions from 4 January 2027 on (`words_2027.py`).
- **Deadlines**: yes was too dear on Polymarket a week after opening, until mid 2025. Since then only on the first day, which was not the question asked beforehand. Followed live (`bythen_live.py`).
- **Films**: followed live from 4 January (`films_live.py`), 100 films needed.
- **Official numbers**: too few settling days for a test before the end of 2028 (`totals.py`).
- **Stocks**: published ideas look like luck in large companies since 2006, the same as our own 770 tests. One test is worth running: funds of tax-free bonds in January (`januaryfunds.py`).
- **Forecasting bot**: smooth curves, a warning list of what other bots lost on, one retry.

## Everything tested again with the straight luck check (07:18 to 07:55 UTC)
- 7,893 strategies. Passed the luck check before: 143. Now: 8. Seven of them pass everything else too, and the hidden years of all seven had been opened already, without a pass.
- What their decisions are worth compared with always holding their own usual mix: -0.14 standard errors on average after costs, and only 1.4% are above 1.64, where luck alone gives 5%. So moving in and out has earned nothing in 18 years, in any list.
- Paper trading goes on for 936 of them. That is a record of what they do, not a claim that they are good.

## Round two
- **Economic numbers a month ahead**: a public study says a Fed forecast beats Kalshi's price 30 days before. It does not. A quarter of its "prices" came from nearly empty order books, where the middle is 50 cents for everything. With real offers the effect is gone. Turned down.
- **Hostile review** of tonight's code: five faults fixed, among them a weather download that could have lost days without a word. The new followers each ran a round on live questions without a crash or a leaked price.
- **The century rules, scored again with the straight stick**: nothing changes. Steady strength among 49 industries is real (3.7 to 5.0 standard errors from 1968 to 1999) and faded (0.7 to 1.8 since 2000, one rule 3.1).

## Round three (from 09:05 UTC)
- **January funds** (`januaryfunds.py`): closest of all stock ideas. 1.66% a January ahead of what the bonds explain in 22 years, and all four hidden Januaries ahead, but only by 0.8% before costs, so it did not pass (11.8% luck, 10% allowed). Followed for real time from today's close on, rules written before it (`januaryfunds_live.py`).
- **Funds with yesterday's prices** (`stale.py`): passed everything up to 2022, failed the hidden years.
- **Film scores**: how far they move in the last week is being measured on old versions of Wikipedia.
- **Nothing in time, on Kalshi's own past** (`bythen_past.py`): rules written, questions being listed.
- **A mistake of mine, corrected**: the map of signal had left out all stock ideas about WHEN to hold a fund, and I called stock ideas pure luck. They are the kind with most winners: 10 of 23 above 2 standard errors (luck: one half). Picking companies stays pure luck. But the best eight fell from 3.3 standard errors on known years to 0.5 on hidden ones. What is left is small. The month-end trade held up best, and is now asked of 1987 to 2002, years nobody here has touched (`monthend_old.py`).
- **The best find of the night: the end-of-the-month trade is real.** At the sixth-last close of a month, buy whichever of US stocks and long government bonds did worse so far (if they are 2% apart), sell at the month's last close. On 1987 to 2002, which nobody here had looked at, it was 0.36% a month ahead of usual (108 months, 0.05% luck). The first run said 0.40% and had a flaw in the data, which I corrected before believing it. Together with 2003 to 2022 and 2023 to 2026 it has now held in three separate stretches. It is small: a few percent a year on top of cash, four days a month, less than simply holding SPY. Followed on paper from January 2027.
- **Shaken** (`monthend_shake.py`, 1987 to 2022): ahead in all seven stretches of five years, with every gap from 0 to 6% (the larger the gap, the larger the gain), with small companies, foreign shares, company bonds and middling bonds in place of the two funds. And the days after give 0.25% and 0.29% back, as a push without news must. `payback.py` asks the hidden years whether that second half can be earned too.
- **The second half can't be earned** (`payback.py`): the month's winner made only 0.11% more than usual in the eight days after, 275 trades. The hidden years stayed closed.
- **What they said last time, audited** (`words_audit.py`): the flaw found tonight (questions that ended early were dropped) hardly mattered. Repaired: 4,287 bets, 3.4 cents ahead, 0.01% luck. And on the only kind still asked, company calls, it was 6.9 cents ahead on 308 bets from 145 calls (2.9 standard errors). That is what `words_2027.py` tests from 4 January on.
- **Year-round version** (`swap.py`): own stocks, step into bonds for the last four days of a month in which bonds fell behind. 11.0% a year against 10.2% from 1987 to 2022 after costs. It missed our strict luck bar (0.74%, 0.22% allowed) and is behind at double costs, so no pass, and the hidden years stay closed.
- **Weather** (`degrees.py`): five models together miss tomorrow's high by 1.58 degrees instead of 1.82, the low by 1.47 instead of 1.83, on 5,637 settled temperatures. Clear. Whether that is enough to beat Kalshi's price is asked in April.

## Second team, eight researchers (from 11:03 UTC)
Break the month-end trade. The same trade in other places. Other days on which funds must trade. Company calls, ready for January. New betting ideas with outside facts. Every page of the dashboard. A ledger of used-up data. What the stock bots should do now.

## The referee (11:10 to 11:40 UTC)
Asked by the owner: find out once and for all what is right and what is wrong about luck, and mend it before Skud runs by itself for long.
- `lab/referee.py` tests fifteen judges (sixteen with real prices) each Sunday and whenever one of them changes, on made-up worlds where the truth is known: worthless ideas made to look tempting, and ideas that work. A judge that is fooled more than twice as often as it promises, or finds fewer than half of what is there, sets off the alarm and turns red on the page.
- Two leaks were left. A bot on paper sat the same exam every 60 days for ever, each time at the full bar: about 4% false "proved" a round over all bots, up to a fifth in a year. Now all exams of a bot's life share one bar (a half, a sixth, a twelfth of it ...).
- Bots were benched at 2 standard errors, read daily: 15% of the bots that did exactly as expected, within a year. Now 2.5: 5%.

## Second team, handed in between 11:16 and 11:45 UTC
- **The end of the month is weaker than written above.** A third luck check was too kind: the twelve other times of a month that it compares with overlap. A sceptic who worked with other prices (French's library, FRED's yields) and his own code finds 1962 to 1986 0.12% a trade (0.9 standard errors), 1987 to 2002 0.46% (2.0), 2003 to 2022 0.78% (4.2). So only 2003 to 2022 is clear, not "three separate stretches". What does the work is buying SHARES after they lagged. Lagging bonds make no more than bonds make at every month-end. 20 months with gaps over 10% bring nearly half of all the gain. He is 85% sure that 2003 to 2022 wasn't luck and gives it even odds of still paying after costs. The follower from January 2027 stays as it is.
- Two tests ask whether the reason is right: `abroad.py` (25 funds in pairs, holders against controls) and `farshares.py` (Japan and Europe against their own bonds). Rules fixed before any price of theirs was read.
- **Ledger** (`lab/ledger.py`): which years and data have been used up by which ideas. A worthless idea that leans on the best of eight related ones passes 5% in 14% of cases. New tests divide their bar by 1 + half the related looks.
- **The page**: losses of 52 dropped bots were missing from the account's sum (-$446 shown, -$496 true), two faded kinds were called winners, "7 passed" though nothing has. Mended. An open page now asks for 8 KB a minute instead of 317.
- **The farm of bots shrinks.** No corner of the 7,893 strategies beats luck (the best real one of 558 scores 1.4, the best in empty made-up markets 1.5 to 4.7). 40 ideas a run instead of 200, a place on paper only for those whose decisions were worth something (1 standard error), and one in twenty of the others to compare with. Correction to what stands above: all bots swing together, so an average of -0.14 shows that nothing was found, not that deciding loses.
- **Earnings on Polymarket** (`earnings.py`): how often a company beat before, book or adjusted profit, a loss expected, how small the estimate is. These four beat the plain rate by 4.1 standard errors on 1,272 questions, but they were chosen after seeing 2026, so only 2027 can prove it.
- **A run that did nothing and said success.** GitHub's `contains('... monthend_live ...', 'monthend')` is true, because one name stands inside the other, so rerunning `monthend` was skipped without a word. Now names are compared whole.
- **Company calls**: what a company said 7 to 14 quarters ago still helps to guess what it says next (log loss better by .031 when only one newer call is known, 14 standard errors, 898 old calls). The same words in other companies of the industry help next to nothing. `words_old.py` follows it from 4 January beside `words_2027.py`. The price may know it already.

## Results after noon UTC
- **The referee's first full run: all 17 judges are straight.** Worthless ideas got through 0 to 1.5% of the time where 1% is promised (5.6% of 7, 5.1% of 5, 0.3% of 2 for the others). Of ideas that truly work, planted at four standard errors, 68 to 100% were found. The search for bots is the strictest: 1.0% of blind ones where 5% is allowed.
- **The month-end trade in Japan and Europe** (`farshares.py`, rules fixed first): 0.44% a trade above usual, 460 trades up to 2022, luck 0.001%. Japan 0.38%, Europe 0.52%, and 0.31% in the months when America's rule was quiet. So the push is real in the past, in three places. From 2023 on 0.27% a trade over 54 trades: ahead, but 14% luck where 10% was allowed, so NOT passed. It was known beforehand that these years alone would pass only 4 times in 10.
- **The same with 25 funds** (`abroad.py`): the holders' pairs are ahead by 0.15% a month (luck 0.3%), foreign shares and poorer countries most. But costs eat it, and it isn't clearly more than among the control pairs. Not passed.
- `monthend.py` with the straight check: known years 0.01% luck, hidden years 2.2% (1.4% before).
- **Timing rules on 76 fresh years** (`oldyears.py`, 1926 to 2002, rules fixed first). 63 rules on when to hold the market: their scores on 2003 to 2022 foretell those on the old years a little (rank correlation 0.34, p 1.2%), and 12 score above 2 there where luck gives 2.2. So such effects were real once: the days before a holiday most of all (5.4 and 4.6 standard errors). But none is above 1.65 in both old halves AND since 2003, and all nine survivors together made 0.65% a year since then, 0.29% after costs. Real, faded, not worth following. Which also says: the search itself can tell real from luck when it has enough years.
- **The whole way, from first test to "this one is real"** (tests/test_path.py). Four leaks mended: a repaired copy of a rule could open the same hidden years again and again (a dead signal would have been called good 1.8 times a year, now 0.06), a bot stayed "good" for ever after one pass, ideas that `fresh.py` passed weren't followed, and live bets went on showing proof long after they had stopped working.
- **The paper exam** could hardly be passed: 937 bots shared one bar. Now the core of each year is put down for it beforehand, only days after that count, and those share the bar.
- **A year alone** (`skud/uptodate.py`): twice a day Skud looks whether some 30 outputs, prices, sources and trials are still moving and whether files grow too big. The encrypted books would have filled the repository by summer (20 GB in a year), now about 1 GB. Research rounds can no longer weaken tests or reword a rule that has run.
- **Deadlines** (`deadlines.py`, plan fixed first): of 1,225 questions "will it happen by ..." 24% came true. Prices were too hopeful in 2025 (32% against 21%) and about right in 2026 (34% against 31%). So the big gain of `bythen_past.py` may be mostly 2025.
- **Month ends in Australia and Switzerland** (`farmore.py`, rules fixed first): 0.40% a trade to 2022 (387 trades), and from 2023 0.48% on 41 trades, 1% luck where 2% was allowed, so all marks passed. Don't take it for a second proof: 34 of the 41 trades were on the same side as Europe's that month, and Swiss months move 0.89 alike with Europe's. After costs about 0.28% since 2023, give or take 0.15.
- **The trial for it** (`monthend_world.py`): five places together from January 2027, one number a month. If the push is still 0.27% a trade, five years find it only about half the time. So it is slow, but it can't be fooled.

## The attack on the judges (evening)
Somebody tried to fool all judges with about 60 kinds of worthless ideas, partly on real days since 1926. Seven holes, each passed more than twice as often as promised: funds that creep up and fall off a cliff (10%), memory of some days (2.7%), a price and a signal that both drift over the years (7%),
takeovers that nearly always close (9%), slow bets with one shared cause (14 to 21%), styles that remember (3.4%), and names on paper that move twice as much as a rising market (6%). All are mended for what is judged from now on, and the tricks are among the referee's blind ideas. It now counts each kind alone, because a
trick that worked in 10% of cases was hidden among eight that didn't. What can't be mended simply is listed under "Known holes" in `lab/referee.py`. No verdict was changed.
- **"It won't happen in time", attacked** (all 2,714 questions fetched again, same numbers). The week arm stands as a measurement: no knowledge of the future found, 10.1 cents (error 3.3) on questions with 1,000 or more contracts, 9.4 on questions of 2025 and 14.2 on those of 2026. Plan on 7 to 10. The day arm doesn't hold up alone (3.1, error 4.1). Open: whether deadlines matter at all, because other young questions on the same subjects gained 8.6 (5.9) as well, and how much can be bought: 79% of the week bets saw no trade in the next hour, so about $4 a bet.
- **The same on Polymarket at prices really paid** (`bythen_poly.py`, rules fixed first): a week after opening 4.9 cents (error 5.0, 76 bets), a day after -1.8 (4.1, 128 bets). Can't tell, and no contradiction. `bythen_live.py` decides from January 2027.
