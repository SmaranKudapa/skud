"""Which facts from outside would tell better whether a word is said on a company's call? Transcripts of old calls only: no price, no answer of Kalshi's.

Written down on 31 December 2026, about 11:06 UTC, before any of it was run. It decides one thing only: whether words_old.py (a follower beside words_2027.py) is worth building, and with which fact.

Data          kurry/sp500_earnings_transcripts on Hugging Face (MIT by its card, where it was collected isn't said), 685 companies, to May 2025. Only counts are kept, never text.
Words         What Kalshi asked about, by company, from the word list published with arXiv 2611.41813 (MIT). A word listed for more than three companies counts as asked of every Kalshi company in the set. "(3+ times)" needs that many.
              These words were chosen in 2025 and 2026, so many were not yet a topic: the numbers say which fact helps, not how good a forecast of today's questions is.
Said          As Kalshi counts: by the company or the operator, plural and possessive included. Who speaks before the first question belongs to the company, everybody else is an analyst.
Known before  The four things of saidbefore.py without the price (own, last, others, talker), where this speaker's memory holds only the last H calls. H = 4 is the question asked of us. H = 1 and 2 are what Kalshi's own answers give for most companies now, H = 0 a word never asked before.
Added, each   old       said or not on the calls 7 to 14 quarters before (as old as the set will be in 2027), and how often. In time always. Can be had free by a program.
alone         peers     said by other companies of the same industry on calls of the last 45 days. In time, but free only where Kalshi asked them too
              turn      for this word over all companies: said this season minus said by the same companies the season before. Same limits
              analysts  asked about by analysts on other companies' calls of the last 45 days, and by this company's analysts last time. No free current source: only to know what it would be worth
              count     how often it was said last time, not only whether. No free current source either
              year      said on the call a year before (H = 4 only)
              release   the word stands in what the company filed (8-K with its exhibits) on the day of the call or the day before. Calls from 2024 on only. Comes hours or minutes before the call
              between   the word stands in what it filed after its last call and at least two days before this one. The same calls
Judged        A logistic curve (saidbefore.curve) learned on calls before 1 July 2023, asked on those from then to May 2025. For release and between: learned on 2024, asked on 2025. Log loss, lower is better. The gain's standard error is taken by company and by week, the larger one counts.
Clearly helps The fact can be had free, with permission and in time, and it takes at least 0.005 off the log loss at H = 1 and at H = 2 with 3 standard errors, also among the questions that were open before (chance 15 to 85%).

    python -m lab.callfacts count <transcripts> <words> <sectors> <out>
    python -m lab.callfacts count8k <filings> <out>
    python -m lab.callfacts judge <out>
"""
import json
import re
import sys

import numpy as np
import pandas as pd

from .saidbefore import curve, logit

TIMES = re.compile(r"\((\d+)\+ times\)")
FROM, SPLIT, SEASON, OLD = pd.Timestamp("2019-01-01"), pd.Timestamp("2023-07-01"), 45, (7, 14)
SAME = {"americanexpress": "AXP", "jpmorganchase": "JPM", "alphabet": "GOOGL", "homedepot": "HD", "gevernova": "GEV", "geaerospace": "GE", "exxonmobil": "XOM", "ibm": "IBM", "aeroviroment": "AVAV", "dominospizza": "DPZ", "electronicarts": "EA", "cocacola": "KO", "boeing": "BA", "merck": "MRK", "elililly": "LLY",
        "kroger": "KR", "waltdisney": "DIS", "proctergamble": "PG", "goldmansachs": "GS", "progressive": "PGR", "wendys": "WEN", "tjx": "TJX", "deere": "DE", "linde": "LIN", "arm": "ARM", "kla": "KLAC", "charlesschwab": "SCHW", "ebay": "EBAY", "microstrategy": "MSTR", "paramountskydance": "PARA", "jmsmucker": "SJM",
        "carnivalplc": "CCL", "levistrauss": "LEVI", "macys": "M", "lowes": "LOW", "moodys": "MCO", "mcdonalds": "MCD", "tmobile": "TMUS", "philipmorrisinternational": "PM", "wellsfargo": "WFC", "mastercard": "MA", "visa": "V", "target": "TGT", "abbvie": "ABBV", "fordmotor": "F", "americanairlines": "AAL", "alaskaair": "ALK", "advanceautoparts": "AAP", "cisco": "CSCO", "lululemon": "LULU"}


