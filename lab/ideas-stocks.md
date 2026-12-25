# Ideas for stock experiments

Last round: 2026-12-25, second round. One test: long government bonds in the last three days of a month, when index funds must buy them. Two day trading ideas turned down: they earn less than they cost

## Waiting, best first
- **Stocks at the turn of the month.** Etula and others, "Dash for Cash" (2020): funds sell shares before month-end to have cash for pensions and payouts, and prices come back from three days before to three days after. A repeat with SPY since it began (Quantseeker) still finds 0.05 to 0.12% a day more than on other days, fading over the last ten years; the older four-day version is gone. At 5% a year it would pass our luck check 42 times in 100, at 4.2% 27 times, and the hidden years hold only 47 months. Look again after `longer.py`, or with evidence from after the US moved to one-day settlement in May 2024.
- **Any company that hires Washington insiders.** In `revolving.py` this side group did best, 12.6% a year ahead of similar stocks before fees from 2017 to 2022, contractors alone 4.6%. It was only shown, not the group being judged, so it was picked after seeing the result. A fair test needs a name of its own, must say so, and rests on the hidden years, which are still closed. First check that a handful of stocks didn't make it all, and match more names: 1,502 of 1,914 stocks have one.
- **Containers counted from space.** Yu and others (2023) counted containers in 83,672 free Sentinel-2 pictures of 48 ports. More containers were followed by lower stock prices the next day, with a return for risk of 1.2, before costs. Needs our own counter and pictures within a day. IMF PortWatch's ready-made counts come about a week late, which is too late for this.
- **Open jobs at a company.** The recorder (`recorder.py`) writes them down daily from 25 December 2026. Look once there are six months.
- **App downloads before results.** Same recorder, Apple's top 100. Look once there are two rounds of quarterly results.
- **Stocks that funds must soon buy.** When a stock starts to look good by many known measures at once, every fund that follows those measures has to buy it in the same weeks. Counting how many lists a stock has just joined predicted its next months in a 2026 study. Skud already has the 13 themes and 101 formulas to count with. Rules needed for which lists count.
- **Before an index changes.** Millennium was reported to have made $3.7 billion in June 2026 on index changes. The well-known part, buying after the announcement, has shrunk to almost nothing in ten years, so the edge is in guessing the change early. Russell's lists follow size on a known day in spring, which can be worked out. Needs share counts as they stood then.
- **Night buyers and the whole market.** Lou, Polk and Skouras (June 2026) find that when SPY's gains have come mostly overnight for years, the next quarter is worse. Strong in their data, but it is one slow number: about 70 independent quarters, so our luck check could hardly pass it. Better as a brake on other strategies than as a strategy.
- **Results surprises, measured better.** Whether prices still drift after good results is disputed again (a UCLA review of three studies): the answer hangs on how the surprise is measured. `surprise.py` used the simplest one. Try the market's own reaction on the day, with the size of the trade in it.
- **Moods of the economy.** Man Group (2026) sorts years into several moods and holds different themes in each. Only six research years here, so hardly one of each mood. Wait for the longer history to cover the 1,000 stocks.
- **Watching strategies age.** The same betting method that referees live bets can also say when a strategy has stopped working, sooner than a yearly look (arXiv 2609.27051). For the paper page, not a test.

## What kept working (from `fame.py`, 25 December 2026)
177 published ways to pick stocks (Open Source Asset Pricing), counted as Skud could do it: only the best fifth, big companies weighing more, against the average fifth, from the year after publication to 2022. The average earned 2.1% a year in its own study and
0.6% afterwards, and 62% were still ahead. After allowing for luck the best are worth about 1.4% a year, so none is worth a test alone.
- **From company reports:** little growth in equity (+2.7% a year), little raising of money from outside (+2.8%), high payouts to owners (+3.7%), few new shares over five years (+2.0%), high profit for the capital (+2.2%). They say the same thing: companies that hand money back do better than those that ask for more.
- **From prices and volume:** little growth in trading over five years (+3.1%, the steadiest), weak in the other months of the year six to ten years ago (+4.4%).
- **Gone:** 12-month momentum (5.3% a year in its study, nothing since 2010), good results (4.0%, then 1.0%), the gap in option prices (8.2%, then 2.4%).

