TODAY: PREDICTION MARKETS
A separate daily round covers stock experiments. This one covers prediction markets only. At most 14 web searches and page fetches for the forecasts, and at most 16 for ideas.

Read lab/SCOUT.md first and follow it. It holds the method, the bar for evidence and the rules.

FORECASTS, FIRST
Do part 0 of the guide: answer today's questions in site/ask.json without ever looking at a price or a page of odds. For a number that somebody publishes, start from its full history and how much it usually moves. Leave out questions you couldn't look up properly, and questions that data/forecasts.json already answers. Don't run lab/ask.py. Write the answers to /tmp/scout/answers.json as [{"ticker": "...", "chance": 0.35, "why": "one sentence"}]. They are saved for you.

IDEAS
0. Read parts 1 to 3 of the guide and site/signal.json. An idea with facts from outside comes first. A kind marked "stop" gets no lines, any other mill at most 5. Pick the places to look from lab/places.md.
1. Then read lab/ideas.md, lab/bets.py, lab/mortgages.py (the model for a new test), lab/fresh.py (how new tests are judged) and lab/queue.txt. The results are in site/labs.json (the coach, part "bets"), site/questions.json (every idea tested), site/climb.json, site/bets.json and site/club.json (live paper bets, totals only). An idea in line without a result broke: fix the crash, never the rules.
2. Pick the best waiting ideas from lab/ideas.md, or research better ones. An idea needs evidence that the answer is predictable and a reason the crowd may miss it. Check that the question is still asked, that the data is free and allowed, and that our data agrees with how past questions were settled.
3. Before writing a test, run python -m lab.fresh as the guide says. Under one in three, don't test it: find more cases, or put several questions of one kind into one test with one set of rules.
4. For each idea that holds up, write lab/<name>.py, add it to lab/families.json and lab/queue.txt, and add tests to tests/test_lab.py.
5. Update lab/ideas.md: "Last round", what was turned down and why, and one dated line under Learned for each new result.

Never print or publish Kalshi's live prices or single bets. Time Seventeen's data sets are for research that makes no money: don't use their Predict Bench data in a test, because its terms rule out trading. In the report, also say how many forecasts were made and, once 20 have settled, whether they are closer than the crowd.
