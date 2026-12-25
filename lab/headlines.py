"""Which stock just got strongly good news? Used by the practice accounts (skud/lives.py), and tested on eight months of old headlines in lab/instant.py, with the same rules. Written down on 25 December 2026, before the first pick.

News       Alpaca's free feed: headlines about one company only. Left out: those that only describe the price ("shares are trading higher"), and takeovers, where the price is pinned
Good       FinBERT (Araci, 2019), a free language model that reads financial news: chance of good minus chance of bad at least 0.9. Bad news: at most -0.9
Luck       for every good headline a random US company, by the same limits, for the monkey
Stocks     any US stock at $2 or more that trades at least $5 million a day, averaged over 20 days
Order      the surest first

How fast   Looked at every minute. But the free feed itself comes in batches, on the hour and the half hour, so a headline is up to half an hour old. That can't be fixed for free: the press agencies' own feeds don't allow programs.

Headlines belong to their publisher. They are read, never stored or shown: only the kind of news is.
"""
import gzip
import json
import os
import random
import re
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from skud.alpaca import bars, fetch
from skud.store import ROOT

NY = ZoneInfo("America/New_York")
GOOD, CHEAP, BUSY = .9, 2, 5e6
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
                out.append({"symbol": x["symbols"][0], "title": x["headline"], "at": x["created_at"]})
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


def usual(b):
    """From daily bars before today: the last close and the dollars traded a day."""
    b = b[-20:]
    return b[-1]["c"], sum(x["c"] * x["v"] for x in b) / len(b)


class Listener:
    """Called every minute. Gives each strong headline once: [{symbol, mark, kind, way: good, bad or luck}], the surest first, and whether they are from overnight."""
    def __init__(self, now=lambda: datetime.now(timezone.utc)):
        self.host, self.head = "https://data.alpaca.markets", {"APCA-API-KEY-ID": os.environ["ALPACA_NEWS_ID"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_NEWS_SECRET"].strip()}
        self.now, self.read, self.since, self.heard, self.stocks = now, None, None, set(), {}
        seen = json.loads(gzip.decompress((ROOT / "skud" / "companies.json.gz").read_bytes()))
        self.all = sorted(seen[max(seen, key=int)])

    def allowed(self, names, day):
        ask = [s for s in names if s not in self.stocks and re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", s)]
        end = (datetime.fromisoformat(day) - timedelta(days=1)).strftime("%Y-%m-%dT23:00:00Z")          # today's own bar must stay out
        for i in range(0, len(ask), 200):
            got = some(self.host, self.head, ask[i:i + 200], timeframe="1Day", start=(datetime.fromisoformat(day) - timedelta(days=45)).strftime("%Y-%m-%dT00:00:00Z"), end=end, adjustment="split")
            for s in ask[i:i + 200]:
                price, busy = usual(got[s]) if len(got.get(s, [])) >= 20 else (0, 0)
                self.stocks[s] = price >= CHEAP and busy >= BUSY
        return {s for s in names if self.stocks.get(s)}

    def luck(self, n, day, now):
        """n random companies out of all that filed something in the last years, by the same limits."""
        if not n:
            return []
        lot = random.Random(now.isoformat())
        some_ = lot.sample(self.all, min(12 * n, len(self.all)))
        ok = self.allowed(some_, day)
        return [{"symbol": s, "mark": 0, "kind": "Luck", "way": "luck"} for s in some_ if s in ok][:n]

    def __call__(self, day, hour, closed):
        """closed: when the market last closed, New York time."""
        now, night = self.now(), self.since is None and hour < "10:00"
        since = self.since or ((datetime.fromisoformat(closed).replace(tzinfo=NY) - timedelta(minutes=10)).astimezone(timezone.utc) if night else now - timedelta(minutes=35))
        news = [x for x in stories(self.host, self.head, (since - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ"), now.strftime("%Y-%m-%dT%H:%M:%SZ")) if (x["symbol"], x["title"]) not in self.heard]
        ok = self.allowed(sorted({x["symbol"] for x in news}), day)
        want = [x for x in news if x["symbol"] in ok and not PINNED.search(x["title"])]
        out = {}
        if want:
            self.read = self.read or reader()
            for x, m in zip(want, self.read([x["title"] for x in want])):
                if abs(m) >= GOOD and abs(m) > out.get(x["symbol"], {"mark": 0})["mark"]:
                    out[x["symbol"]] = {"symbol": x["symbol"], "mark": abs(m), "kind": kind([x["title"]]), "way": "good" if m > 0 else "bad"}
        luck = self.luck(sum(k["way"] == "good" for k in out.values()), day, now)
        self.heard |= {(x["symbol"], x["title"]) for x in news}
        self.since = now
        return sorted(out.values(), key=lambda k: -k["mark"]) + luck, night
