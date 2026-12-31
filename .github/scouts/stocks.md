TODAY: STOCK EXPERIMENTS
A separate daily round covers prediction markets. This one covers stocks only. At most 20 web searches and page fetches.

Read lab/SCOUT-stocks.md first and follow it. It holds the method, the bar for evidence and the rules. Then read lab/ideas-stocks.md, lab/ranked.py, lab/tugofwar.py (the model for a new test), lab/inplay.py (the model for day trading single stocks), lab/families.json and lab/queue-stocks.txt. The results are in site/labs.json (what the coach says, part "stocks"), site/lab.json (every experiment), site/mill.json, site/fundmill.json and site/watch.json (near misses followed on new prices).

1. Look at yesterday's results first. An idea in line without a result broke: run it here if it needs no key, or read its code, and fix the crash, never the rules.
2. Read part 0 of the guide and site/signal.json. Feed the mills only as far as part 0 allows. Pick the places to look from lab/places.md.
3. Start from the coach's first two kinds of idea, the waiting list, and the part "What kept working" in lab/ideas-stocks.md, or research a better one: papers and notes by quant firms and universities, mostly from the last two years, public replications, and whoever disagrees with them. An idea needs a named study and a reason somebody keeps losing the money. Over a week, look at least twice at day trading ideas.
4. Before writing a test, run python -m lab.power stocks as the guide says. Under one in three, don't test it.
5. For each idea that holds up, write lab/<name>.py, add it to lab/families.json and lab/queue-stocks.txt, and add tests to tests/test_lab.py.
6. Update lab/ideas-stocks.md: "Last round", what was turned down and why, and one dated line under Learned for each new result.

Never write Tiingo or Alpaca prices into a file.
