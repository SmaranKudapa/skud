# How new prediction market ideas are found

One or more rounds a day, up to eight hand-made ideas a day that use facts from outside, four otherwise, in all of them together (`git log --since=yesterday -- lab/queue.txt` shows how many there were). Write them together, test them together, push once. A round with no idea good enough to test is a fine round.

## 0. Forecasts first, every day
`site/ask.json` on the `data` branch holds up to twelve questions, drawn by lot, without prices. Answer them before anything else (`lab/ask.py` says why).
- **Never look at a price first.** Don't open Kalshi, Polymarket, Metaculus or any page of odds, and don't search for them. If a page shows the crowd's number for that question, leave that question out.
- Read the rules word by word. What exactly must happen, by when, according to whom? The way things are usually done (dates, votes, how a number is rounded) decides more questions than the headline does.
- Start from how often such a thing happens, then move for what is known today. Say what would have to happen for "yes".
- **Then argue against yourself.** Write a first answer. As a critic, make the best case that it is wrong and give your own number. Settle on one, or on the middle if neither wins. The best program of the Metaculus summer tournament 2026 worked like this. Don't move an answer without a reason from the rules, the base rate or a fact.
- What programs lose most on (measured by the best open bot on Metaculus, 2026): dates that somebody announced but isn't bound to by law, contract or a kept timetable (it said 44%, 8% came true), an old rhythm whose reason is gone, a rate counted over the whole window instead of the time that is left, and things that happened before the question opened. Several conditions at once: a chance for each, then multiply.
- At most one search a question, two if it is close. No answer is better than a guess about something that couldn't be looked up.
- `git fetch origin data && git restore --source origin/data -- data/forecasts.json site/ask.json` (the first file may not exist yet), then `python -m lab.ask write < answers.json`, then `pc/put.sh "Forecasts" data/forecasts.json`. This touches neither `main` nor the website. The first answer stands and is never changed.

## 0b. Where there is something to find (since 31 December 2026, goes before everything below)
`site/signal.json` (`lab/signal_map.py`) looks at all tests of a kind at once, winners and losers together.
- **Ideas with facts from outside are where the winners are.** 7 of 23 betting ideas tested by hand were more than 2 standard errors ahead, where luck gives one in two such lists. Nearly all knew something about the world: rain, airport passengers, mortgage rates, what a speaker said before.
- **Rules from price, time, amount and subject alone only find what loses.** The question and game mills have more losers than luck allows, and no more winners. All those signs together in one model, learned from 2021 on and tried on the next half-year each time, came out no closer to the truth than the price itself, and 1 cent a bet ahead at best (1.2 standard errors).
- So the mills get at most 5 new lines a round each, and only with a really new reason. The larger numbers in 1b no longer hold. The time goes into ONE idea with outside facts, taken as far as a counted number of cases, a check of our data against past answers, and `power.py`.

## 1. Look at what is known
- `site/labs.json` on the `data` branch, part `bets`: the coach says which kinds of idea came closest and where to look next. Start with its first two kinds. Leave them only for clearly better evidence.
- `site/climb.json` on the `data` branch: what real offers have taught. `subjects` and `prices` hold, for each, how often Skud expected to win, how often it did, and how far its opinion is trusted now. Where it wins less than it expected over 20 bets or more, look for the reason (forecast too sure, wrong station, question read wrongly) and turn it into an idea or a lesson under Learned. Don't change the rules of a test or of a life because of it.
- `site/questions.json` on the `data` branch: every idea tested, with results. Read it first and learn from it. Which kinds came close, which are crowded?
- `lab/ideas.md`: ideas waiting, and ideas turned down with the reason. Never bring back a turned-down idea without new evidence.
- An idea whose test broke (queued, but no result) is fixed first. Fix crashes only. The rules stay.

## 1b. Feed the question mill, every round
`lab/askmill.py` tries short rules about wrong prices by the dozen: old months, an exam, hidden months. They cost no luck in step 1, so write 10 to 20 new lines in `lab/askmill.txt` a round. It holds every idea that can be told from prices, times, amounts and subjects alone. Only ideas that need outside data get a test of their own.
- Read `site/askmill.json` first: which directions did best in step 1, and how far the survivors fell in the exam. New ideas only: the repair shop (1c) does the changes. Always one new direction, at most 40% of the file in one.
- Every line needs its reason. Names are never reused, and a line that has run is never edited. `python -m lab.askmill check`, then `pytest -q tests/test_sieve.py`.
- `lab/gamemill.py` does the same for sports, on its own dates (exam September to mid-November 2025) and with each side's own earlier games as words: 10 to 15 new lines in `lab/gamemill.txt` a round, on the same terms, results in `site/gamemill.json`. `python -m lab.gamemill check`. Nothing about sports goes into `askmill.txt` any more: its first step ends before Kalshi asked about games. A rule that passes all three steps gets a test of its own on games of 2026 before anybody believes it.

- `lab/oddsmill.py` tries beliefs about sport on 301,000 games with bookmakers' closing prices (soccer since 2005, NFL, NBA, NHL and MLB since 2006 to 2010). Any belief about teams (form, luck, rest, rivals) goes into `lab/oddsmill.txt` FIRST, 10 new lines a round at most, and only what holds there is worth a line in `gamemill.txt`. `python -m lab.oddsmill check`. It says what is true of sport, never what Kalshi's prices are.
- `gamemill.txt` is for what only Kalshi can show: its crowd, its odd hours, and where it disagrees with bookmakers (`book`, `gap`, `hours`, from `books.py`).