def bare(name):
    x = re.sub(r"^the ", "", re.sub(r"[^a-z0-9 ]", "", name.lower().replace(".com", ""))).split()
    while len(x) > 1 and x[-1] in {"incorporated", "corporation", "company", "holdings", "group", "limited", "inc", "corp", "plc", "ltd", "nv", "sa", "co", "industries"}:
        x.pop()
    return "".join(x)


def forms(a):
    a = re.escape(a.lower().replace("’", "'"))
    y = rf"|{a[:-1]}ies" if re.search(r"[^aeiou]y$", a) else ""
    return rf"(?:{a}(?:'s|s'|s|es)?{y})"


class Word:
    """A word as Kalshi asks for it: 'Data Center / Datacenter (3+ times)'."""

    def __init__(self, title):
        self.title, m = title, TIMES.search(title)
        self.need = int(m[1]) if m else 1
        parts = [x.strip() for x in TIMES.sub("", title).split("/") if x.strip()]
        self.low = [x.lower().replace("’", "'") for x in parts]
        self.short = [x[:-1] if len(x) > 3 else x for x in self.low]
        self.rx = re.compile(rf"(?:{'|'.join(map(forms, parts))})(?![a-z0-9])")

    def count(self, text):
        """Every place where one of its forms stands as a word of its own. Looks for the bare letters first, which is five times faster than a pattern over the whole text."""
        at = set()
        for x in set(self.short):
            i = text.find(x)
            while i >= 0:
                if not (i and text[i - 1].isalnum()) and self.rx.match(text, i):
                    at.add(i)
                i = text.find(x, i + 1)
        return len(at)


def sides(turns):
    """What the company said and what others asked."""
    turns = [((x["speaker"] or ""), (x["text"] or "").lower().replace("’", "'")) for x in turns or []]
    first = next((i for i, (who, t) in enumerate(turns) if who == "Operator" and i > 1 and "question" in t), len(turns))
    firm = {who for who, _ in turns[:first + 1]} | {"Operator"}
    return "\n".join(t for who, t in turns if who in firm), "\n".join(t for who, t in turns if who not in firm)


def listed(path, names):
    """{symbol: titles} and the titles asked of many. names: {symbol: company name in the set}"""
    d = pd.read_csv(path)
    by = {bare(n): s for s, n in names.items() if isinstance(n, str)} | {k: v for k, v in SAME.items() if v}
    asked, wide, lost = {}, [], set()
    for x in d.itertuples():
        if not isinstance(x.listed_by, str):
            continue
        firms = x.listed_by.replace(" +more", "").split("; ")
        if "+more" in x.listed_by:
            wide.append(x.title)
        for f in firms:
            s = by.get(bare(f))
            (asked.setdefault(s, set()).add(x.title) if s else lost.add(f))
    return asked, wide, lost


def count(transcripts, words, sectors, out):
    import pyarrow.parquet as pq
    f = pq.ParquetFile(transcripts)
    names = f.read(columns=["symbol", "company_name"]).to_pandas().drop_duplicates("symbol").set_index("symbol").company_name.to_dict()
    asked, wide, lost = listed(words, names)
    titles = sorted({w for v in asked.values() for w in v} | set(wide))
    W = {w: Word(w) for w in titles}
    several = [w for w in titles if w in set(wide) or sum(w in v for v in asked.values()) > 1]                                    # these are counted at every company, so that others can be compared
    print("companies", len(asked), "not in the set", len(lost), "words", len(titles), "at several", len(several), flush=True)
    rows, calls = [], []
    for b in f.iter_batches(batch_size=50, columns=["symbol", "date", "structured_content"]):
        for i in range(b.num_rows):
            s, day = b.column(0)[i].as_py(), b.column(1)[i].as_py()
            if pd.Timestamp(day) < FROM:
                continue
            own, other = sides(b.column(2)[i].as_py())
            if len(own) < 5000:
                continue
            c = len(calls)
            calls.append((s, day, len(own), len(other)))
            both = own + "\n" + other
            for w in set(several) | asked.get(s, set()):
                if not any(x in both for x in W[w].short):
                    continue
                n, a = W[w].count(own), W[w].count(other)
                if n or a:
                    rows.append((c, w, n, a))
    sec = pd.read_csv(sectors).set_index("Symbol")["GICS Sub-Industry"].to_dict()
    big = pd.read_csv(sectors).set_index("Symbol")["GICS Sector"].to_dict()
    pd.DataFrame(rows, columns=["call", "word", "own", "other"]).to_parquet(f"{out}/hits.parquet")
    pd.DataFrame(calls, columns=["symbol", "date", "long", "asks"]).assign(industry=lambda d: d.symbol.map(sec), sector=lambda d: d.symbol.map(big)).to_parquet(f"{out}/calls.parquet")
    json.dump({"asked": {k: sorted(v) for k, v in asked.items()}, "wide": wide, "several": several}, open(f"{out}/words.json", "w"))
    print(len(calls), "calls", len(rows), "hits")


