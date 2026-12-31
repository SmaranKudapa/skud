"""The referee: does every judge in Skud still tell luck from skill? Run each week, and whenever a judge changes. It tests the tests, never an idea.   python -m lab.referee [part of a name]

Why         Skud decides by itself what passed. In December 2026 several of its luck checks turned out crooked (lab/ruler.py, tests/test_judges.py), and nobody would have noticed for months. So nothing is taken on trust any more.
How         Every judge gets made-up worlds in which the truth is known.
  blind     Ideas that are worth exactly nothing, but built to look tempting: they hold on wild days, sell long shots, share one cause, remember yesterday. The judge may pass no more of them than it says it does.
  real      Ideas that truly work, planted so strongly that a perfect judge would find at least nine in ten (four standard errors). A judge that finds fewer than half is no use either.
Marks, written down on 31 December 2026 before the first run
  crooked   passes over twice the share of blind ideas that it promises, and by more than chance explains (less than 1 in 1,000)
  asleep    finds under half of the real ones
  Since the evening of 31 December 2026, stricter: each kind of blind idea of a judge is counted alone as well, by the same two marks. Before, a trick that fooled a judge in 9% of cases was hidden among seven that didn't.
Then        The page says so and an alarm goes out. Nothing a crooked judge passed counts until it is mended. The marks never change after a result. A judge that gets mended gets a line in lab/night.md or lab/ideas.md.
Attacked    On the evening of 31 December 2026 somebody tried to fool every judge with worthless ideas of the kind Skud's scouts write, partly on real days since 1926. Seven holes were found. The tricks are now among the blind ideas, and what let them through is mended
            for everything judged from then on (strict=True where older tests must keep their rules). No verdict was changed.
Known holes  Worlds that still fool a judge over twice as often as promised. Nothing small mends them, so read a pass with this in mind.
  bets.judge       bets that wait for weeks on one shared cause: 13% at 1%. It stays as it is, because the older tests have their verdicts from it, and new ideas go through fresh.py, whose rounds hold (0 of 1,000).
  fresh.py         only if the shared cause lasts longer than a round and the test does not say so with `round`: 16% at 2% if a month hangs together and a round is taken as a week.
  bots on paper    names that climb quietly and fall off a cliff about once in 400 days: 14% at 1%. A year on paper is too short to see the cliff.
  which funds      always holding the same three of 17 industries: 2.1% at 1%. A taste for what happened to do well is luck of the whole stretch, not of the days. And leads that wander for months: 7% if as much as 1% of a day's swing is such a drift. Real industries showed 1.3 to 1.6%.
  formulas         a steady taste for small, cheap or rising companies: 2.4% at 1% on days since 1927, 0.8% on days since 2001.
  search for bots  attacked on real industries and made-up names, at its loosest bar of 5%: 0.2 to 2.6%, so straight there. But names that fall off a cliff once in six years get through in 2.6% of cases at ANY bar, also at the 1 in 10,000 used now. Mending it means changing
                   skud/checks.py and its VERSION, which was not done. Its sealed years and the paper exam come after it.
Not covered  Data that knew the future, rules changed after a look, and ideas tried but not counted. For the first the tests change the future and see whether the past moves, for the others the rules are committed before the result.
"""
import json
import math
import os
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from skud import checks, engine as E, market, team
from skud.store import ROOT, now

from . import askmill, bets as B, films_live, fresh, fundmill, insiders, monthend, monthend_live, monthend_world, oddsmill, pickmill, proof, ruler, timing, words_2027, worldquant

STRONG, TWICE, RARE, HALF = 4.0, 2.0, .001, .5
PRICES = None                 # real ones, for the first judge. Without keys it sits out
tail = checks.tail


def wild(g, n):
    """Daily returns with calm and wild spells, and nothing to know about them."""
    h, e = np.zeros(n), .17 * g.standard_normal(n)
    for t in range(1, n):
        h[t] = .985 * h[t - 1] + e[t]
    return .009 * np.exp(h / 2) * g.standard_normal(n)


