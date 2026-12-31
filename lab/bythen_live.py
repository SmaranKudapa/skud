"""Paper bets that nothing happens in time, on questions nobody knows the answer to yet. Nothing is ever bought.

Written down on 31 December 2026. The first bets come from 1 January 2027 on, and nothing below is changed after that.

Question    "Will it happen by <date>?" Is yes too dear, soon after such a question opens?
Evidence    Measured on a public table of Polymarket questions (github.com/nape662/prediction_markets_calibration), everything that ended or was due from 1 July 2026 on left out. Yes at 20 to 80 cents, "no" bought 1.5 cents above
            the middle price, 4% x price x (1 - price) as a fee, every storyline one vote:
                              opened before July 2025                     opened from July 2025 on
              one day old     3.9 cents ahead (standard error 2.0)        8.5 (2.5)
              a week old      7.9 (1.8), 450 storylines                   0.9 (2.5), 257 storylines
            The week was the question asked beforehand, and it did not hold up. The first day was only a look on the side. So both are followed, each with its own count.
Against it  Those are middle prices, not offers, and a new question's offers lie far apart. A second study (github.com/PDiTO/pm-calibration) finds no lean towards yes on Polymarket in 2026 once a price is confirmed by a trade.
            Kalshi's "no" at 90 to 98 cents lost 3 cents a contract (pondletter.com, November 2026), so dear answers are left alone.
Outside     How often similar settled questions came true was tried as a second opinion. It added nothing to the price (0.3 standard errors), so it isn't used.

Questions   Kalshi: subjects of ask.py, and only questions that end early if it happens, at least 1,000 contracts traded. Polymarket: all, at least $1,000 traded. The title must name a date with "by", "before" or "in", and nothing about numbers, prices, winners, elections or words said
            (on the public table 96% of such titles mean no if nothing happens).
Moments     Once a day. "day": 24 to 60 hours after opening. "week": 7 to 9 days after. At least 7 days must be left.
Price       The middle between both sides' best offers is 20 to 80 cents for yes, and the gap between them at most 6 cents. Paid is what 20 questions of "no" would really cost from the offers on the table, at most 5 cents above the middle.
One vote    One bet per storyline and moment, ever, on both markets together: the same series, the same event, or titles that share 60% of their words once dates are taken out. Of several deadlines, the one priced nearest to 50 cents.
Fees        Kalshi's 7% x price x (1 - price) on both. Polymarket asks less.
Counted     Only once the deadline is a week past. An early yes settles at once and a no has to wait, so a count of whatever is settled would look too bad at first, and leaving late ones out would look too good. Those still
            unsettled then are shown as late. Annulled questions pay 50 cents if the market says so, and are counted and shown.
Verdict     Read once for each moment, when 520 bets are counted, or on 31 December 2028: ahead at double fees plus a cent, the luck bar of bets.py for all ideas tested by then, more than government bills on the money tied up until it was
            settled, ahead in 3 of 4 stretches. 520 is what it takes for 1 chance in 3 if the idea is worth 5 cents. Before that only the doubter's money (proof.py) says anything, because it may be watched.
Private     Prices and single bets stay encrypted, as in club.py. Only totals are shown.

python -m lab.bythen_live     safe to run as often as you like
"""
import json
import re
from datetime import datetime, timedelta, timezone

from skud.store import ROOT, now

from . import ask as A, bets as B, club, heat, live
from .proof import proof

LEDGER, SHOWN = ROOT / "data" / "bythen.bin", ROOT / "site" / "bythen.json"
START, DAY, FEW, FULL = datetime(2027, 1, 1, tzinfo=timezone.utc), timedelta(days=1), 5, 520
ARMS = {"day": ("It won’t happen in time, a day after opening", DAY, 2.5 * DAY), "week": ("It won’t happen in time, a week after opening", 7 * DAY, 9 * DAY)}
LOW, HIGH, GAP, WORSE, LEFT, TRADED, ALIKE = .20, .80, .06, .05, 7 * DAY, 1000, .6
MONTH = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
DATED = re.compile(rf"\b(?:by|before)\b.{{0,20}}\b(?:{MONTH}|20\d\d|q[1-4]|end of|year[- ]end)\b|\bin (?:{MONTH}|20\d\d|q[1-4])\s*\??$", re.I)
OTHER = re.compile(r"\bsay\b|\bsays\b|mention|tweet|\bposts?\b|temperature|rainfall|inflation|\bcpi\b|\bgdp\b|\brates?\b|price|above|below|more than|less than|fewer|at least|at most|how many|how much|between|exactly|\d+\+|\d-\d|\d to \d|[$%]"
                   r"|\bhit\b|reach|market cap|approval|\bwin\b|\bwins\b|winner|\bbeat\b|\bvs\.?\b|elect(?:ed|ion)|nominee|\blargest\b|\bbest\b|\btop\b|#1|\bstill\b|remain|\bstay\b|\bnot\b|\bno\b|without|\bnext\b|\bor (?:more|higher|lower|fewer)\b", re.I)
