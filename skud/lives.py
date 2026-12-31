"""Nine ways of trading, side by side, with practice money in one Alpaca paper account. Written down on 25 December 2026, before the first order.

Skud's research
  skud    everything it says. 70% is split evenly between its strategies on paper. 30% is for near misses: it sits in SPY, moves to long government bonds (TLT) or whatever month-end picks for the last days of a month
          (monthend.py, longer.py), and lends a little to dips, split-off companies and 20 stocks dumped in December, drawn by lot, while those are on
  top     only the three strategies that came through most checks, and among equals made most for their worst drop
  near    only the near misses
  steady  half SPY, half Skud's strategies
News (lab/headlines.py). Any stock, the minute a strong headline about it comes in, 5% of the news money each time, as many at once as the money allows. When it runs out, the stock held longest makes room
  full    good news, sold at the close of the next trading day
  quick   the same, sold after half an hour
  bad     bad news instead, betting that people overreacted. Sold at the close of the next trading day
  mix     half skud, half full
To compare
  monkey  buys a random stock whenever full buys one. Whoever can't beat the monkey knows nothing

Tested      lab/instant.py tried the three news rules on May to October 2026 before these lives began: against SPY and before costs, full was 0.14% behind a trade, quick even, bad 0.07% behind. They run anyway, as practice.
A life      starts with $10,000. Nine lives fit into the account's $100,000, so every order goes out at its true size. When a life has lost 30% it sells everything and ends, and a new one starts on the next trading day. Ended lives stay in the book for good.
When        news is looked for every minute while the market is open. What came in overnight may use half of the news money at 9:31, so that something is left for the day. The rest is traded once a day in the last hour.
Who is right  Alpaca. Its orders and holdings are compared with the book before every trade. If they don't match, nothing is traded and the dashboard says so. If the account has been reset, every life ends and new ones start.
Brakes      paper address only, written into the code. No borrowing by a life and no bets on a fall. At most 250 orders a run. Nothing new on a day the three together have lost 8%. The workflow practice-switch.yml pauses everything within a minute.
For research  what an order really cost against the price just before it, compared with the 0.05% the tests assume, and how each kind of news did. None of it counts as a pass: ideas still need the lab's tests.

True to life    Alpaca fills paper orders at the real buying and selling price of that moment, but leaves out fees, the price moving while an order travels, and how much is on offer. So 0.03% is taken off for every order on top, and no order is bigger than
                0.02% of what the stock trades in a day (at least $5 million for news, and far more for the rest). Dividends are left out too, which makes a life look slightly worse than real money would. Taxes aren't counted.

python -m skud.lives [due|watch]      watch: until the market closes
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import real
from .alpaca import fetch
from .store import ROOT, Store, now

PAPER, PRICES = "https://paper-api.alpaca.markets/v2/", "https://data.alpaca.markets/v2/"
BOOK, SHOWN = ROOT / "data" / "lives.json", ROOT / "site" / "lives.json"
# name, share for news, which headlines, how long they are held, where the rest goes
WAYS = {"skud": ("Skud only", 0, None, None, "skud"), "top": ("Top three", 0, None, None, "top"), "near": ("Near misses", 0, None, None, "near"), "steady": ("Half SPY", 0, None, None, "steady"), "mix": ("Mix", .5, "good", "day", "skud"),
        "full": ("Full send", 1, "good", "day", None), "quick": ("Quick news", 1, "good", "half hour", None), "bad": ("Bad news", 1, "bad", "day", None), "monkey": ("Monkey", 1, "luck", "day", None)}
NAMES, NEWS = {k: v[0] for k, v in WAYS.items()}, {k: v[1] for k, v in WAYS.items()}
START, OUT, EXTRA = 10000.0, .70, .0003
PART, HOLD, REST, SMALL, MOST, BAD_DAY, REACH, DRAWN = 20, 2, 30, 15.0, 700, .08, 1.3, 20
SWITCH = "data/lives-switch.json"
NY = ZoneInfo("America/New_York")
WHY = {"n": "news", "s": "plan", "x": "room", "t": "time up", "e": "life over"}


class Mismatch(Exception):
    """Alpaca and the book disagree."""


# ------------------------------------------------------------------------------------------------ Alpaca
class Broker:
    """Alpaca's practice account. The address is fixed, so real money can't be reached from here, whatever the keys are."""
    def __init__(self, send=None, wait=time.sleep):
        key, secret = ((os.environ.get(k) or "").strip().strip("\"'") for k in ("ALPACA_NEWS_ID", "ALPACA_NEWS_SECRET"))
        self.head, self.send, self.wait = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}, send or self.http, wait

    def http(self, method, url, body=None):
        if not url.startswith((PAPER, PRICES)) or (method != "GET" and not url.startswith(PAPER)):
            raise RuntimeError("Only the paper account may be used")
        if method == "GET":
            return fetch(url, self.head)
        q = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {**self.head, "Content-Type": "application/json", "User-Agent": "skud/1.0"}, method=method)
        with urllib.request.urlopen(q, timeout=60) as r:                       # never sent twice by itself
            x = r.read()
        return json.loads(x) if x else {}

    def get(self, path, **q):
        return self.send("GET", PAPER + path + ("?" + urllib.parse.urlencode(q) if q else ""))

    def orders(self, since):
        """Every order since a moment, oldest first."""
        out, seen = [], set()
        while True:
            page = self.get("orders", status="all", after=since, limit=500, direction="asc")
            new = [o for o in page if o["id"] not in seen]
            out += new
            seen |= {o["id"] for o in new}
            if len(page) < 500 or not new:
                return out
            since = new[-1]["submitted_at"]

    def order(self, tag, symbol, side, dollars=None, qty=None):
        """A market order for today. `tag` is its name at Alpaca, and says which life it is for and what the price was. Every run first writes down what was already bought, so a repeated run doesn't buy twice, and Alpaca refuses a second order with the same name."""
        body = {"symbol": symbol, "side": side, "type": "market", "time_in_force": "day", "client_order_id": tag, **({"notional": f"{dollars:.2f}"} if dollars else {"qty": f"{qty:.9f}".rstrip("0").rstrip(".")})}
        for k in range(4):
            try:
                return self.send("POST", PAPER + "orders", body)
            except urllib.error.HTTPError as e:
                said = e.read().decode(errors="replace")[:200]
                if k < 3 and (e.code == 429 or (e.code == 403 and "wash" in said)):         # too many a minute, or another life is just trading the same stock the other way. Neither was taken
                    self.wait(20 if e.code == 429 else 4)
                    continue
                print("Refused:", symbol, side, e.code, said)
                return None

    def last(self, names):
        """The latest price of each name."""
        out, names = {}, sorted(names)
        for i in range(0, len(names), 200):
            got = self.send("GET", PRICES + "stocks/snapshots?" + urllib.parse.urlencode({"symbols": ",".join(names[i:i + 200]), "feed": "iex"}))
            for s, x in got.items():
                p = x and ((x.get("latestTrade") or {}).get("p") or (x.get("dailyBar") or {}).get("c"))
                if p:
                    out[s] = float(p)
        return out


