# How new stock experiments are found

One or more rounds a day, up to four hand-made ideas a day in all of them together (`git log --since=yesterday -- lab/queue-stocks.txt` shows how many there were), pushed together. A round with no idea good enough to test is a fine round. The rules in `lab/SCOUT.md` under "When it fails" and "Never" hold here too, except that stock tests are still judged by `ranked.run` and its like.

## 0. Where there is something to find (since 31 December 2026, goes before everything below)
`site/signal.json` (`lab/signal_map.py`) looks at all tests of a kind at once. If their scores spread no wider than luck, more ideas of that kind are worth next to nothing, however good each one sounds.
- On 31 December 750 formulas and fund rules in three mills, and 19 ideas for picking companies tested by hand, were spread exactly like luck. The few that went on fell back to nothing in the exam. **So a kind that says "luck" gets at most 5 new lines a round, and only lines that use something no earlier line of that mill used.** The numbers of lines asked for in 1b no longer hold for such kinds. A round without any is fine.
- Kinds that say "winners" come first. One is the 49 industries since 1926, whose lead has shrunk since 2000 to about a quarter of what it was. The other is **days on which somebody has to trade** (month-end, index changes, taxes, auctions): 10 of 23 by hand were above 2 standard errors where luck gives one half. (The first map missed them, corrected the same night.)
- But read its `again` too: the best eight of those scored 3.3 on known years and 0.5 on the hidden ones. A study had seen the known years in nearly every case, and the old luck check was too kind on wild days. So for this kind a pass on 2003 to 2022 proves next to nothing. **Ask instead for years or places the study didn't use**: old mutual funds back to 1987 (`monthend_old.py`), other countries' funds, or a follower from now on (`januaryfunds_live.py`).
- What could still work, in this order: facts from outside the market that a computer reads slowly or awkwardly, with hundreds of separate events. Much longer histories. Many weak signs in one test, decided in advance. Not one more rule about prices and volume.
- A kind marked `stop` in `site/signal.json` gets no new lines at all, unless they use a source of data that no earlier line used.
- Put the time you save into reading further: one idea looked into properly beats twenty lines.

## 0b. What is used up (since 31 December 2026)
`python -m lab.ledger SPY TLT 2023-2026` says which ideas have seen a fund, country or kind of data in which years, `python -m lab.ledger free` what is still untouched, `python -m lab.ledger check lab/<name>.py` whether your docstring claims years that others have opened. Ask before you choose the data, not after.

| Use next | Worn out |
|---|---|
| The US market as a whole, daily, 1926 to 2002 (French): only for ideas that are NOT about the calendar or the last days' moves, 63 of those were asked (`oldyears.py`) | SPY and TLT since 2023 for month-ends: 3 ideas have opened it |
| Old mutual funds, 1980 to 2002 (Tiingo): `VFINX`, `VWESX`, `VUSTX`, `NAESX`. Only month-ends have used them | Ten broad funds since 2023 for trend and rebound: 16 strategies |
| Fidelity's funds of single industries, 1981 or 1985 to 2002 (Tiingo) | 49 industries since 2000 for strength: 10 rules, one attack, one breaker |
| Europe, Japan, the rest of Asia, daily since July 1990 (French, free, no key), but month-ends are used | 1,000 companies, 2017 to 2020, by price and volume: over 400 formulas |

When a fund's prices begin: Tiingo's public list of tickers (`supported_tickers.zip`, no key). Its first day doesn't say that every day after it is there, so count them first. Untouched by us doesn't mean untouched by the studies you read: say which years they used.

**The bar in worn years**, for tests written from now on: 1 + half the number of related ideas that opened them, and the bar is divided by that. With 8 looks 5% becomes 1% (`late=ledger.bar(8)`). A worthless idea that leans on the best of eight earlier ones passes 5% in 14 of 100 cases, not 5. An idea that holds much the same thing on the same days as one already opened there can prove nothing in those years: ask other years, funds or countries, or follow it.

## 1. Listen to the coach
- `site/labs.json` on the `data` branch, part `stocks`: which kinds of idea came closest, and where to look next. Start with its first two kinds. Leave them only for clearly better evidence.
- `site/lab.json`: every experiment with its results. `lab/ideas-stocks.md`: ideas waiting, turned down, and lessons. Never bring back a turned-down idea without new evidence.
- An idea whose test broke (in line, but no result) is fixed first. Fix crashes only. The rules stay.

## 1b. Feed the mill, every day
`lab/mill.py` tries formulas by the dozen, so a round brings many answers instead of four. They cost no luck in step 1, so write 20 to 40 new lines in `lab/mill.txt` a round.
- Read `site/mill.json` first: what each direction did, and how far the survivors fell in the exam years (`before` and `after`). That gap is the price of searching.
- Spread them: at least five directions, at most a third in one, and always one new direction. Machines left to choose freely dig in one place and find less (AutoAlphaBench, 2026).
- Every line needs its reason. New ideas only: the repair shop (1c) does the changes, and nobody may start from what did best in the exam, that would use it twice.
- Names are never reused, and a line that has run is never edited. `python -m lab.mill check`, then `pytest -q tests/test_mill.py`.
- A formula that passes the exam and the hidden years becomes a hand-made experiment of its own.
- `lab/fundmill.py` does the same for WHEN to hold a fund: 10 to 20 new lines in `lab/fundmill.txt` a round, on the same terms, results in `site/fundmill.json`. `python -m lab.fundmill check`, then `pytest -q tests/test_sieve.py`. Rules about one or a few funds belong there, not in a test of their own: five such tests passed the known years and missed the hidden ones.
- `lab/pickmill.py` does the same for WHICH funds to hold (sectors, industries, countries, kinds): 10 to 20 new lines in `lab/pickmill.txt` a round, on the same terms, results in `site/pickmill.json`. `python -m lab.pickmill check`. It has ten years to sort and ten for the exam, so it sees leads half the size of what the formula mill can see: put an idea here first if it can be told of groups as well as of single companies.