def when(g, k, r, days):
    """Days on which a fund is held, by rules that can't know anything."""
    past = pd.Series(r).rolling(20).std().shift(2).fillna(0).to_numpy()
    fell = pd.Series(r).rolling(5).sum().shift(2).fillna(0).to_numpy()
    if k == 0:
        return past > np.quantile(past, .85)
    if k == 1:
        return fell < np.quantile(fell, .15)
    if k == 2:
        return fundmill.calendar(days).left.to_numpy() < 4
    slow = pd.Series(g.standard_normal(len(r))).ewm(halflife=15).mean().to_numpy()
    return slow > np.quantile(slow, .7)


def cliffs(g, n):
    """A fund that creeps up a little every day and falls hard for five days about once in two years, as one of risky bonds or sold insurance does."""
    r = .0004 + .002 * g.standard_normal(n)
    for a in np.flatnonzero(g.random(n) < 1 / 500):
        r[a:a + 5] -= .02 * g.exponential(1, 5)[:len(r[a:a + 5])]
    return r


def kinds(n):
    """How many kinds of blind ideas a judge gets, by k. Each is counted alone too."""
    def mark(judge):
        judge.kinds = n
        return judge
    return mark


# ---- each judge: a function that gives, for one world, how sure the judge was (p). truth: 0 for a blind idea, STRONG for a real one

def search_judge(g, truth, k):
    """Names picked by noise from each of Skud's lists, on real prices up to the hidden years. The bar is that of a first idea, 5%."""
    m, pool = PRICES, ruler.LISTS[k % len(ruler.LISTS)]
    W = ruler.blind(m, pool, g)
    x, held, turn = E.daily(W, m.returns)
    R = m.control
    if truth:
        d = x - (held.mean(0) * R).sum(1)
        R = R + truth * d.std() / math.sqrt(len(d)) * (held > 0) / max(1 - float(held.mean(0).max()) * 2, .5)
        x = x + ((R - m.control) * held).sum(1)
    z, p, _ = checks._versus_random(x, held, turn, R, k, checks.listed({"pool": pool, "top": 0}, m))
    return p if checks.choices(x, held, R) >= checks.CHOICES else 1.0


@kinds(9)
def days_judge(g, truth, k):
    days = pd.bdate_range("2013-01-01", "2022-12-31")
    k %= 9
    r = cliffs(g, len(days)) if k == 8 else wild(g, len(days))
    p = when(g, 3 if k == 8 else k % 4, r, days).astype(float)
    if k == 7:                                                                           # one busy day a month, like a Fed day
        p = (days.day == 15).astype(float)
        r = np.where(p > 0, 2 * r, r)
    a = p - p.mean()
    r = r + truth * float((a * r).std()) / math.sqrt(len(r)) / a.var() * a
    return fundmill.luck(p[:, None], (r - r.mean())[:, None])


@kinds(4)
def seasons_judge(g, truth, k):
    """The last kind: a price that falls for nine years and rises for nine, or the other way round, and a signal that grows more common with time."""
    timing.SHUFFLES = 1000                                                                   # enough for a bar of 1%
    rows, r = {y: np.arange(y * 250 + 100, y * 250 + 190) for y in range(18)}, 2 * wild(g, 4500)
    p = when(g, k % 2 if k % 3 else 3, r, None).astype(float)
    if k % 4 == 3:
        t = np.arange(4500)
        noise = pd.Series(g.standard_normal(4500)).ewm(halflife=8).mean().to_numpy()
        r = .015 * g.standard_normal(4500) + np.where(t < 2250, -.0015, .0015) * g.choice([-1, 1])
        p = (noise / noise.std() + np.linspace(-1.2, 1.2, 4500) > .5).astype(float)
    on = np.concatenate(list(rows.values()))
    a = np.zeros(4500)
    a[on] = p[on] - p[on].mean()
    r = r + truth * float((a * r)[on].std()) / math.sqrt(len(on)) / max(a[on].var(), 1e-9) * a
    return timing.luck(p, r, rows, k, strict=True)[0]


def funds_judge(g, truth, k):
    n, e = 2500, g.standard_normal(2600)
    for t in range(1, 2600):
        e[t] += .2 * e[t - 1]
    x = e[100:] * .006
    x += truth * pickmill.swing(x) / math.sqrt(n)
    return tail(pickmill.seen(pd.DataFrame({"extra": x, "fee": 0.0}))["z"])