def count8k(filings, out):
    """Per filing day and company, which words of that company stand in it."""
    j = json.load(open(f"{out}/words.json"))
    W, d, rows = {}, pd.read_parquet(filings), []
    d = d[d.ticker.isin(j["asked"])]
    for (s, day), g in d.groupby(["ticker", "date"]):
        t = "\n".join(g.text.fillna("")).lower().replace("’", "'")
        rows.append((s, day, len(t), [w for w in set(j["asked"][s]) | set(j["wide"]) if W.setdefault(w, Word(w)).count(t)]))
    pd.DataFrame(rows, columns=["symbol", "date", "long", "words"]).to_parquet(f"{out}/filed.parquet")
    print(len(rows), "filing days")


# ---- the judgement

def rate(yes, n, k):
    return logit((yes + k / 2) / (n + k))


def table(out):
    j = json.load(open(f"{out}/words.json"))
    c = pd.read_parquet(f"{out}/calls.parquet")
    c["day"] = pd.to_datetime(c.date).dt.normalize()
    c["call"] = c.index
    c = c.sort_values(["symbol", "day"]).drop_duplicates(["symbol", "day"]).reset_index(drop=True)
    place = {k: i for i, k in enumerate(c.call)}
    several, day = {w: k for k, w in enumerate(j["several"])}, c.day.to_numpy().astype("datetime64[D]").astype(int)
    need = {w: Word(w).need for w in set(j["several"]) | {w for v in j["asked"].values() for w in v}}
    h = pd.read_parquet(f"{out}/hits.parquet")
    h = h[h.call.isin(place)].assign(call=lambda d: d.call.map(place))
    S, A = np.zeros((len(c), len(several)), bool), np.zeros((len(c), len(several)), bool)
    x = h[h.word.isin(several)]
    k = x.word.map(several).to_numpy()
    S[x.call, k], A[x.call, k] = x.own.to_numpy() >= x.word.map(need).to_numpy(), x.other.to_numpy() > 0
    N = {(a, b): (n, m) for a, b, n, m in h.itertuples(index=False)}
    filed = pd.read_parquet(f"{out}/filed.parquet")
    filed = {s: [(int(np.datetime64(d, "D").astype(int)), set(w), n) for d, w, n in zip(g.date, g.words, g.long)] for s, g in filed.groupby("symbol")}
    firms = c.symbol.to_numpy()
    kalshi = np.isin(firms, list(j["asked"]))
    before = np.full(len(c), -1)
    before[1:][firms[1:] == firms[:-1]] = np.arange(len(c) - 1)[firms[1:] == firms[:-1]]
    rows = []
    for s, ix in c.groupby("symbol").indices.items():
        if s not in j["asked"]:
            continue
        ix, words = np.sort(ix), sorted(set(j["asked"][s]) | set(j["wide"]))
        for n, i in enumerate(ix):
            if n < OLD[1]:
                continue
            near = (day < day[i] - 2) & (day >= day[i] - SEASON) & (firms != s)
            two = (day < day[i] - 2) & (day >= day[i] - 60) & (firms != s) & kalshi
            peer = near & (c.industry == c.industry[i]).to_numpy() if isinstance(c.industry[i], str) else near & False
            if peer.sum() < 3 and isinstance(c.sector[i], str):
                peer = near & (c.sector == c.sector[i]).to_numpy()
            pair = near & (before >= 0)
            hist, older = ix[max(0, n - 4):n], ix[n - OLD[1]:n - OLD[0] + 1]
            f = filed.get(s, [])
            at = [q for q in f if day[i] - 1 <= q[0] <= day[i]]
            mid = [q for q in f if day[ix[n - 1]] < q[0] <= day[i] - 2]
            nh = [np.mean([N.get((p, w), (0, 0))[0] >= need[w] for w in words]) for p in hist]
            for w in words:
                say = lambda p: float(N.get((p, w), (0, 0))[0] >= need[w])
                q = several.get(w)
                mine = [say(p) for p in hist]
                r = {"call": i, "symbol": s, "day": day[i], "word": w, "one": q is None, "y": say(i), "m": mine, "talk": nh[::-1], "old": rate(sum(say(p) for p in older), len(older), 2), "much": np.mean([np.log1p(N.get((p, w), (0, 0))[0]) for p in older]),
                     "count": np.log1p(N.get((ix[n - 1], w), (0, 0))[0]), "year": 2 * mine[0] - 1, "asklast": float(N.get((ix[n - 1], w), (0, 0))[1] > 0)}
                o = S[two, q] if q is not None else np.zeros(0)
                p = S[peer, q] if q is not None else np.zeros(0)
                r["others"], r["peers"], r["npeers"] = rate(o.sum(), len(o), 4), rate(p.sum(), len(p), 4), len(p)
                r["turn"] = float(S[pair, q].mean() - S[before[pair], q].mean()) if q is not None and pair.sum() >= 20 else 0.0
                r["analysts"] = float(A[near, q].mean()) if q is not None and near.sum() else 0.0
                r["has"], r["release"] = bool(at) and sum(q[2] for q in at) > 5000, float(any(w in q[1] for q in at))
                r["between"], r["mid"] = float(any(w in q[1] for q in mid)), bool(mid)
                rows.append(r)
    return pd.DataFrame(rows)