# ------------------------------------------------------------------------------------------------ the book
def fresh(how, n, day):
    return {"id": f"{how}-{n}", "how": how, "n": n, "start": day, "cash": START, "shares": {}, "news": [], "curve": [], "ended": None, "why": None, "orders": 0, "spy": None}


def empty():
    return {"lives": [], "done": [], "trades": [], "since": None, "did": {}, "paused": False, "trouble": None, "picks": [], "costs": {"n": 0, "dollars": 0.0, "paid": 0.0}}


def alive(book):
    return [x for x in book["lives"] if not x["ended"]]


def begin(book, day):
    """Every method always has one life going. A new one never starts on the day the last one ended."""
    for how in NAMES:
        mine = [x for x in book["lives"] if x["how"] == how]
        if not mine or (mine[-1]["ended"] and mine[-1]["ended"] < day):
            book["lives"].append(fresh(how, len(mine) + 1, day))


def tag(life, day, when, why, symbol, side, price):
    return "~".join((life["id"], day, when, why, symbol, side, f"{price:.4f}"))


def fill(book, o):
    """Writes one finished order into the life it belongs to, once."""
    t = (o.get("client_order_id") or "").split("~")
    if len(t) != 7 or o["id"] in book["done"] or o["status"] not in ("filled", "canceled", "expired", "rejected", "done_for_day"):
        return
    book["done"] = (book["done"] + [o["id"]])[-6000:]
    qty, life = float(o.get("filled_qty") or 0), next((x for x in book["lives"] if x["id"] == t[0]), None)
    if not qty or not life:
        return
    price, asked, (_, day, _, why, s, side, _) = float(o["filled_avg_price"]), float(t[6]), t
    sign = 1 if side == "buy" else -1
    life["cash"] -= sign * qty * price + EXTRA * qty * price
    life["orders"] += 1
    if why == "n":
        life["news"].append({"symbol": s, "shares": qty, "day": day, "at": o.get("filled_at") or now(), "paid": qty * price})
    elif why in ("x", "t") or (why == "e" and any(p["symbol"] == s for p in life["news"])):
        left = qty
        for p in list(life["news"]):
            if p["symbol"] == s and left > 1e-9:
                part = min(p["shares"], left)
                gain = part * price / (p["paid"] * part / p["shares"]) - 1
                for k in book["picks"] if life["how"] == "full" else []:
                    if k["symbol"] == s and k["day"] == p["day"]:
                        k["gain"] = round(gain, 4)
                p["paid"] *= 1 - part / p["shares"]
                p["shares"] -= part
                left -= part
                if p["shares"] < 1e-6:
                    life["news"].remove(p)
        if left > 1e-6:
            life["shares"][s] = life["shares"].get(s, 0) - left
    else:
        life["shares"][s] = life["shares"].get(s, 0) + sign * qty
    life["shares"] = {k: v for k, v in life["shares"].items() if v > 1e-6}
    if asked > 0:
        c = book["costs"]
        c["n"], c["dollars"], c["paid"] = c["n"] + 1, c["dollars"] + qty * price, c["paid"] + sign * qty * (price - asked)
        real.note(book, (o.get("filled_at") or now())[:10], side, qty * price, sign * qty * (price - asked))
    book["trades"] = (book["trades"] + [{"at": o.get("filled_at") or now(), "life": life["id"], "symbol": s, "side": side, "dollars": round(qty * price, 2), "why": WHY.get(why, why)}])[-1500:]


