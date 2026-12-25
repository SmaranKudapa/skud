"""Three ways of trading, side by side, with practice money in one Alpaca paper account. Written down on 25 December 2026, before the first order.

  skud   only what Skud's research says. 70% is split evenly between its strategies on paper. 30% is for near misses: it sits in SPY, moves to long government bonds (TLT) or whatever month-end picks for the last days of a month
         (monthend.py, longer.py), and lends a little to dips, split-off companies and 20 stocks dumped in December, drawn by lot, while those are on
  full   everything on news: up to four stocks at a time, a quarter each, held for three trading days (lab/headlines.py picks them)
  mix    half of each

A life      starts with $33,000 of the account's $100,000. When it has lost 30% it sells everything and ends, and a new one starts on the next trading day. Ended lives stay in the book and on the dashboard for good.
When        news is bought once a day from 10:00 to noon New York time. The rest is traded once a day in the last hour. In between only the emergency exits are looked at: a news stock that has lost 10% is sold, from its second day on.
Who is right  Alpaca. Its orders and holdings are compared with the book before every trade. If they don't match, nothing is traded and the dashboard says so. If the account has been reset, every life ends and new ones start.
Brakes      paper address only, written into the code. No borrowing by a life and no bets on a fall. At most 250 orders a run. Nothing new on a day the three together have lost 8%. "stop" in the workflow lives.yml pauses everything.
For research  what an order really cost against the price just before it, compared with the 0.05% the tests assume, and how each kind of news did. None of it counts as a pass: ideas still need the lab's tests.

Known weakness  Alpaca fills paper orders of any size at the quoted price and pays no dividends.

python -m skud.lives [due|look|stop|go]
"""
import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .alpaca import fetch
from .store import ROOT, now

PAPER, PRICES = "https://paper-api.alpaca.markets/v2/", "https://data.alpaca.markets/v2/"
BOOK, SHOWN = ROOT / "data" / "lives.json", ROOT / "site" / "lives.json"
NAMES = {"mix": "Mix", "full": "Full send", "skud": "Skud only"}
START, OUT, NEWS = 33000.0, .70, {"mix": .5, "full": 1.0, "skud": 0.0}
SLOTS, HOLD, STOP, SMALL, MOST, BAD_DAY, REACH, DRAWN = 4, 3, .10, 50.0, 250, .08, 1.3, 20
NY = ZoneInfo("America/New_York")
WHY = {"n": "news", "s": "plan", "x": "stop", "t": "time up", "e": "life over"}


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
    book["done"] = (book["done"] + [o["id"]])[-3000:]
    qty, life = float(o.get("filled_qty") or 0), next((x for x in book["lives"] if x["id"] == t[0]), None)
    if not qty or not life:
        return
    price, asked, (_, day, _, why, s, side, _) = float(o["filled_avg_price"]), float(t[6]), t
    sign = 1 if side == "buy" else -1
    life["cash"] -= sign * qty * price
    life["orders"] += 1
    if why == "n":
        life["news"].append({"symbol": s, "shares": qty, "day": day, "paid": qty * price})
    elif why in ("x", "t") or (why == "e" and any(p["symbol"] == s for p in life["news"])):
        left = qty
        for p in list(life["news"]):
            if p["symbol"] == s and left > 1e-9:
                part = min(p["shares"], left)
                gain = part * price / (p["paid"] * part / p["shares"]) - 1
                for k in book["picks"]:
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
def strategies(state, paper):
    """The average of what Skud's live strategies decided last: {symbol: share}."""
    live, last = [i for i, s in state["slots"].items() if s["state"] == "live"], {}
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
    events = sorted({*sorted(mine["december"], key=lambda s: hashlib.sha256((day[:4] + s).encode()).hexdigest())[:DRAWN], *mine["spinoffs"]})        # hundreds are too many to buy, so twenty are drawn by lot
    for s in events:
        out[s] = out.get(s, 0) + .30 / len(events)
    calm -= sum(out.values())
    pick = [p["symbol"] for p in watch if p["idea"] == "monthend" and p["symbol"] and p["decided"][:7] == day[:7]] if 1 <= left <= 4 else []
    base = pick + (["TLT"] if 1 <= left <= 3 else []) or ["SPY"]
    for s in base:
        out[s] = out.get(s, 0) + calm / len(base)
    return out