- `lab/centurymill.py` asks the rotation question of 49 US industries since 1926: up to 10 new lines in `lab/centurymill.txt` a round. `python -m lab.centurymill check`. It is the only test here with enough years to see a small steady lead, so ideas that need nothing but returns start there. What passes, or only just misses its hidden years, goes into `pickmill.txt` and `mill.txt` in the same words, because industries themselves can't be bought.

- `lab/signalmill.py` asks whether funds follow Kalshi's odds about the economy: up to 8 new lines in `lab/signalmill.txt` a round. `python -m lab.signalmill check`. It has two and a half years to sort and one for the exam, so only a clear effect can be seen, and small changes to old lines are worth nothing.
- A rule of a mill that passes everything is attacked by itself (`lab/breaker.py`, results in `site/breaker-*.json`). "Cracked" with a `core` means that a simpler rule does as well: write that one down as a new line. A test of its own that passes everything needs the same attacks written for it, with the marks of `skud/breaker.py`, before anybody calls it good.

## 1c. Learn from what failed
`lab/repair.py` takes every failed line of the mills, changes it in small ways (windows, days held, groups, mixing two), and learns which change helps against which kind of failure. It runs by itself. So don't write small variations of old lines any more: every new line is a new idea or a new reason.
- Read `site/repair-mill.json`, `site/repair-fundmill.json` and `site/repair-pickmill.json`: `causes` says why lines fail and what has helped. "Better" there means little, only `exams` counts.
- Its changes are small. Yours is the one it can't make: each round take ONE failed idea with a test of its own (`site/lab.json`), say in a sentence which check it failed and why, and what would have to be different: other data, other companies, another moment. If prices can say it, write it as mill lines. If not, put it under Waiting with the new reason. Write the lesson under Learned.
- Never repair an idea by what its hidden years showed, and never test a repaired idea on years it has already been tested on as if they were new.

## 2. Research
Look in one or two places from each part of `lab/places.md` that weren't looked at lately, and write the date and what was found behind them. Odd corners are worth more than famous papers.

An idea needs **a study or a firm's own paper** with names and years, and **a reason somebody keeps losing the money**: they are forced to trade, not allowed to, slow, or paid for a risk nobody wants. "It worked in the past" is not a reason. Start from `lab/fame.py`: 177 published ideas, ranked by how they did after everybody knew them (its result is in `lab/ideas-stocks.md`). Prefer studies from the last two years that use data after 2016, and look for the paper that disagrees.

**Competitions** are a source of their own (`lab/competitions.md`). At least once a week take one from its list or a new one: Kaggle contests by trading firms, Numerai, IMC Prosperity, Quant League, university contests. Read what several good entries share and the results on days after the entries closed, not only the first place. Judge it by the five questions there, add a line to the table, and turn what holds up into formulas or a test.

## 3. Check before writing the test
- Free data, allowed for this use, and as it stood then. Later corrections and lists of today's survivors are traps.
- It must survive buying at the NEXT close, 0.05% a side, no betting against stocks, and a $300 account.
- **Could it pass?** `python -m lab.power stocks <years> <lead a year> <how much the lead swings a year>`. Under one in three, don't test it. Six years of picking from 1,000 stocks can only show leads of about 7% a year or more, and published
  ideas that still work are worth 1 to 3%. So prefer long histories, many separate events, day trades (250 chances a year), or many weak signs in ONE test.
- **Events:** `python -m lab.power events <cases a year> <days held> <gain a case, before costs>`. Count one case per company in 60 days, and halve what the study found.
- Count the independent chances. Fewer than about 100 can hardly pass.
- It must be different from what was tried: say in one line why it isn't an old idea with new numbers.

## 4. Write the test
- Picks from the 1,000 most traded companies: the shape of `lab/tugofwar.py`, with `lab/ranked.py`. Events: `lab/december.py`. One fund on certain days: `lab/auctions.py`.
- Every rule in the docstring before it runs. Numbers from the study, not from trying. Show the opposite group too: if both ends win, it was the market.
- Add a test to `tests/test_lab.py` that changes the future and checks that the past doesn't move.
- Add the idea to its kind in `lab/families.json`, to `lab/queue-stocks.txt` and as one line to `lab/ledger.json` (again when its hidden years are opened), and commit all of it together. GitHub runs it, up to eight ideas at the same time.
- At most four new ideas a day. The luck bar rises with every one: `ranked.run` uses it by itself, and with the other two shapes pass it on (`need=ranked.bar(id)` to `clock.judge`, `bar=ranked.bar(id)` to `insiders.experiment`).
- **Pass `strict=True`** to `ranked.run`, `clock.judge`, `timing.judge` or `insiders.experiment`. Worthless ideas could fool the checks without it (`lab/referee.py`, Attacked). Older tests keep the rules they were judged by, and a test in `tests/test_judges.py` stops new ones that forget.

## 5. Afterwards
- Update "Last round:" at the top of `lab/ideas-stocks.md`, and add a dated line under Learned when something was learned.