def holds(life):
    out = dict(life["shares"])
    for p in life["news"]:
        out[p["symbol"]] = out.get(p["symbol"], 0) + p["shares"]
    return out


def compare(book, positions, day):
    """The book against what Alpaca really holds."""
    want, have = {}, {p["symbol"]: float(p["qty"]) for p in positions}
    for x in book["lives"]:
        for s, q in holds(x).items():
            want[s] = want.get(s, 0) + q
    if want and not have:                                                      # he pressed reset
        for x in alive(book):
            x.update(ended=day, why="The Alpaca account was reset", shares={}, news=[])
        return
    for s in set(want) | set(have):
        a, b = have.get(s, 0), want.get(s, 0)
        if abs(a - b) <= max(1e-4, .002 * max(a, b)):
            continue
        k = a / b if a and b else 0
        whole = next((r for n in range(2, 51) for r in (n, 1 / n, n / 2) if abs(k / r - 1) < .003), None) if k else None
        if not whole:
            raise Mismatch(f"{s}: Alpaca holds {a:g}, the book says {b:g}")
        for x in book["lives"]:                                                # the stock was split
            x["shares"] = {c: q * whole if c == s else q for c, q in x["shares"].items()}
            for p in x["news"]:
                p["shares"] *= whole if p["symbol"] == s else 1


def worth(life, price):
    return life["cash"] + sum(q * price[s] for s, q in holds(life).items())