def memory(d, H):
    own = [x[4 - H:] if H else [] for x in d.m]
    talk = [np.mean(x[:H]) if H else None for x in d.talk]
    return np.column_stack([[rate(sum(x), len(x), 2) for x in own], [2 * x[-1] - 1 if len(x) else 0 for x in own], d.others, [logit((t * 14 * H + 5) / (14 * H + 10)) if H else 0 for t in talk]])


def loss(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def error(g, d):
    out = []
    for k in (d.symbol, d.day // 7):
        s = pd.Series(g - g.mean()).groupby(k.to_numpy()).sum()
        out.append(float((s ** 2).sum() ** .5 / len(g)))
    return max(out)


FACTS = {"old": ["old", "much"], "peers": ["peers"], "turn": ["turn"], "analysts": ["analysts", "asklast"], "count": ["count"], "year": ["year"]}


def compare(d, learn, ask, facts, label):
    for H in (0, 1, 2, 4):
        X, y = memory(d, H), d.y.to_numpy()
        fit = lambda Z: (lambda w: 1 / (1 + np.exp(-(w[0] + Z @ w[1:]))))(curve(Z[learn], y[learn]))
        base = fit(X)[ask]
        lb, q = loss(base, y[ask]), d[ask]
        mid = (base > .15) & (base < .85)
        print(f"{label} H={H}: {ask.sum()} questions, {q.call.nunique()} calls, yes {y[ask].mean():.3f}, log loss {lb.mean():.4f}, open ones {mid.mean():.2f} of them at {lb[mid].mean():.4f}")
        for k, cols in facts.items():
            p = fit(np.column_stack([X, d[cols].to_numpy(float)]))[ask]
            g = lb - loss(p, y[ask])
            e, em = error(g, q), error(g[mid], q[mid])
            print(f"   + {k:9s} {g.mean():+.4f} ({g.mean() / e:+.1f} se)   open {g[mid].mean():+.4f} ({g[mid].mean() / em:+.1f} se)")


def judge(out):
    d = table(out)
    d.to_pickle(f"{out}/table.pkl")
    day = pd.to_datetime(d.day, unit="D")
    compare(d, (day < SPLIT).to_numpy(), (day >= SPLIT).to_numpy(), FACTS, "all calls")
    e = d[(day >= "2024-01-10") & d.has].reset_index(drop=True)
    day = pd.to_datetime(e.day, unit="D")
    compare(e, (day < "2025-01-01").to_numpy(), (day >= "2025-01-01").to_numpy(), {"release": ["release"], "between": ["between"], "old": ["old", "much"]}, "with filings")


if __name__ == "__main__":
    {"count": count, "count8k": count8k, "judge": judge}[sys.argv[1]](*sys.argv[2:])