EMPTY = re.compile(rf"\b(?:{MONTH}|q[1-4]|\d+(?:st|nd|rd|th)?|20\d\d|will|the|a|an|by|before|in|on|of|to|be|is|end|this|and|for|with|at|as|it|his|her|their|from)\b")


def fits(title):
    return bool(DATED.search(title.strip()) and not OTHER.search(title))


def words(title):
    return sorted(set(re.findall(r"[a-z]{2,}|\d+", EMPTY.sub(" ", title.lower().replace("’", "").replace("'", "")))))


def alike(a, b):
    a, b = set(a), set(b)
    return bool(a and b) and len(a & b) / len(a | b) >= ALIKE


def when(s):
    d = datetime.fromisoformat(re.sub(r"\+00$", "+00:00", str(s).replace("Z", "+00:00")))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def arm(opened, ends, t):
    return next((a for a, (_, lo, hi) in ARMS.items() if lo <= t - opened < hi), None) if opened >= START - DAY and ends - t >= LEFT else None


# ---- what is open. Every question: place, id, group (series or event), title, opened, ends, and where its offers are

def on_kalshi():
    events, cursor = [], ""
    while True:
        d = club.ask(f"events?status=open&with_nested_markets=true&limit=200&cursor={cursor}")
        events, cursor = events + d["events"], d.get("cursor")
        if not cursor:
            break
    for e in events:
        if e.get("category") not in A.SUBJECTS or "MENTION" in e["series_ticker"]:
            continue
        for m in e.get("markets") or []:
            title = next((x for x in (m.get("title") or "", f"{e.get('title') or ''} {m.get('yes_sub_title') or ''}") if fits(x)), None)
            if title and m.get("can_close_early") and float(m.get("volume_fp") or 0) >= TRADED:
                yield {"place": "kalshi", "id": m["ticker"], "group": e["series_ticker"], "title": title, "opened": m["open_time"], "ends": m["close_time"], "offers": m["ticker"]}


def on_polymarket(t):
    for _, lo, hi in ARMS.values():
        for page in range(50):
            got = json.loads(heat.get(f"{live.GAMMA}/markets?closed=false&volume_num_min={TRADED}&start_date_min={t - hi - DAY:%Y-%m-%dT%H:%M:%SZ}&start_date_max={t - lo:%Y-%m-%dT%H:%M:%SZ}&limit=100&offset={page * 100}"))
            for m in got:
                opened, e = m.get("acceptingOrdersTimestamp") or m.get("startDate"), (m.get("events") or [{}])[0]
                if fits(m.get("question") or "") and json.loads(m.get("outcomes") or "[]") == ["Yes", "No"] and m.get("acceptingOrders") and float(m.get("volumeNum") or 0) >= TRADED and opened and m.get("endDate"):
                    yield {"place": "polymarket", "id": str(m["id"]), "group": f"event {e.get('id') or m['id']}", "title": m["question"], "opened": opened, "ends": m["endDate"], "offers": json.loads(m["clobTokenIds"])}
            if len(got) < 100:
                break


def table(q):
    """Everything on offer now, each side: [(price, how many)]."""
    if q["place"] == "kalshi":
        return club.table(q["offers"])
    return {s: [(float(a["price"]), float(a["size"])) for a in json.loads(heat.get(f"{live.CLOB}/book?token_id={k}")).get("asks") or []] for s, k in zip(("yes", "no"), q["offers"])}


# ---- the bet