def plan(state, paper, watch, shown, day, left):
    w, decided = strategies(state, paper)
    if not w or (date.fromisoformat(day) - date.fromisoformat(decided)).days > 6:
        return None                                                            # stale research: leave everything as it is
    out = {s: .7 * x for s, x in w.items()}
    for s, x in near(watch, shown, day, left).items():
        out[s] = out.get(s, 0) + .3 * x
    return {s: x for s, x in out.items() if x > 1e-4}


# ------------------------------------------------------------------------------------------------ trading
class Desk:
    def __init__(self, book, broker, day, price):
        self.book, self.b, self.day, self.price, self.sent = book, broker, day, price, 0

    def send(self, life, when, why, symbol, side, dollars=None, qty=None):
        if self.sent >= MOST or not self.price.get(symbol):
            return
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

    def close(self, life, when):
        for s, q in holds(life).items():
            self.send(life, when, "e", s, "sell", qty=q)

    def exits(self, life, when, days):
        """News stocks whose three days are over (in the last hour), or that have lost 10% (any time)."""
        for p in life["news"]:
            old, lost = sum(p["day"] < d <= self.day for d in days) >= HOLD - 1, p["day"] < self.day and p["shares"] * self.price.get(p["symbol"], 1e9) < (1 - STOP) * p["paid"]
            if lost or (old and when == "late"):
                self.send(life, when, "x" if lost else "t", p["symbol"], "sell", qty=p["shares"])

    def news(self, life, picks):
        share, v = NEWS[life["how"]], worth(life, self.price)
        have = {p["symbol"] for p in life["news"]}
        for k in [k for k in picks if k["symbol"] not in have][:max(0, SLOTS - len(have))] if share else []:
            size = min(v * share / SLOTS, life["cash"] * .98 / 1)
            if size > SMALL:
                self.send(life, "news", "n", k["symbol"], "buy", dollars=size)
                life["cash"] -= size                                           # set aside, so that four orders can't spend the same dollar
                self.held.append((life, size))

    def shift(self, life, want, side):
        """Moves the research part towards the plan. Sells first, buys after they are through. Small changes aren't worth a trade."""
        share = 1 - NEWS[life["how"]]
        if not share or want is None:
            return
        money, buys = worth(life, self.price) * share, []
        for s in sorted(set(want) | set(life["shares"])):
            if not self.price.get(s):
                continue
            goal, own = want.get(s, 0) * money, life["shares"].get(s, 0) * self.price[s]
            d = goal - own
            if side == "sell" and d < 0 and (goal == 0 or -d > max(SMALL, .15 * goal)):
                self.send(life, "late", "s", s, "sell", qty=life["shares"][s] if goal == 0 else -d / self.price[s])
            if side == "buy" and d > max(SMALL, .15 * goal):
                buys.append((s, d))
        spare = life["cash"] - (worth(life, self.price) * NEWS[life["how"]] - sum(p["shares"] * self.price.get(p["symbol"], 0) for p in life["news"]) if share < 1 else 0)
        total = sum(d for _, d in buys)
        fit = min(1, max(0, spare) * .995 / total) if total else 0
        for s, d in buys:
            if d * fit > 5:
                self.send(life, "late", "s", s, "buy", dollars=d * fit)

    held = ()


def session(clock, cal, did, day):
    """What is due now: "news", "late", "look", or None when the market is closed."""
    if not clock["is_open"]:
        return None
    t = datetime.fromisoformat(clock["timestamp"][:19]).replace(tzinfo=None)
    end = datetime.fromisoformat(f"{day}T{next(c['close'] for c in cal if c['date'] == day)}:00")
    if end - timedelta(minutes=57) <= t <= end - timedelta(minutes=4) and did.get("late") != day:
        return "late"
    if t.replace(hour=10, minute=1, second=0) <= t < t.replace(hour=12, minute=0, second=0) and did.get("news") != day:
        return "news"
    return "look"