## Turned down
- **Buying the day's losers for the last half hour.** Baltussen, Da and Soebhag, "End-of-Day Reversal" (September 2026), 1993 to 2024: real and steady, but the biggest losers gain about 0.05% in that half hour and a round trip costs us 0.10%. The authors say themselves that most people couldn't earn it.
- **Buying what fell overnight at the open, selling at the close.** The strongest day trading pattern on paper (Della Corte and Kosowski; a University of Turku thesis repeats it for 2011 to 2024). With big companies weighing more it is 0.12% a day before costs, for a bet on one group AND against another, so about half of that when only buying. After spreads the thesis finds it clearly negative.
- **Drug trials that are delayed, drug shortages and recalls.** "Quiet Signals" (github.com/yangyiz2026/quiet-signals, 2026) tested 1,639 delays and 2,409 recalls with rules fixed beforehand. What looked real vanished when each was compared with the same companies on other days.
- **Cars in parking lots.** The best-known satellite success (4.8% around results, Katona and others, 2025), but the counts are sold, not free.
- **Late reports, accounting warnings, finance chiefs who leave.** The strongest signals in an open tracker (github.com/Aidan-Gersh/altdata-trackers): such stocks did 5 to 12% worse over three months. They only pay when betting against stocks, they are mostly tiny companies, and the filings are the SEC's, which refuses our machines.
- **Trades made off the exchanges.** One of the two results that held up in "Hard to Fool" (arXiv 2611.06607). The data comes from FINRA, which refuses automatic readers, and we don't work around that.
- **Selling options that end today.** In the same paper a rule with a return-for-risk of 3 fell to 0.26 the one time it was tried on hidden months. Skud also has no option prices.
- **Overnight only, buying every close and selling every open.** Two trades a day eat more than the whole gain at our costs.
- **Being faster.** Much of what the big trading firms do is being first by thousandths of a second. Not possible here.

## Learned
- 2026-12-25: Long government bonds did 0.31% better than usual in the last three days of 240 months (2003 to 2022) and 0.35% worse in the three days after, also when bonds weren't behind stocks. All research checks passed. The hidden years from 2023 did not confirm it: 22% likely to be luck, and far behind SPY. 47 months are too few to say it is gone, but it is not proven.
- 2026-12-25: For day trades in single stocks, first compare the gain per trade with 0.10%, what a round trip costs us. The two best-documented patterns of 2026 earn about 0.05% on the buying side, so they fail before any test.
- 2026-12-25: Day trading the 20 busiest of our 1,000 stocks lost 29% a year from 2017 to 2022, in every stretch. It lost before any cost too, 0.07% on each of 24,526 trades. The famous result isn't there in big companies once a minute that touches the order and the stop counts as a loss.
- 2026-12-25: Choosing the published ideas that had kept working, anew each January, was 0.2% a year ahead of the average stock from 2010 to 2022, before fees. As good as nothing. The ones that had stopped working were 0.2% behind.
- 2026-12-25: Our stock tests are too short for small gains. With six years, an idea worth 1.3% a year would pass 2 times in 100 even if it is true. `power.py` now asks that first.
- 2026-12-25: The famous day trading rule on SPY (Zarattini and others, 2024) has been repeated by at least five people since: close to the paper up to 2024, and little or nothing after. The same as our `breakout.py`.
- 2026-12-25: Contractors that hired former officials were 4.6% a year ahead of similar stocks and those that lost some were 2.1% behind, the right way round, but 11% likely to be luck. The source of a paid data set was free from the US House.
- 2026-12-25: Clouds over oil tanks said nothing about oil the week after: 95 clear and 96 cloudy spells came out the same. One published study is not much.
- 2026-12-25: Outside data that worked for others mostly tells what NOT to own. In one open tracker with four years of cases, every warning sign worked, while activists buying in did worse than small stocks in general.
- 2026-12-25: Four ideas from new papers, none close. The month read day by day, night against day, leaders and followers: each at most 2% a year ahead of similar stocks before fees, where luck alone does that a third of the time.
- 2026-12-25: Buying the losers of a crash day lost to similar stocks. Losers of ordinary days did better, so a crash is not the reason they come back.
- 2026-12-25: What works in a paper by betting on one group and against another often shrinks to nothing when you can only buy. Prefer ideas whose gain sits on the buying side.
- 2026-12-24: Being forced to trade is the best reason we have found. Month-end pension buying and government bond auctions are the two that passed every research check.
- 2026-12-24: Signals from people who should know more (insiders, Congress, big speculators) were a little ahead and never clearly.
- 2026-12-24: Blends of a hundred weak signals (WorldQuant, AQR's themes) were ahead of similar stocks by one to two percent a year, less than it takes to be sure.
- 2026-12-24: Facts from outside, such as crops seen from space, winter weather and solar storms, did nothing for prices we can trade a day later.
- 2026-12-24: In "Hard to Fool" (2026), two dozen automatic searches left two ideas standing. Most tests should fail. A lab in which many pass is broken.