- A rule of a mill that passes everything is attacked by itself (`lab/breaker.py`, results in `site/breaker-*.json`). "Cracked" with a `core` means that a simpler rule does as well: write that one down as a new line. A test of its own that passes everything needs the same attacks written for it, with the marks of `skud/breaker.py`, before anybody calls it good.

## 1c. Learn from what failed
`lab/repair.py` takes every failed rule of the mills, changes it in small ways (limits, windows, sides, conditions), and learns which change helps against which kind of failure. It runs by itself. So don't write small variations of old lines any more: every new line is a new idea or a new reason.
- Read `site/repair-askmill.json` and `site/repair-gamemill.json`: `causes` says why rules fail and what has helped, `helps` which changes help at all. "Better" there means little, only `exams` counts.
- Its changes are small. Yours is the one it can't make: each round take ONE failed idea with a test of its own (`site/questions.json`), say in a sentence which check it failed and why, and what would have to be different: other data, other questions, another moment. If prices, times and words can say it, write it as mill lines. If not, put it under Waiting with the new reason. Write the lesson under Learned.
- Never repair an idea by what its hidden months showed, and never test a repaired idea on months it has already been tested on as if they were new.

## 2. Research
Look in one or two places from each part of `lab/places.md` that weren't looked at lately, not only in a web search, and write the date and what was found behind them. Odd corners are worth more than famous papers.

Two kinds of evidence count, and an idea needs **both**:
1. **The world is predictable here.** A study, an official method note, or a measurement of our own on data from outside, showing that something public says a lot about the answer before betting ends.
2. **A reason the crowd may miss it.** A known bias, a slow or awkward data source, a calculation most people skip, or thin interest. "Nobody has thought of it" is not a reason. If the pattern can be read off the page the question settles on, it is already in the price (`pump.py`).

Look for boring numbers from official sources that are mostly decided before they are announced: averages, totals, things measured with a lag, things a neighbour already reported. So far that is where Skud came closest (rain, airport passengers, mortgage rates). 

What people who win, and the firms, have in common (read on 25 December 2026):
- **They know the thing itself better.** To price an odd contract, Susquehanna's traders phoned the people it was about. Domer, one of the most successful bettors, reads the rules and the procedure behind a question while others trade the headline.
- **They pick the question.** The crowd is most exact on sports and politics and less so on technology, culture and weather (University of Tokyo, 2026). Winners stay away from prices under 10 and over 90 cents.
- **They pay less.** Winners wait with offers far more often than losers do, who pay the gap every time. We can't copy that by posting and walking away (`patient.py`), so our edge has to be bigger than the gap.
- **They come first or not at all.** Copying winners, and price gaps between Kalshi and Polymarket, are gone within seconds or eaten by fees.

- **Numbers, not news.** Predict Bench (Time Seventeen, 2026; for research, its terms rule out trading with it, so only its published findings are used here) scored machines and markets on the same 5,000 questions. On wars, sanctions and policy the
  crowd was far ahead of every machine. On published numbers, such as fuel stocks, pump prices and trade, free forecasting models beat simple rules, and more so with the full history than with the last 60 values.

Big, watched questions (index levels, Bitcoin, elections, sports) have professionals in them.

**Competitions** are a source of their own (`lab/competitions.md`): forecasting tournaments, hackathons by Kalshi or Polymarket, open programs with real results. At least once a week read one, judge it by the five questions there and add a line to its table.

## 3. Check before writing the test
- Are there at least 60 past questions with prices? `lab/bets.py` holds the archive up to January 2026, and `lab/later.py` fetches what came after (`young` for questions with no older history). A pass needs 100 bets, so prefer questions asked often.
- **Could it pass?** Say how many cents a bet the evidence suggests, count the bets, and run `python -m lab.power bets <bets> <price> <cents>`. Under one in three, don't test it: find more cases, or put several questions of one kind together
  in one test with one set of rules. That counts as one try and has many times the bets.
- Is the question still asked today? A dead question can't be bet on.
- Is the data free, allowed for this use, and available **as it stood then**? Revised numbers are a trap.
- How does the question settle, word by word? Compare our data with past answers and print the agreement. Below 97%, find out why before trusting anything.

## 4. Write the test
- One file in `lab/`, rules in the docstring, in the shape of `lab/mortgages.py`: question, research with names and years, data, why it might work, why it might not, forecast, chances, bet, everything else.
- Everything known only later must be impossible to use. Add a test to `tests/test_lab.py` that changes the future and checks that the past doesn't move.
- Standard numbers unless there is a reason written down first: 8 cents too cheap after fees, limit leaving 5, one bet per question.
- Add the idea to its kind in `lab/families.json`. Run the tests. Then commit the file **and** its line in `lab/queue.txt` together. GitHub runs it. Rules never change after a result. A better version of a failed idea is a new idea with a new name, and says so.
- at most four new ideas a day. Every idea tried raises the luck bar for all later ones (`bets.bar`), so spend them well.

## 5. Read the result like a sceptic
- A pass needs all checks, then the hidden months. Never open the hidden months by hand, never print anything from them.
- Close but too few bets: consider following it live, with exactly the tested rules.
- Write what was learned in one dated line in `lab/ideas.md`, and update "Last round:" at its top.

## Never
- Place a bet or an order, or write code that could. Paper only.
- Publish or print Kalshi's live prices or single bets. Totals only. The archive in `lab/bets.py` is published under CC-BY and is fine.
- Work around a site that says no, or a login.