@kinds(2)
def formulas_judge(g, truth, k):
    """Names that move with the market a little more than those they are compared with. The second kind remembers: its style goes on for a day or two, as small companies' prices do."""
    n = 1500
    mk = .0004 + wild(g, n)
    lead = g.uniform(-.3, .3) * mk + .004 * g.standard_normal(n)
    if k % 2:
        for t in range(1, n):
            lead[t] += .2 * lead[t - 1]
    lead += truth * (.005 if k % 2 else .004) / math.sqrt(n)
    x = worldquant.clean(pd.DataFrame({"lead": lead, "fee": 0.0, "market": mk}))
    return tail(float(x.mean() / fundmill.swing(x.to_numpy()) * math.sqrt(n)))


@kinds(3)
def events_judge(g, truth, k):
    """Trades after some event, 20 days each, often several at once and in bunches. The last kind: takeovers that nearly always close."""
    if k % 3 == 2:
        return deals(g, truth)
    k %= 3
    T, N, L = 1500, 200, 20
    days = pd.bdate_range("2015-01-01", periods=T)
    start = np.sort(g.integers(0, T - L, N) if k % 2 else np.concatenate([g.integers(0, T - L - 5, N // 5)] * 5) + g.integers(0, 5, N))
    shared, done = .004 * g.standard_normal(T), []
    edge = truth * .018 * math.sqrt(1 / (N * L)) * (1 if k % 2 else 1.25)
    for s in start:
        i = slice(s, s + L)
        like = .01 * g.standard_normal(L)
        done.append((days[i], like + shared[i] + .017 * g.standard_normal(L) + edge * 1.35, like))
    return next(c["got"] for c in insiders.judge(done, days, np.zeros(T), 0, strict=True)[0]["checks"] if c["check"] == "luck")


def deals(g, truth):
    """Sixty takeovers for 63 days each: a small gain nearly every day, and 6 in 100 break and lose a quarter. Worth nothing on average."""
    T, N, L, off = 1500, 60, 63, .06
    days, done = pd.bdate_range("2015-01-01", periods=T), []
    for s in np.sort(g.integers(0, T - L, N)):
        x = .003 * g.standard_normal(L) + .25 * off / L + truth * .25 * math.sqrt(off / N) / L
        if g.random() < off:
            x[g.integers(L)] -= .25
        done.append((days[s:s + L], x, np.zeros(L)))
    return next(c["got"] for c in insiders.judge(done, days, np.zeros(T), 0, strict=True)[0]["checks"] if c["check"] == "luck")


def made_bets(g, n, truth, k):
    """Bets at fair prices after fees. A few a day share one coin."""
    share = 1 + k % 3
    paid = np.round(g.uniform(*((.85, .97) if k % 4 == 3 else (.15, .85)), n), 2)
    fee = B.fee(paid)
    coin = np.repeat(g.random(n // share + 1), share)[:n]
    edge = truth * math.sqrt((paid * (1 - paid)).mean() * share / n)
    at = pd.Timestamp("2024-01-01", tz="UTC") + pd.to_timedelta(np.repeat(np.sort(g.uniform(0, 400, n // share + 1)), share)[:n], unit="D")
    chance = np.minimum(paid + fee + edge, 1)
    return pd.DataFrame({"at": at, "bought": at, "closed": at + pd.Timedelta(hours=6), "paid": paid, "won": (coin < chance).astype(float)})


RATES = {"2020-01-31": 4.0, "2027-12-31": 4.0}


def bets_judge(g, truth, k):
    return B.judge(made_bets(g, 600, truth, k), RATES, k)["checks"][1]["got"]


def one_cause(g, n, truth, wait=30):
    """Fair bets that are open for weeks. All bought in one month hang a little on the same thing, and are settled on different days."""
    at, paid = np.sort(g.uniform(0, 400, n)), np.round(g.uniform(.2, .8, n), 2)
    month = (at // wait).astype(int)
    luck = math.sqrt(.3) * g.standard_normal(month.max() + 1)[month] + math.sqrt(.7) * g.standard_normal(n)
    edge = truth * math.sqrt((paid * (1 - paid)).mean() / n)
    if truth:                                                                                # real ones: as slow, but each on its own
        luck = g.standard_normal(n)
    bought = pd.Timestamp("2024-01-01", tz="UTC") + pd.to_timedelta(at, unit="D")
    return pd.DataFrame({"at": bought, "bought": bought, "closed": bought + pd.to_timedelta(wait - at % wait + g.uniform(1, wait, n), unit="D"), "paid": paid, "won": (B.bell(luck) < paid + B.fee(paid) + edge).astype(float)})


@kinds(5)
def questions_judge(g, truth, k):
    d = one_cause(g, 300, truth) if k % 5 == 4 else made_bets(g, 900, truth, k)
    s = askmill.seen(d.assign(gain=d.won - d.paid - B.fee(d.paid)))
    return 1.0 if isinstance(s, str) else tail(s["z"])


def odds_judge(g, truth, k):
    """Always on favourites, which hardly ever lose."""
    q = [.97, .9, .6][k % 3]
    won = g.random(900) < min(q + truth * math.sqrt(q * (1 - q) / 900), 1)
    return tail(oddsmill.seen(pd.DataFrame({"at": np.arange(900) // 3, "gain": (won - q) * 100, "cost": 0.0, "q": q}))["z"])


def fresh_judge(g, truth, k):
    """Looked at after every round, for a year."""
    return 0.0 if fresh.prove(made_bets(g, 900, truth, k), 1)["ok"] else 1.0


def doubter_judge(g, truth, k):
    """The number shown beside every live idea, read every ten days for a year while bets are open."""
    wait, rows = (1, 7, 30)[k % 3] if not truth else 1, []
    for t in range(300):
        for _ in range(3):
            p = g.uniform(.2, .8)
            yes = int(g.random() < min(p + truth * .5 / 30, 1))
            rows.append((t, t + (int(g.integers(1, wait + 1)) if yes else wait), p, yes))
    top = max(proof.proof([(a, b if b <= t else None, p, w if b <= t else None) for a, b, p, w in rows if a <= t]) for t in range(10, 341, 30 if truth else 10))
    return 0.0 if top >= proof.SURE else 1.0


def monthend_judge(g, truth, k):
    """The end of a month against twelve other times of it that overlap."""
    x = np.c_[np.zeros(180), g.standard_t(4, (180, 25)).cumsum(1)]
    made = np.stack([x[:, 5 + s] - x[:, 1 + s] for s in (0, *range(5, 17))], 1)
    d = made[:, 0] - made[:, 1:].mean(1)
    made[:, 0] += truth * d.std() / math.sqrt(180)
    return monthend.straight(made)


@kinds(4)
def paper_judge(g, truth, k):
    """A bot on paper that likes jumpy names, or names of one kind. The last kind likes names that move twice as much with a market that rises."""
    kinds = np.repeat([0, 1], 20)
    r = .0004 + .008 * g.standard_normal((250, 1)) + np.tile(np.r_[np.full(8, .03), np.full(12, .01)], 2) * g.standard_normal((250, 40))
    r[:, 20:] += .0005
    if k % 4 == 3:
        whole = .0008 + .009 * g.standard_normal((250, 1))
        r = .01 * g.standard_normal((250, 40)) + whole * np.r_[np.full(8, 2), np.ones(32)]
    W, own = np.zeros((250, 40)), 20 * (k % 2 if k % 4 < 3 else 0) + (np.arange(8) if k % 3 or k % 4 == 3 else np.arange(20))
    for t in range(0, 250, 10):
        W[t:t + 10, g.choice(own, 3, replace=False)] = 1 / 3
    held = E.daily(W, r)[1]
    r = r + truth * float((held * r).sum(1).std()) / math.sqrt(250) * (held > 0) * 1.05
    return E.names_only(W, r, kinds, 400, k)


def team_judge(g, truth, k):
    """Teams of bots that choose from a list we made with hindsight."""
    names, T = [f"N{i}" for i in range(40)], 1600
    r = .01 * g.standard_normal((T, 1)) + .01 * g.standard_normal((T, 40))
    r[:, :10] += .0004
    specs, skill = [], np.zeros((T, 40))
    for _ in range(12):
        W = np.zeros((T, 40))
        for t in range(0, T, 21):
            W[t:t + 21, g.choice(10, 3, replace=False)] = 1 / 3
        specs.append({"pool": "picked", "top": 3, "W": W})
    if truth:                                                                                # three good ones among nine blind ones
        for s in specs[:3]:
            skill = np.maximum(skill, np.vstack([np.zeros((1, 40)), s["W"][:-1]]) > 0)
        r += .0015 * skill
    m = market.Market(pd.DataFrame(100 * np.cumprod(1 + r, 0), pd.bdate_range("2010-01-01", periods=T), names), "x", "2090-01-01")
    old, pool = team.weights, market.LISTS.get("picked")
    team.weights, market.LISTS["picked"] = lambda s, m: s["W"], names[:10]
    try:
        _, a, _, ahead = team.walk(specs, m, whole=True)
    finally:
        team.weights = old
        market.LISTS.pop("picked") if pool is None else market.LISTS.update(picked=pool)
    x = ahead[a:]
    return tail(float(x.mean() / x.std() * math.sqrt(len(x)))) if x.std() > 0 else 1.0


# ---- the trials of 2027, by their own code

def monthend_trial(g, truth, k):
    x = 100 * (.023 * g.standard_t(4, 60) / math.sqrt(2) + truth * .023 / math.sqrt(60))
    return 0.0 if monthend_live.told([{"ahead": float(v)} for v in x])["says"] == "still there" else 1.0



def world_trial(g, truth, k):
    """Sixty months of the end of the month in five places, with wild and calm times, read as the trial reads them: at any time by the doubter's money and once at the end."""
    e, h = .3 * g.standard_normal(60), np.zeros(60)
    for t in range(1, 60):
        h[t] = .8 * h[t - 1] + e[t]
    x = 1.25 * np.exp(h / 2) * g.standard_t(5, 60) / math.sqrt(5 / 3)
    x += truth * x.std() / math.sqrt(60)
    return 0.0 if monthend_world.told([{"ahead": float(v)} for v in x])["says"] == "still there" else 1.0


def films_trial(g, truth, k):
    n = films_live.ENOUGH
    paid = g.uniform(.3, .7, (n, 3))
    fee, coin = B.fee(paid), g.random((n, 1))
    won = (coin < paid + fee + truth * .47 / math.sqrt(n)).astype(float)                      # the steps of one film share its score
    f = pd.DataFrame({"gain": (won - paid - fee).mean(1), "worse": (won - paid - 2 * fee - .01).mean(1)})
    return 0.0 if films_live.verdict(f)["ok"] else 1.0


def words_trial(g, truth, k):
    """All three readings, with questions of one speech that hang together."""
    book, done = {"readings": []}, []
    for s in range(words_2027.READ[-1]):
        n = int(g.integers(4, 14))
        mood = .8 * g.standard_normal()
        price = np.clip(g.beta(1.2, 1.6, n), .03, .97)
        memory = np.clip(price + .2 * g.standard_normal(n), .02, .98)
        logit = np.log(price / (1 - price)) + mood * math.sqrt(1) * .5 + truth * .235 * (memory - price)
        won = g.random(n) < 1 / (1 + np.exp(-logit))
        done.append([{"event": f"E{s}", "day": f"D{s // 2}", "ticker": f"KXEARN{s}-{j}" if s % 3 else f"KXSAY{s}-{j}", "memory": float(memory[j]), "price": float(price[j]), "seen": float(price[j]), "won": float(won[j]), "bets": {}} for j in range(n)])
    keep = words_2027.finished
    words_2027.finished = lambda b: done
    try:
        words_2027.read(book, pd.Timestamp("2027-06-01", tz="UTC"))
    finally:
        words_2027.finished = keep
    return 0.0 if book.get("yes") else 1.0


# name, function, promised share of blind ideas passed, worlds, what depends on it
JUDGES = [
    ("The search for bots", search_judge, .05, 800, "every stock bot. Real prices"),
    ("When to hold a fund", days_judge, .01, 3000, "fund mill, Kalshi signals, month ends, Fed days"),
    ("The end of the month", monthend_judge, .01, 3000, "month ends at home and abroad"),
    ("Seasons and weather", seasons_judge, .01, 1500, "crops, gas, storms"),
    ("Which funds to hold", funds_judge, .01, 3000, "fund picks, 49 industries"),
    ("Formulas for companies", formulas_judge, .01, 3000, "the mill, ranked ideas"),
    ("After an event", events_judge, .01, 2000, "insiders, dividends, buybacks"),
    ("Betting ideas, before 2027", bets_judge, .01, 2500, "all older betting tests"),
    ("New betting ideas", fresh_judge, .02, 2500, "every betting idea from 2027 on"),
    ("Kinds of question", questions_judge, .01, 3000, "question mill, games"),
    ("Bookmakers' odds", odds_judge, .01, 3000, "odds mill"),
    ("Not luck any more", doubter_judge, .01, 1000, "every live bet"),
    ("Bots on paper", paper_judge, .01, 1000, "the paper exam"),
    ("Teams of bots", team_judge, .01, 200, "the team"),
    ("2027: end of the month", monthend_trial, .07, 3000, "reads after 60 trades, or earlier"),
    ("2027: five places", world_trial, .07, 3000, "reads after 60 months, or earlier"),
    ("2027: films", films_trial, .05, 3000, "reads after 100 films"),
    ("2027: words", words_trial, .01, 1000, "reads three times"),
]


def more_than_luck(k, n, p):
    """Chance of k or more out of n if each comes with chance p."""
    if k <= n * p:
        return 1.0
    logs = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p) for i in range(k, n + 1)]
    return min(1.0, sum(math.exp(x) for x in logs))


def ask(job):
    judge, name, truth, k = job
    return judge(np.random.default_rng([zlib.crc32(name.encode()), int(truth > 0), k]), truth, k)


def trial(name, judge, said, worlds, uses, small=1, each=map):
    n, m = max(worlds // small, 20), max(min(worlds, 300) // small, 20)
    through, found = ([p <= said for p in each(ask, [(judge, name, truth, k) for k in range(many)])] for truth, many in ((0, n), (STRONG, m)))
    blind, real, many = sum(through), sum(found), getattr(judge, "kinds", 1)
    apart = [(sum(x), len(x)) for x in (through[i::many] for i in range(many)) if x]
    bent = any(a / b > TWICE * said and more_than_luck(a, b, said) < RARE for a, b in [(blind, n), *apart])
    return {"name": name, "uses": uses, "said": said, "blind": n, "through": int(blind), "worst": round(max(a / b for a, b in apart), 4), "real": m, "found": int(real), "mark": "crooked" if bent else "asleep" if real / m < HALF else "straight"}


def main(want=""):
    global PRICES
    if os.environ.get("ALPACA_KEY_ID"):
        PRICES = market.alpaca().research()
    out = []
    with ProcessPoolExecutor() as pool:                                                       # started after the prices are in, so that every worker has them
        for j in JUDGES:
            if want.lower() not in j[0].lower() or (j[1] is search_judge and PRICES is None):
                continue
            began = time.time()
            x = trial(*j, each=lambda f, jobs: pool.map(f, jobs, chunksize=5))
            out.append(x)
            print(f"{x['mark']:9}{x['name']:28} blind {x['through']}/{x['blind']} = {x['through'] / x['blind']:.1%} (said {x['said']:.0%})   worst kind {x['worst']:.1%}   real {x['found']}/{x['real']} = {x['found'] / x['real']:.0%}   {time.time() - began:.0f}s", flush=True)
    if not want:
        (ROOT / "site" / "referee.json").write_text(json.dumps({"at": now(), "judges": out}, separators=(",", ":")), encoding="utf-8")
    print("::notice::REFEREE " + " | ".join(f"{x['name']}: {x['through']}/{x['blind']} said {x['said']}, found {x['found']}/{x['real']}, {x['mark']}" for x in out))


def alarm():
    bad = [x for x in json.loads((ROOT / "site" / "referee.json").read_text(encoding="utf-8"))["judges"] if x["mark"] != "straight"]
    if bad:
        raise SystemExit("::error::The referee: " + ", ".join(f"{x['name']} is {x['mark']}" for x in bad))


if __name__ == "__main__":
    alarm() if sys.argv[1:] == ["alarm"] else main(" ".join(sys.argv[1:]))