def price(offers):
    """(middle price of yes, cost of 20 times no), or None if the offers don't fit the rules."""
    if not offers["yes"] or not offers["no"]:
        return None
    yes, no = (min(p for p, _ in offers[s]) for s in ("yes", "no"))
    mid, paid = (yes + 1 - no) / 2, live.cost([{"price": p, "size": n} for p, n in offers["no"]])
    return (mid, paid) if yes + no - 1 <= GAP + 1e-9 and LOW <= mid <= HIGH and paid is not None and paid <= 1 - mid + WORSE + 1e-9 else None


def known(q, a, bets):
    w = words(q["title"])
    return any(b["arm"] == a and (b["group"] == q["group"] or alike(b["words"], w)) for b in bets)


def look(found, bets, t):
    """Today's new bets: one a storyline and moment."""
    good = []
    for q in found:
        a = arm(when(q["opened"]), when(q["ends"]), t)
        if a and not known(q, a, bets):
            try:
                p = price(table(q))
            except Exception as e:                                                             # one question's trouble must not stop the others
                print("offers:", type(e).__name__)
                continue
            if p:
                good.append((abs(p[0] - .5), q["place"], q["id"], a, q, p))
    out = []
    for *_, a, q, (mid, paid) in sorted(good, key=lambda g: g[:4]):
        if not known(q, a, bets + out):
            out.append({"arm": a, "place": q["place"], "id": q["id"], "group": q["group"], "words": words(q["title"]), "ends": q["ends"], "mid": round(mid, 4), "paid": round(paid, 4), "written": now()})
    return out


# ---- what came of it

def won(b):
    """1 if no won, 0 if yes did, .5 if annulled at half, None when it isn't known."""
    if b["place"] == "kalshi":
        return {"no": 1, "yes": 0}.get(club.result(b["id"]))
    m = json.loads(heat.get(f"{live.GAMMA}/markets/{b['id']}"))
    p = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
    if not m.get("closed") or len(p) != 2:
        return None
    return 1 if p[1] > .99 else 0 if p[0] > .99 else .5 if abs(p[0] - .5) < .01 and abs(p[1] - .5) < .01 else None


def settle(bets):
    for b in bets:
        if b.get("won") is None:
            try:
                w = won(b)
            except Exception as e:                                                             # asked again next time
                print("settling:", type(e).__name__)
                continue
            if w is not None:
                b |= {"won": w, "gain": round(w - b["paid"] - B.fee(b["paid"]), 4), "settled": now()}


def totals(bets, t):
    out = []
    for a, (name, *_) in ARMS.items():
        mine = [b for b in bets if b["arm"] == a]
        due = [b for b in mine if when(b["ends"]) + 7 * DAY < t]
        done = [b for b in due if b.get("won") is not None]
        few = len(done) < FEW
        out.append({"id": f"bythen-{a}", "name": name, "bets": len(mine), "done": len(done), "late": len(due) - len(done), "annulled": sum(b["won"] == .5 for b in done), "needed": FULL,
                    "won": None if few else sum(b["won"] == 1 for b in done), "gain": None if few else round(sum(b["gain"] for b in done) / len(done), 4),
                    "proof": None if few else proof((b["ends"][:10], b["paid"] + B.fee(b["paid"]), b.get("won")) for b in due)})                                # a late one holds the count up, as everywhere (proof.py)
    return {"at": now(), "since": f"{START:%Y-%m-%d}", "ideas": out}


def main(t=None):
    t = t or datetime.now(timezone.utc)
    bets = json.loads(club.box().decrypt(LEDGER.read_bytes()))["bets"] if LEDGER.exists() else []
    settle(bets)
    if t >= START:
        for name, get in (("Kalshi", on_kalshi), ("Polymarket", lambda: on_polymarket(t))):
            try:
                found = list({q["id"]: q for q in get()}.values())
                new = look(found, bets, t)
            except Exception as e:                                                             # one market's trouble must not stop the other
                print(f"::warning::{name} could not be read for bythen_live: {type(e).__name__}")
                continue
            bets += new
            print(name, len(found), "questions with a fitting title,", len(new), "new bets")
    LEDGER.write_bytes(club.box().encrypt(json.dumps({"bets": bets}).encode()))
    SHOWN.write_text(json.dumps(totals(bets, t), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