# ------------------------------------------------------------------------------------------------ what to own
def strategies(state, paper, only=None):
    """The average of what the best of Skud's live strategies, its core, decided last: {symbol: share}."""
    live, last = [i for i, s in state["slots"].items() if s["state"] == "live" and s.get("core", True) and (only is None or i in only)], {}
    for r in paper:
        last[r["id"]] = r
    rows = [last[i] for i in live if i in last]
    if not rows:
        return {}, None
    out = {}
    for r in rows:
        for s, w in r["w"].items():
            out[s] = out.get(s, 0) + w / len(rows)
    return out, max(r["day"] for r in rows)


def near(watch, shown, day, left):
    """The 30% for near misses. watch: every pick. shown: what the dashboard says. left: trading days after today in this month."""
    out, calm = {}, 1.0
    dips = next((i["next"] for i in shown.get("ideas", []) if i["id"] == "dips"), "")
    for s in dips.removeprefix("Holding ").split(", ") if dips.startswith("Holding ") else []:
        out[s] = out.get(s, 0) + .15
    mine = {i: sorted({p["symbol"] for p in watch if p["idea"] == i and p["symbol"] and not p.get("done")}) for i in ("december", "spinoffs")}
    drawn = max((p["decided"][:4] for p in watch if p["idea"] == "december" and p.get("decided")), default=day[:4])      # by the year they were picked in: they are held into January, and the lot must not be drawn again at New Year
    events = sorted({*sorted(mine["december"], key=lambda s: hashlib.sha256((drawn + s).encode()).hexdigest())[:DRAWN], *mine["spinoffs"]})        # hundreds are too many to buy, so twenty are drawn by lot
    for s in events:
        out[s] = out.get(s, 0) + .30 / len(events)
    calm -= sum(out.values())
    pick = [p["symbol"] for p in watch if p["idea"] == "monthend" and p["symbol"] and p["decided"][:7] == day[:7]] if 1 <= left <= 4 else []
    base = pick + (["TLT"] if 1 <= left <= 3 else []) or ["SPY"]
    for s in base:
        out[s] = out.get(s, 0) + calm / len(base)
    return out


def plan(state, paper, watch, shown, top, day, left):
    """What the research part of every way should hold now: {way: {symbol: share}}. None if the research is too old."""
    w, decided = strategies(state, paper)
    if not w or (date.fromisoformat(day) - date.fromisoformat(decided)).days > 6:
        return None                                                            # stale research: leave everything as it is
    close, best = near(watch, shown, day, left), strategies(state, paper, top)[0] if top else {}

    def blend(*parts):
        out = {}
        for share, held in parts:
            for s, x in held.items():
                out[s] = out.get(s, 0) + share * x
        return {s: x for s, x in out.items() if x > 1e-4}
    return {"skud": blend((.7, w), (.3, close)), "near": blend((1, close)), "steady": blend((.5, {"SPY": 1}), (.5, w)), **({"top": blend((1, best))} if best else {})}


