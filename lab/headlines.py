"""Which stocks have good news this morning that the market also believes? Used by the practice accounts (skud/lives.py). Written down on 25 December 2026, before the first pick.

Not tested on the past: Alpaca's free headlines only begin on 29 April 2026, and the free collection of older ones may not be used for trading. So this is a bet, not a finding, and the practice accounts are its first test.
Why it might work   After big moves with news behind them stocks went on in the same direction, and without news they came back (Chan, 2003). What a language model thinks of a headline says a little about the next day (Lopez-Lira and Tang, 2023).
Why it might not    A tenth or two of a percent a day at best, mostly in small companies, and nothing left in big ones by 2026. Costs are higher on such mornings.


News       Alpaca's feed: headlines about one company only, from yesterday's close to 9:45 in New York. Left out: those that only describe the price ("shares are trading higher"), and takeovers, where the price is pinned
Believed   at 9:45 the stock is 3% to 20% above yesterday's close, by at least as much as it usually moves in a day (average over 20 days)
Good       FinBERT (Araci, 2019), a free language model that reads financial news, finds them good on average: chance of good minus chance of bad at least 0.5
Open       the first price of the day is already 1% to 30% up
Easy to trade  at least $5 a share and $50 million a day, over 20 days
Order      biggest jump compared with its usual day first

Headlines belong to their publisher. They are read, never stored or shown: only the kind of news is.
"""
import json
import os
import re
import urllib.error
import urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from skud.alpaca import bars, fetch

NY = ZoneInfo("America/New_York")
JUMP, TOO_FAR, GOOD, CHEAP, BUSY, OPEN = .03, .20, .5, 5, 50e6, (.01, .30)
ONLY_PRICE = re.compile(r"\b(trading (higher|lower|up|down)|shares? (are|is) (up|down|moving|trading|rising|falling|soaring|surging)|stocks? moving|movers|gainers|losers|premarket|pre-market|after-hours|52-week|(new|all-time) (high|low)|why .*(stock|shares)|what's going on|"
                        r"option(s)? (alert|activity|trad)|stocks to watch|if you invested|how much \$|short interest|here's how much|technical|top \d+|\d+ stocks)\b", re.I)
PINNED = re.compile(r"\b(to be acquired|acquired by|be bought|buyout|take[- ]?private|going private|takeover|tender offer|merger|merge[sd]?|per share in cash|definitive agreement to be)\b", re.I)
KINDS = [("Drug trial or approval", r"\b(fda|phase [123i]+|trial|approval|clearance|clinical)\b"), ("Outlook raised or cut", r"\b(guidance|outlook|sees (fy|q[1-4])|forecast|raises|lowers|reaffirms|narrows)\b"),
         ("Earnings", r"\b(eps|earnings|revenue|sales of|results|quarter|beats?|miss(es)?|q[1-4])\b"), ("Analysts", r"\b(upgrade[sd]?|downgrade[sd]?|price target|initiates?|overweight|buy rating|outperform|maintains)\b"),
         ("Buyback or dividend", r"\b(buyback|repurchase|dividend)\b"), ("Contract or partner", r"\b(contract|award(s|ed)?|partner(s|ship)?|agreement|collaborat\w+|order|deal|selected)\b"), ("Lawsuit or probe", r"\b(lawsuit|sue[sd]?|probe|investigat\w+|settle\w*|doj|sec)\b")]


def useful(x):
    """One company, and about something other than its price."""
    return len(x["symbols"]) == 1 and not ONLY_PRICE.search(x["headline"])


def kind(titles):
    text = " ".join(titles)
    return next((k for k, r in KINDS if re.search(r, text, re.I)), "Something else")


def stories(host, head, start, end):
    """Every headline between two moments: [{symbol, title}], without repeats."""
    out, token, seen = [], None, set()
    while True:
        q = {"start": start, "end": end, "limit": 50, "sort": "asc", "include_content": "false", **({"page_token": token} if token else {})}
        d = fetch(f"{host}/v1beta1/news?" + urllib.parse.urlencode(q), head)
        for x in d["news"]:
            if useful(x) and (x["symbols"][0], x["headline"]) not in seen:
                seen.add((x["symbols"][0], x["headline"]))
                out.append({"symbol": x["symbols"][0], "title": x["headline"]})
        token = d.get("next_page_token")
        if not token:
            return out