def run(book, b, load, picks=None):
    """One visit. load: () -> (state, paper rows, watch picks, what the watch list shows). picks: () -> today's news picks."""
    clock = b.get("clock")
    day = clock["timestamp"][:10]
    cal = b.get("calendar", start=(date.fromisoformat(day) - timedelta(days=20)).isoformat(), end=(date.fromisoformat(day) + timedelta(days=35)).isoformat())
    what = session(clock, cal, book["did"], day)
    account = b.get("account")
    book["account"] = {"worth": round(float(account["equity"]), 2)}
    book["opens"] = clock["next_open"]
    if not what:
        return "Market closed"
    book["since"] = book["since"] or f"{day}T00:00:00Z"
    price = {p["symbol"]: float(p["current_price"]) for p in b.get("positions")}
    desk = Desk(book, b, day, price)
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
    want = plan(*load(), day, left) if what == "late" else None
    fresh_picks, read_it = [], True
    if what == "news" and picks and not book["paused"]:
        try:
            fresh_picks = picks(day)
        except Exception as e:                                                 # no news is no reason to leave the rest alone. Tried again until noon
            read_it = False
            print("The news couldn't be read:", type(e).__name__, str(e)[:200])
    book["blind"] = day if not read_it else None if what == "news" else book.get("blind")
    price |= b.last({*(want or {}), "SPY", *(k["symbol"] for k in fresh_picks), *(s for x in alive(book) for s in holds(x))} - set(price))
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
            book["trouble"] = "The Alpaca account is too small for three lives now. Reset it to $100,000"
        for x in lives:
            if x["why"] or v[x["id"]] < OUT * START:
                desk.close(x, what)
                x["why"] = x["why"] or f"Lost {1 - v[x['id']] / START:.0%}"
            else:
                desk.exits(x, what, days)
                if what == "late":
                    desk.shift(x, want, "sell")
        desk.settle()
        desk.held = []
        for x in lives:
            if not x["why"] and not rough and not full:
                if what == "news":
                    desk.news(x, fresh_picks)
                if what == "late":
                    desk.shift(x, want, "buy")
        for x, size in desk.held:
            x["cash"] += size
        desk.settle()
        for x in lives:
            if x["why"] and not holds(x):
                x["ended"] = day
        if what == "news":
            bought = {p["symbol"] for x in lives for p in x["news"] if p["day"] == day}
            book["picks"] = (book["picks"] + [{"symbol": k["symbol"], "day": day, "kind": k["kind"], "jump": round(k["jump"], 4), "gain": None} for k in fresh_picks if k["symbol"] in bought])[-600:]
        if what == "late" or (what == "news" and read_it):
            book["did"][what] = day
    price |= b.last({s for x in lives for s in holds(x)} - set(price))
    for x in lives:
        point = [day, round(worth(x, price), 2), round(x["spy"] * price["SPY"], 2)]
        x["curve"] = [c for c in x["curve"] if c[0] != day] + [point]
    book["at"] = now()
    book["now"] = {x["id"]: {s: round(q * price[s], 2) for s, q in holds(x).items()} for x in lives}
    return f"{what}: {desk.sent} orders"


# ------------------------------------------------------------------------------------------------ the dashboard
def ready(book, lab, data):
    """How far Skud is from being trusted with real money. Every line is worked out, and all must be there. (what, how it stands, there yet)"""
    days = max((len(x["curve"]) for x in book["lives"] if x["how"] == "skud"), default=0)
    good = sum(bool(s.get("good")) for s in data.get("strategies", [])) + sum(bool((x.get("sealed") or {}).get("ok")) for x in lab)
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
        if t["why"] in ("plan", "life over") and k in place:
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
    rows = [json.loads(x) for x in (ROOT / "data" / "paper.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return read(ROOT / "data" / "state.json", {"slots": {}}), rows, read(ROOT / "data" / "watch.json", {}).get("picks", []), read(ROOT / "site" / "watch.json", {})


def main(do="look"):
    book, b = {**empty(), **read(BOOK, {})}, Broker()
    if not b.head["APCA-API-KEY-ID"]:
        return print("No paper account keys yet")
    if do == "due":                                                            # tells the workflow whether the news reader has to be installed
        what = None
        try:
            clock = b.get("clock")
            day = clock["timestamp"][:10]
            what = session(clock, b.get("calendar", start=day, end=day), book["did"], day)
        except urllib.error.HTTPError as e:
            print("Alpaca said", e.code)
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write(f"what={what or 'closed'}\n")
        return print("Due:", what)
    if do in ("stop", "go"):
        book["paused"] = do == "stop"
    from lab.headlines import today
    try:
        print(run(book, b, research, today))
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise
        book["trouble"] = "Alpaca doesn’t take the keys. After a reset it hands out new ones, which belong in GitHub’s secrets"
        print(book["trouble"])
    BOOK.write_text(json.dumps(book, indent=0), encoding="utf-8")
    SHOWN.write_text(json.dumps(page(book, read(ROOT / "site" / "lab.json", []) + read(ROOT / "site" / "questions.json", []), read(ROOT / "site" / "data.json", {}))), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:2])
