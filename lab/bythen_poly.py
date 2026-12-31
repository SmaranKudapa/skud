"""Did "nothing happens in time" pay on Polymarket at prices somebody really paid? An independent repeat of bythen_past.py.

Written down on 31 December 2026, before any price of these questions was compared with an answer. Nothing below may be changed after seeing a result.

Why         On Kalshi's past questions "no" bought at real offers was 11.5 cents ahead after fees a week after opening (standard error 3.0, 219 storylines) and 5.4 (2.9) a day after. The same rules are asked here of the other market.
Used up     lab/ledger.py: bythen-table measured this very idea on Polymarket's MIDDLE prices, opened 2024 to June 2026, everything that ended or was due from 1 July 2026 on left out. So:
              seen     deadline before 1 July 2026. Shown, proves nothing, whatever comes out
              new      deadline from 1 July to 30 November 2026. The deadline is known at opening, so the split knows nothing of the answer. THE VERDICT RESTS ON THESE ALONE
            wallets.py, seventeen and earnings.py read other Polymarket questions or other things about them. Kalshi's test covers deadlines up to October 2026, partly on the same events: a yes here is not a second, separate world.
Questions   Opened (the time from which orders were accepted) from 1 January 2025 on. Title as in bythen_live.py, answers Yes and No. Not from the tags sports, esports, games, weather, up-or-down, which Kalshi's subjects leave out as well.
            The deadline is read from the title, the year being the first that fits after opening, and only if that fails from the end date in the list. No rule about money traded in all, because only the final number is known.
Survivors   Closed AND still open questions are listed. Whoever was closed before the moment is left out, which was known then. Whatever isn't settled yet is counted and shown. Annulled at half counts 50 cents. Titles changed later can't be
            seen, but the address of a question keeps its first wording, so the share whose address no longer resembles the title is shown.
Moments     The first 17:00 UTC at least 24 hours after opening ("day") and at least 7 days after ("week"), at least 7 days before the deadline, as in bythen_past.py.
Price       Yes at 20 to 80 cents by the last real trade of the 24 hours before the moment. To save requests only questions whose price in Polymarket's 3-hour history (last piece that ENDED before the moment) is 10 to 90 are asked for trades.
            The history ends with a made-up point that holds the ANSWER, even in the middle of a question's life ("resolution_seconds" 0). It is thrown away before anything else.
            The gap between offers isn't known for the past. In its place stands the limit below.
Fill        The first trade in the 6 hours after the moment in which somebody TOOK an offer for no (bought no, or sold yes, which meets the same offers), of 20 or more, at most 5 cents above 100 minus the price of yes. Its price is what we pay. None: no bet.
Fees        Kalshi's 7% x price x (1 - price), as everywhere here. Also shown without fees.
One vote    One bet a storyline and moment: same event, same series, or titles that share 60% of their words without dates. Of several at the same moment the one priced nearest to 50 cents by the price BEFORE the moment, filled or not. A storyline
            whose bet wasn't filled may be tried again at a later moment. Seen and new are counted apart.
Errors      Three: every bet one case; looser storylines (titles linked by 30% shared words, also through others) one case each; calendar months of the moment one case each. The largest counts.
Marks       New questions, each moment on its own, "week" first:
              under 30 settled bets                                                       too few to tell
              ahead by 2 errors or more                                                   holds up on Polymarket
              behind by more than 1 error, or the upper end (2 errors) under 3 cents      not worth following on Polymarket
              anything else                                                               can't tell
            Beside it: is it further than 2 joint errors from Kalshi's number? Then the two markets disagree.
Sample      Everything new if time allows. Events are taken in an order drawn by the seed 20261231, first the new, then the seen, until the time given beforehand is over. An event is taken whole or not at all, so the sample doesn't know the answers.
            Questions with more than 60 pages of trades are given up and counted.
Private     Public lists and trades, no key, a request every half second, end after three refusals in a row. No names of traders are kept, and only totals are printed.

python -m lab.bythen_poly WORKFOLDER 13:05 13:15       until when (UTC) new and seen questions are fetched
"""