def reader():
    """FinBERT: titles -> how good each one is, from -1 to 1."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    name = "ProsusAI/finbert"
    t, m = AutoTokenizer.from_pretrained(name), AutoModelForSequenceClassification.from_pretrained(name).eval()
    good, bad = (next(k for k, v in m.config.id2label.items() if v.lower() == w) for w in ("positive", "negative"))

    def read(titles):
        out = []
        with torch.inference_mode():
            for i in range(0, len(titles), 64):
                p = m(**t(titles[i:i + 64], return_tensors="pt", padding=True, truncation=True, max_length=64)).logits.softmax(-1)
                out += (p[:, good] - p[:, bad]).tolist()
        return out
    return read


def believed(s):
    return s["price"] >= CHEAP and s["busy"] >= BUSY and JUMP <= s["jump"] <= TOO_FAR and s["jump"] >= s["usual"] > 0


def pick(stocks, news, read):
    """stocks: {symbol: {price, busy, jump, usual}}. news: [{symbol, title}]. The best first."""
    by = {}
    for x in news:
        by.setdefault(x["symbol"], []).append(x["title"])
    want = [s for s in sorted(by) if s in stocks and believed(stocks[s]) and not PINNED.search(" ".join(by[s]))]
    titles = [t for s in want for t in by[s]]
    marks, out = iter(read(titles)) if titles else iter(()), []
    for s in want:
        m = [next(marks) for _ in by[s]]
        out.append({"symbol": s, "mark": sum(m) / len(m), "kind": kind(by[s]), "jump": stocks[s]["jump"], "size": stocks[s]["jump"] / stocks[s]["usual"]})
    return sorted((k for k in out if k["mark"] >= GOOD), key=lambda k: -k["size"])


def usual(b):
    """From daily bars before today: last close, dollars a day and the usual move."""
    b = b[-21:]
    moves = [abs(y["c"] / x["c"] - 1) for x, y in zip(b, b[1:])]
    return b[-1]["c"], sum(x["c"] * x["v"] for x in b[1:]) / len(moves), sum(moves) / len(moves)


def some(host, head, names, **q):
    """Bars for a list that may hold a name Alpaca doesn't take. One such name spoils the whole request, so the list is halved until it is found."""
    try:
        return bars(fetch, host, head, symbols=",".join(names), **q)[0]
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        if len(names) == 1:
            return {}
    k = len(names) // 2
    return {**some(host, head, names[:k], **q), **some(host, head, names[k:], **q)}


def today(day, top=8):
    """This morning's picks. Can be asked from 10:01, because the free plan shows prices 15 minutes late."""
    host, head = "https://data.alpaca.markets", {"APCA-API-KEY-ID": os.environ["ALPACA_NEWS_ID"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_NEWS_SECRET"].strip()}
    at = lambda h, m, back=0: (datetime.fromisoformat(day).replace(hour=h, minute=m, tzinfo=NY) - timedelta(days=back)).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    before = at(23, 0, 1)                                                      # today's own bar starts at midnight and must stay out
    spy = bars(fetch, host, head, symbols="SPY", timeframe="1Day", start=at(0, 0, 45), end=before)[0]["SPY"]
    since = datetime.fromisoformat(spy[-1]["t"][:10]).replace(hour=16, tzinfo=NY).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    news = stories(host, head, since, at(9, 45))
    names, stocks = sorted({x["symbol"] for x in news if re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", x["symbol"])}), {}
    for i in range(0, len(names), 200):
        old, new = (some(host, head, names[i:i + 200], **q) for q in ({"timeframe": "1Day", "start": at(0, 0, 45), "end": before, "adjustment": "all"}, {"timeframe": "5Min", "start": at(9, 30), "end": at(9, 44)}))
        for s, b in new.items():
            if len(old.get(s, [])) >= 21 and b:
                last, busy, move = usual(old[s])
                if OPEN[0] < b[0]["o"] / last - 1 < OPEN[1]:
                    stocks[s] = {"price": b[-1]["c"], "busy": busy, "jump": b[-1]["c"] / last - 1, "usual": move}
    print(len(news), "headlines about", len(names), "companies,", sum(believed(x) for x in stocks.values()), "with a jump to match")
    out = pick(stocks, news, reader())[:top]
    print(len(out), "picks")
    return out


if __name__ == "__main__":
    print(json.dumps(today(datetime.now(NY).strftime("%Y-%m-%d"))))
