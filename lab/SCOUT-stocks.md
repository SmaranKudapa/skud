# How new stock experiments are found

One round a day. A round with no idea good enough to test is a fine round. The rules in `lab/SCOUT.md` under "Read the result like a sceptic" and "Never" hold here too.

## 1. Listen to the coach
- `site/labs.json` on the `data` branch, part `stocks`: which kinds of idea came closest, and where to look next. Start with its first two kinds. Leave them only for clearly better evidence.
- `site/lab.json`: every experiment with its results. `lab/ideas-stocks.md`: ideas waiting, turned down, and lessons. Never bring back a turned-down idea without new evidence.
- An idea whose test broke (in line, but no result) is fixed first. Fix crashes only. The rules stay.

## 2. Research
An idea needs **a study or a firm's own paper** with names and years, and **a reason somebody keeps losing the money**: they are forced to trade, not allowed to, slow, or paid for a risk nobody wants. "It worked in the past" is not a reason. Prefer studies from the last two years that use data after 2016, and look for the paper that disagrees.

## 3. Check before writing the test
- Free data, allowed for this use, and as it stood then. Later corrections and lists of today's survivors are traps.
- It must survive buying at the NEXT close, 0.05% a side, no betting against stocks, and a $300 account.
- Count the independent chances. Fewer than about 100 can hardly pass.
- It must be different from what was tried: say in one line why it isn't an old idea with new numbers.

## 4. Write the test
- Picks from the 1,000 most traded companies: the shape of `lab/tugofwar.py`, with `lab/ranked.py`. Events: `lab/december.py`. One fund on certain days: `lab/auctions.py`.
- Every rule in the docstring before it runs. Numbers from the study, not from trying. Show the opposite group too: if both ends win, it was the market.
- Add a test to `tests/test_lab.py` that changes the future and checks that the past doesn't move.
- Add the idea to its kind in `lab/families.json` and to `lab/queue-stocks.txt`, and commit all of it together. GitHub runs it.
- At most two new ideas a day. The luck bar rises with every one: `ranked.run` uses it by itself, and with the other two shapes pass it on (`need=ranked.bar(id)` to `clock.judge`, `bar=ranked.bar(id)` to `insiders.experiment`).

## 5. Afterwards
- Update "Last round:" at the top of `lab/ideas-stocks.md`, and add a dated line under Learned when something was learned.