# ------------------------------------------------------------------------------------------------ trading
class Desk:
    def __init__(self, book, broker, day, price, at="0000"):
        self.book, self.b, self.day, self.price, self.at, self.sent, self.held = book, broker, day, price, at, 0, []

    def send(self, life, why, symbol, side, dollars=None, qty=None):
        if self.sent >= MOST or not self.price.get(symbol):
            return
        when = self.at                                                         # the minute is part of the order's name
        self.sent += 1
        o = self.b.order(tag(life, self.day, when, why, symbol, side, self.price[symbol]), symbol, side, dollars, qty)
        if o is None and dollars and dollars > self.price[symbol]:             # not every stock can be bought in parts
            self.b.order(tag(life, self.day, when + "w", why, symbol, side, self.price[symbol]), symbol, side, None, math.floor(dollars / self.price[symbol]))

    def settle(self, tries=30):
        """Waits until no order is open, then writes them all down."""
        for _ in range(tries):
            os_ = [o for o in self.b.orders(self.book["since"]) if (o.get("client_order_id") or "").count("~") == 6]
            if all(o["status"] in ("filled", "canceled", "expired", "rejected", "done_for_day") for o in os_):
                break
            self.b.wait(3)
        for o in os_:
            fill(self.book, o)
        if not all(o["id"] in self.book["done"] for o in os_):
            return False
        self.book["since"] = max(self.book["since"], (date.fromisoformat(self.day) - timedelta(days=6)).isoformat() + "T00:00:00Z")
        return True

    def close(self, life):
        for s, q in holds(life).items():
            self.send(life, "e", s, "sell", qty=q)

    def exits(self, life, days, closing, rested):
        """News stocks bought yesterday are sold in the last minutes of today. Anything older should have gone already, so it goes now. Quick news goes after half an hour."""
        for p in life["news"]:
            if WAYS[life["how"]][3] == "half hour":
                if p.get("at", "") < rested:
                    self.send(life, "t", p["symbol"], "sell", qty=p["shares"])
                continue
            old = sum(p["day"] < d <= self.day for d in days) - (HOLD - 1)
            if old > 0 or (old == 0 and closing):
                self.send(life, "t", p["symbol"], "sell", qty=p["shares"])

    def money(self, life):
        """What is left of the life's news money, and the size of one bet."""
        v = worth(life, self.price) * NEWS[life["how"]]
        return min(life["cash"], v - sum(p["shares"] * self.price.get(p["symbol"], 0) for p in life["news"])), v / PART

    def room(self, life, picks, clock):
        """Sells the news stocks held longest, one for each new headline there is no money for. None that was bought less than half an hour ago."""
        have = {p["symbol"] for p in life["news"]}
        left, one = self.money(life)
        need = sum(k["symbol"] not in have for k in picks) - int(max(0, left) / max(one * .9, 1))
        ready = [p for p in sorted(life["news"], key=lambda p: p.get("at", "")) if p.get("at", "") < clock and p["symbol"] not in {k["symbol"] for k in picks}]
        for p in ready[:max(0, need)]:
            self.send(life, "x", p["symbol"], "sell", qty=p["shares"])

    def news(self, life, picks, night):
        """Buys every pick there is money for, the strongest first."""
        if not NEWS[life["how"]]:
            return
        have, (left, one) = {p["symbol"] for p in life["news"]}, self.money(life)
        left -= one * PART / 2 if night else 0
        for k in picks:
            size = min(one, left * .98)
            if k["symbol"] in have or size < max(SMALL, one * .4):
                continue
            self.send(life, "n", k["symbol"], "buy", dollars=size)
            left -= size
            have.add(k["symbol"])
            life["cash"] -= size                                               # set aside, so that no two orders spend the same dollar
            self.held.append((life, size))

    def shift(self, life, want, side):
        """Moves the research part towards the plan. Sells first, buys after they are through. Small changes aren't worth a trade."""
        share = 1 - NEWS[life["how"]]
        want = (want or {}).get(WAYS[life["how"]][4])
        if not share or want is None:
            return
        money, buys = worth(life, self.price) * share, []
        for s in sorted(set(want) | set(life["shares"])):
            if not self.price.get(s):
                continue
            goal, own = want.get(s, 0) * money, life["shares"].get(s, 0) * self.price[s]
            d = goal - own
            if side == "sell" and d < 0 and (goal == 0 or -d > max(SMALL, .15 * goal)):
                self.send(life, "s", s, "sell", qty=life["shares"][s] if goal == 0 else -d / self.price[s])
            if side == "buy" and d > max(SMALL, .15 * goal):
                buys.append((s, d))
        spare = life["cash"] - (worth(life, self.price) * NEWS[life["how"]] - sum(p["shares"] * self.price.get(p["symbol"], 0) for p in life["news"]) if share < 1 else 0)
        total = sum(d for _, d in buys)
        fit = min(1, max(0, spare) * .995 / total) if total else 0
        for s, d in buys:
            if d * fit > 15:
                self.send(life, "s", s, "buy", dollars=d * fit)


def moment(t):
    """Alpaca's clock counts in billionths of a second, which Python can't read."""
    return datetime.fromisoformat(t[:19] + t[-6:])


