# Ideas for stock experiments

Last round: 2026-12-24. Found four ideas to test

## Waiting, best first
- **Stocks that funds must soon buy.** When a stock starts to look good by many known measures at once, every fund that follows those measures has to buy it in the same weeks. Counting how many lists a stock has just joined predicted its next months in a 2026 study. Skud already has the 13 themes and 101 formulas to count with. Rules needed for which lists count.
- **Before an index changes.** Millennium was reported to have made $3.7 billion in June 2026 on index changes. The well-known part, buying after the announcement, has shrunk to almost nothing in ten years, so the edge is in guessing the change early. Russell's lists follow size on a known day in spring, which can be worked out. Needs share counts as they stood then.
- **Night buyers and the whole market.** Lou, Polk and Skouras (June 2026) find that when SPY's gains have come mostly overnight for years, the next quarter is worse. Strong in their data, but it is one slow number: about 70 independent quarters, so our luck check could hardly pass it. Better as a brake on other strategies than as a strategy.
- **Results surprises, measured better.** Whether prices still drift after good results is disputed again (a UCLA review of three studies): the answer hangs on how the surprise is measured. `surprise.py` used the simplest one. Try the market's own reaction on the day, with the size of the trade in it.
- **Moods of the economy.** Man Group (2026) sorts years into several moods and holds different themes in each. Only six research years here, so hardly one of each mood. Wait for the longer history to cover the 1,000 stocks.
- **Watching strategies age.** The same betting method that referees live bets can also say when a strategy has stopped working, sooner than a yearly look (arXiv 2609.27051). For the paper page, not a test.

## Turned down
- **Trades made off the exchanges.** One of the two results that held up in "Hard to Fool" (arXiv 2611.06607). The data comes from FINRA, which refuses automatic readers, and we don't work around that.
- **Selling options that end today.** In the same paper a rule with a return-for-risk of 3 fell to 0.26 the one time it was tried on hidden months. Skud also has no option prices.
- **Overnight only, buying every close and selling every open.** Two trades a day eat more than the whole gain at our costs.
- **Being faster.** Much of what the big trading firms do is being first by thousandths of a second. Not possible here.

## Learned
- 2026-12-25: Four ideas from new papers, none close. The month read day by day, night against day, leaders and followers: each at most 2% a year ahead of similar stocks before fees, where luck alone does that a third of the time.
- 2026-12-25: Buying the losers of a crash day lost to similar stocks. Losers of ordinary days did better, so a crash is not the reason they come back.
- 2026-12-25: What works in a paper by betting on one group and against another often shrinks to nothing when you can only buy. Prefer ideas whose gain sits on the buying side.
- 2026-12-24: Being forced to trade is the best reason we have found. Month-end pension buying and government bond auctions are the two that passed every research check.
- 2026-12-24: Signals from people who should know more (insiders, Congress, big speculators) were a little ahead and never clearly.
- 2026-12-24: Blends of a hundred weak signals (WorldQuant, AQR's themes) were ahead of similar stocks by one to two percent a year, less than it takes to be sure.
- 2026-12-24: Facts from outside, such as crops seen from space, winter weather and solar storms, did nothing for prices we can trade a day later.
- 2026-12-24: In "Hard to Fool" (2026), two dozen automatic searches left two ideas standing. Most tests should fail. A lab in which many pass is broken.