def session(clock, cal, did, day):
    """What is due now: "late" for the daily trades of the last hour, "look", or None when the market is closed. And whether these are the last minutes."""
    if not clock["is_open"]:
        return None, False
    t = datetime.fromisoformat(clock["timestamp"][:19])
    end = datetime.fromisoformat(f"{day}T{next(c['close'] for c in cal if c['date'] == day)}:00")
    late = end - timedelta(minutes=57) <= t <= end - timedelta(minutes=4) and did.get("late") != day
    return "late" if late else "look", t >= end - timedelta(minutes=10)


def run(book, b, load, listen=None):
    """One visit. load: () -> (state, paper rows, watch picks, what the watch list shows, the top three). listen: (day, time in New York, when the market last closed) -> (new strong headlines, best first; whether they are from overnight)."""
    clock = b.get("clock")
    day, hour = clock["timestamp"][:10], clock["timestamp"][11:16]
    cal = b.get("calendar", start=(date.fromisoformat(day) - timedelta(days=20)).isoformat(), end=(date.fromisoformat(day) + timedelta(days=35)).isoformat())
    what, closing = session(clock, cal, book["did"], day)
    account = b.get("account")
    book["account"] = {"worth": round(float(account["equity"]), 2)}
    book["opens"] = clock["next_open"]
    if not what:
        return "Market closed"
    book["since"] = book["since"] or f"{day}T00:00:00Z"
    price = {p["symbol"]: float(p["current_price"]) for p in b.get("positions")}
    desk = Desk(book, b, day, price, hour.replace(":", ""))
    if not desk.settle():
        return "An order is still open. Waiting for it"
    try:
        compare(book, b.get("positions"), day)
    except Mismatch as e:
        book["trouble"] = f"Stopped, because the book doesn’t match Alpaca. {e}"
        return book["trouble"]
    book["trouble"] = None
    begin(book, day)
    days, left = [c["date"] for c in cal], sum(day < c["date"] and c["date"][:7] == day[:7] for c in cal)
    want, picks, night = plan(*load(), day, left) if what == "late" else None, [], False
    if listen and not book["paused"] and hour >= "09:31" and not closing:
        try:
            picks, night = listen(day, hour, max(f"{c['date']}T{c['close']}" for c in cal if c["date"] < day))
            book["blind"] = None
        except Exception as e:                                                 # no news is no reason to leave the rest alone. Asked again in a minute
            book["blind"] = day
            print("The news couldn't be read:", type(e).__name__, str(e)[:200])
    price |= b.last({*(s for w in (want or {}).values() for s in w), "SPY", *(k["symbol"] for k in picks), *(s for x in alive(book) for s in holds(x))} - set(price))
    lives, v = alive(book), {}
    for x in lives:
        if any(s not in price for s in holds(x)):
            return "A price is missing. Trying again later"
        x["spy"] = x["spy"] or START / price["SPY"]
        v[x["id"]] = worth(x, price)
    if not book["paused"]:
        before = sum(x["curve"][-1][1] if x["curve"] and x["curve"][-1][0] < day else x["curve"][-2][1] if len(x["curve"]) > 1 else START for x in lives)
        rough, full = sum(v.values()) < (1 - BAD_DAY) * before, sum(v.values()) > REACH * float(account["equity"])
        if full:
            book["trouble"] = "The Alpaca account is too small for all lives now. Open a new one with $100,000"
        rested = (moment(clock["timestamp"]).astimezone(timezone.utc) - timedelta(minutes=REST)).strftime("%Y-%m-%dT%H:%M")
        mine = lambda x: [k for k in picks if k["way"] == WAYS[x["how"]][2]]
        for x in lives:
            if x["why"] or v[x["id"]] < OUT * START:
                desk.close(x)
                x["why"] = x["why"] or f"Lost {1 - v[x['id']] / START:.0%}"
            else:
                desk.exits(x, days, closing, rested)
                if picks and not night and not rough and not full and NEWS[x["how"]]:
                    desk.room(x, mine(x), rested)
                if what == "late":
                    desk.shift(x, want, "sell")
        if desk.sent:
            desk.settle()
        for x in lives:
            if not x["why"] and not rough and not full:
                desk.news(x, mine(x), night)
                if what == "late":
                    desk.shift(x, want, "buy")
        for x, size in desk.held:
            x["cash"] += size
        if desk.sent:
            desk.settle()
        for x in lives:
            if x["why"] and not holds(x):
                x["ended"] = day
        bought = {p["symbol"] for x in lives if x["how"] == "full" for p in x["news"] if p["day"] == day}
        known = {(k["symbol"], k["day"]) for k in book["picks"]}
        book["picks"] = (book["picks"] + [{"symbol": k["symbol"], "day": day, "kind": k["kind"], "gain": None} for k in picks if k["way"] == "good" and k["symbol"] in bought and (k["symbol"], day) not in known])[-3000:]
        if what == "late":
            book["did"]["late"] = day
    price |= b.last({s for x in lives for s in holds(x)} - set(price))
    for x in lives:
        point = [day, round(worth(x, price), 2), round(x["spy"] * price["SPY"], 2)]
        x["curve"] = [c for c in x["curve"] if c[0] != day] + [point]
    book["at"] = now()
    book["now"] = {x["id"]: {s: round(q * price[s], 2) for s, q in holds(x).items()} for x in lives}
    return f"{hour} {what}: {len(picks)} headlines, {desk.sent} orders"


# ------------------------------------------------------------------------------------------------ the dashboard
def ready(book, lab, data):
    """How far Skud is from being trusted with real money. Every line is worked out, and all must be there. (what, how it stands, there yet)"""
    days = max((len(x["curve"]) for x in book["lives"] if x["how"] == "skud"), default=0)
    good = sum(bool(s.get("good")) and not s.get("broken") for s in data.get("strategies", [])) + sum(bool((x.get("sealed") or {}).get("ok")) and not x.get("stopped") for x in lab)
    skud = next((x for x in reversed(book["lives"]) if x["how"] == "skud"), None)
    ahead = skud and skud["curve"] and skud["curve"][-1][1] > skud["curve"][-1][2]
    c = book["costs"]
    cost = c["paid"] / c["dollars"] if c["dollars"] else None
    return [["A strategy has passed every check", f"{good} so far", good > 0], ["A year of paper trading", f"{days} of 250 days", days >= 250],
            ["Skud only is ahead of SPY by then", "Too early" if days < 250 else "Yes" if ahead else "No", bool(days >= 250 and ahead)],
            ["Orders cost what the tests assume", "No orders yet" if cost is None else f"{cost:.2%} each, tests assume 0.05%", bool(c["n"] >= 200 and cost <= .0007)],
            ["You say yes", "Never by itself", False]]


def gathered(trades):
    """The newest trades first. One day's many small steps towards the plan are shown as one line."""
    out, place = [], {}
    for t in reversed(trades):
        k = (t["life"], t["at"][:10], t["side"], t["why"])
        if t["why"] in ("plan", "life over", "time up") and k in place:
            place[k]["n"] += 1
            place[k]["dollars"] = round(place[k]["dollars"] + t["dollars"], 2)
        else:
            place[k] = {**t, "n": 1}
            out.append(place[k])
    return out[:60]


def page(book, lab=(), data=None):
    lives = [{**{k: x[k] for k in ("id", "how", "n", "start", "ended", "why", "orders", "curve")}, "name": NAMES[x["how"]], "cash": round(x["cash"], 2), "holds": (book.get("now") or {}).get(x["id"], {}) if not x["ended"] else {},
              "news": [p["symbol"] for p in x["news"]]} for x in book["lives"]]
    kinds = {}
    for k in book["picks"]:
        if k["gain"] is not None:
            kinds.setdefault(k["kind"], []).append(k["gain"])
    c = book["costs"]
    return {"at": book.get("at"), "start": START, "out": OUT, "account": book.get("account"), "paused": book["paused"], "trouble": book["trouble"] or (f"The news couldn’t be read on {book['blind']}" if book.get("blind") else None), "opens": book.get("opens"), "lives": lives, "trades": gathered(book["trades"]),
            "kinds": sorted([[k, len(g), round(sum(g) / len(g), 4)] for k, g in kinds.items()], key=lambda x: -x[1]), "cost": round(c["paid"] / c["dollars"], 6) if c["dollars"] else None, "orders": c["n"], "ready": ready(book, lab, data or {})}


def read(p, other):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else other


def research():
    rows = Store().read("paper")                                               # all of its files: a full one is followed by a new one
    score = lambda s: (sum(c is True for c in s.get("checks") or []), (s.get("year") or 0) / max(.05, abs(s.get("drop") or 1)))
    top = [s["id"] for s in sorted((s for s in read(ROOT / "site" / "data.json", {}).get("strategies", []) if s.get("state") == "live"), key=score, reverse=True)[:3]]
    return read(ROOT / "data" / "state.json", {"slots": {}}), rows, read(ROOT / "data" / "watch.json", {}).get("picks", []), read(ROOT / "site" / "watch.json", {}), top


def sh(*a):
    return subprocess.run(a, cwd=ROOT, check=True, capture_output=True, text=True).stdout


def switch():
    """Whether the owner has pressed stop. The switch lies on the data branch, so it works while a watch is going on."""
    sh("git", "fetch", "-q", "--depth", "1", "origin", "data")
    try:
        return bool(json.loads(sh("git", "show", f"FETCH_HEAD:{SWITCH}"))["stop"])
    except (subprocess.CalledProcessError, ValueError, KeyError):
        return False


def latest():
    sh("./load.sh")
    return research()


def save(book, online):
    BOOK.write_text(json.dumps(book, indent=0), encoding="utf-8")
    SHOWN.write_text(json.dumps(page(book, read(ROOT / "site" / "lab.json", []) + read(ROOT / "site" / "questions.json", []), read(ROOT / "site" / "data.json", {}))), encoding="utf-8")
    if online:
        sh("pc/put.sh", "Practice accounts", "data/lives.json", "site/lives.json")


def watch(book, b, listen, hours=5.4, sleep=time.sleep, clock=time.monotonic, online=True):
    """Looks every minute until the market closes, or until GitHub is about to end the job. True if there is something left of the day."""
    start, saved, wrong = clock(), None, 0
    while clock() - start < hours * 3600:
        c = b.get("clock")
        if not c["is_open"]:
            wait = (datetime.fromisoformat(c["next_open"]) - moment(c["timestamp"])).total_seconds()
            if wait > 95 * 60:
                run(book, b, latest)
                save(book, online)
                return False
            sleep(min(wait + 5, 300))
            continue
        began, n = clock(), len(book["trades"])
        try:
            book["paused"] = switch() if online else book["paused"]
            said, wrong = run(book, b, latest, listen), 0
            if len(book["trades"]) != n or saved is None or clock() - saved > 600 or book["trouble"]:
                print(said, flush=True)
                save(book, online)
                saved = clock()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                book["trouble"] = "Alpaca doesn’t take the keys. After a reset it hands out new ones, which belong in GitHub’s secrets"
                save(book, online)
                return False
            wrong += 1
        except (OSError, subprocess.CalledProcessError) as e:                  # the network, for a moment
            wrong += 1
            print("Trying again:", type(e).__name__, str(e)[:200], flush=True)
        if wrong > 9:
            raise RuntimeError("Ten tries in a row went wrong")
        sleep(max(1, 60 - (clock() - began)))
    return True


def main(do="due"):
    book, b = {**empty(), **read(BOOK, {})}, Broker()
    if not b.head["APCA-API-KEY-ID"]:
        return print("No paper account keys yet")
    if do == "due":                                                            # is it worth getting the news reader ready?
        c = b.get("clock")
        soon = c["is_open"] or (datetime.fromisoformat(c["next_open"]) - moment(c["timestamp"])).total_seconds() < 95 * 60
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write(f"open={'yes' if soon else ''}\n")
        return print("Open or opening soon" if soon else "Closed")
    from lab.headlines import Listener
    if watch(book, b, Listener()):
        print("Handing over to the next job")
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write("more=yes\n")


if __name__ == "__main__":
    main(*sys.argv[1:2])
