"""What is used up? Which data our experiments have looked at, how often hidden time was opened, and what is still untouched. Standard library only.

Written on 31 December 2026. lab/ledger.json holds one line for every idea tested by hand, entered by hand. The lines of the mills are counted from data/*mill.json (or from the data branch, if they aren't here).

Why     Years that nobody has looked at are the scarcest thing here. Whoever writes the ninth idea of a kind has read how the first eight did on the hidden years, so he leans towards what worked there. His test is then no
        longer new, even if every rule is fixed beforehand.
Wear    Simulated for ideas about as alike as ours: day ideas on funds 0 to 0.6 (measured on made-up prices with the real calendar), the bots' strategies about 0.4, the century rules 0.5 and more (from how little their hidden scores
        differ). A worthless idea that leans on the best of 8 earlier ones (0.6 alike) passes a 5% bar in 14% of cases, on the best of 16 in 18%. Alike 0.8: 19% and 26%. An idea thought of blind still passes in 5%, but nobody can prove he was blind.
Rule    for tests written from now on, never for old ones:
        1. The bar in hidden time is divided by 1 + half the number of related ideas (same kind, same data, same years) that opened it before. Eight: 5% becomes 1%. In the simulation this keeps a leaning idea at 5% or less
           up to 0.6 alike and at 6.6% or less at 0.8. Bars of 10, 2 and 1% behave the same.
        2. An idea that holds much the same thing on the same days as one already opened there has no hidden time left. If the first one scored 2.2 and they are 0.6 alike, a worthless second one passes 5% in a third of cases.
           That is a description. Proof needs time to come, or years, funds or countries nobody used.

python -m lab.ledger SPY TLT 2023-2026            what has seen it, and how often?
python -m lab.ledger kalshi/words 2025-07..2026-12
python -m lab.ledger check lab/new.py             warns if its docstring claims hidden or untouched time that related ideas have opened. Reads only the text
python -m lab.ledger free                         sets worth using next, with what has touched them so far
python -m lab.ledger missing                      experiments without a line
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "lab" / "ledger.json"
STAGES = ("known", "opened", "planned")
SECTORS = "XLE XLF XLK XLV XLP XLU XLY XLI XLB"                                                   # as in pickmill.py, which can't be read without pandas
GROUPS = {"sectors": SECTORS, "industries": SECTORS + " SMH XBI XHB XRT KRE IYT GDX VNQ", "countries": "EWJ EWG EWU EWH EWY EWA EWZ FXI EWC EWP EWQ EWI EWL EWW EWT", "kinds": "SPY IWM EFA EEM TLT IEF LQD HYG GLD SLV USO DBA VNQ"}
ODDS = {"nfl", "nba", "mlb", "nhl", "us"}
MILLS = {                                                                                         # file: (lab, kind, what a line looks at, the three steps)
    "mill": ("stocks", "formulas for single companies", lambda x: ["shares/us1000"], (("2017-01", "2020-12"), ("2021-01", "2022-12"), ("2023-01", "2026-12"))),
    "fundmill": ("stocks", "when to hold a fund", lambda x: x["funds"].upper().split("+"), (("2003-01", "2012-12"), ("2013-01", "2022-12"), ("2023-01", "2026-12"))),
    "pickmill": ("stocks", "which funds to hold", lambda x: GROUPS[x["funds"]].split(), (("2003-01", "2012-12"), ("2013-01", "2022-12"), ("2023-01", "2026-12"))),
    "centurymill": ("stocks", "strength among industries", lambda x: ["industries49"], (("1928-01", "1967-12"), ("1968-01", "1999-12"), ("2000-01", "2026-12"))),
    "signalmill": ("stocks", "funds that follow Kalshi", lambda x: x["funds"].upper().split("+"), (("2022-01", "2024-06"), ("2024-07", "2025-06"), ("2025-07", "2026-01"))),
    "askmill": ("bets", "habits of the crowd", lambda x: ["kalshi"], (("2021-07", "2024-12"), ("2025-01", "2025-06"), ("2025-07", "2026-01"))),
    "gamemill": ("bets", "games", lambda x: ["kalshi/sport"], (("2021-07", "2025-08"), ("2025-09", "2025-11"), ("2025-11", "2026-01"))),
    "oddsmill": ("bets", "games", lambda x: ["bookmakers/" + ("soccer" if "soccer" in x["rule"] else "tennis" if "tennis" in x["rule"] else "us" if ODDS & set(re.findall(r"[a-z]+", x["rule"])) else "games")],
                 (("2001-01", "2013-06"), ("2013-07", "2019-06"), ("2019-07", "2026-12")))}


def book(path=BOOK):
    """The lines written by hand, one row for every stretch of time an idea looked at."""
    got = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for e in got["entries"]:
        for look in e["looks"]:
            first, last, stage = look[:3]
            if stage not in STAGES or not first <= last or not re.fullmatch(r"\d{4}-\d\d \d{4}-\d\d", f"{first} {last}"):
                raise ValueError(f"{e['id']}: a stretch is [from, to, one of {STAGES}], months like 2023-01")
            rows.append({"id": e["id"], "lab": e["lab"], "kind": e["kind"], "data": look[3] if len(look) > 3 else e["data"], "from": first, "to": last, "stage": stage, "n": e.get("n", 1), "note": e.get("note", ""), "same": e.get("same_days_as", [])})
    return got, rows


def stored(name, root=ROOT):
    """A result file, from this copy or from the data branch. None if it is in neither."""
    f = root / "data" / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    r = subprocess.run(["git", "-C", str(root), "show", f"origin/data:data/{name}.json"], capture_output=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def mills(read=stored):
    """(rows, files that couldn't be read). Lines with the same mill, data and step are counted together."""
    count, gone = {}, []
    for f, (lab, kind, data, steps) in MILLS.items():
        lines = read(f)
        if lines is None:
            gone.append(f)
            continue
        for x in lines:
            for step, (key, (a, b)) in enumerate(zip(("first", "exam", "hidden"), steps)):
                got = x.get(key)
                if got is None or key == "exam" and (got or {}).get("why"):                       # "why": it had too few cases, so nothing was judged
                    continue
                k = (f, lab, kind, tuple(data(x)), a, b, "opened" if step == 2 or f == "signalmill" and b > "2023" else "known")
                count[k] = count.get(k, 0) + 1
    note = {"signalmill": "2023 to June 2025 are closed for other stock ideas, not for this mill"}
    return [{"id": f, "lab": lab, "kind": kind, "data": list(d), "from": a, "to": b, "stage": s, "n": n, "note": note.get(f, ""), "same": []} for (f, lab, kind, d, a, b, s), n in count.items()], gone


def alike(a, b):
    """The same data, or one a part of the other: kalshi/words is a part of kalshi, SPY/minutes is not the same as SPY."""
    a, b = a.lower(), b.lower()
    if a.endswith("/minutes") or b.endswith("/minutes"):
        return a == b
    if "all-funds" in (a, b):
        other = b if a == "all-funds" else a
        return other == "all-funds" or re.fullmatch(r"[a-z]{2,4}", other) is not None             # funds traded on an exchange have up to four letters, mutual funds five
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def seen(rows, data, first="0000-00", last="9999-99"):
    """Every look at any of `data` that touches the time from `first` to `last`."""
    return [r for r in rows if r["from"] <= last and r["to"] >= first and any(alike(x, y) for x in r["data"] for y in data)]


def related(rows, data, kind, first, last, but=()):
    """How many ideas of one kind opened this data in this time before."""
    ideas = {}
    for r in seen(rows, data, first, last):
        if r["stage"] == "opened" and r["kind"] == kind and r["id"] not in but:
            ideas[r["id"]] = ideas.get(r["id"], 0) + r["n"] if r["id"] in MILLS else max(ideas.get(r["id"], 0), r["n"])
    return ideas


def bar(looks, usual=.05):
    """The strictest chance of luck to ask for in hidden time that `looks` related ideas have opened."""
    return usual / (1 + looks / 2)


def when(word):
    """2023, 2023-2026, 2025-07 or 2025-07..2026-01, as (first month, last month)."""
    m = re.fullmatch(r"(\d{4})(?:-(\d{4}))?", word)
    if m:
        a, b = f"{m[1]}-01", f"{m[2] or m[1]}-12"
    else:
        m = re.fullmatch(r"(\d{4}-(?:0[1-9]|1[0-2]))(?:\.\.(\d{4}-(?:0[1-9]|1[0-2])))?", word)
        if not m:
            return None
        a, b = m[1], m[2] or m[1]
    if a > b:
        raise ValueError(f"{word}: ends before it begins")
    return a, b


def said(rows, data, first, last):
    got = sorted(seen(rows, data, first, last), key=lambda r: (STAGES.index(r["stage"]), r["kind"], r["from"]))
    out = [f"{' '.join(data)}, {first} to {last}"]
    names = {"known": "Known years: for sorting ideas, proves nothing", "opened": "Hidden or fresh time, opened", "planned": "Planned, not read yet"}
    for stage in ("opened", "known", "planned"):
        part = [r for r in got if r["stage"] == stage]
        if not part:
            continue
        out.append(f"\n{names[stage]}: {sum(r['n'] for r in part):,} looks")
        for kind in dict.fromkeys(r["kind"] for r in part):
            mine, tally = [r for r in part if r["kind"] == kind], {}
            for r in mine:
                t = tally.setdefault(r["id"], [0, r["from"], r["to"]])
                t[0], t[1], t[2] = t[0] + r["n"], min(t[1], r["from"]), max(t[2], r["to"])
            n = sum(related(rows, data, kind, first, last).values())
            out.append(f"  {kind}" + (f": {n} opened it, so the next of this kind needs {bar(n):.1%} where 5% was enough" if stage == "opened" else ""))
            out += [f"    {i}{f' x{n:,}' if n > 1 else ''}  {a} to {b}" for i, (n, a, b) in tally.items()]
    if not any(r["stage"] == "opened" for r in got):
        out.append("\nNobody here has opened any of it." if got else "\nNo experiment of ours has touched it. Studies by others may have.")
    return "\n".join(out)


CLAIM = re.compile(r"nobody (?:here )?(?:has |had )?(?:ever )?(?:looked|touched|used)|(?:not|never) (?:been )?(?:used|touched|looked at|opened)|untouched|new to us|no test (?:of ours|here)|hidden (?:years|months)|\bproof\b", re.I)


def check(text, idea, rows, entry=None):
    """Warnings for one experiment's docstring. Only what was opened by OTHER ideas counts."""
    out, names = [], {x for r in rows for x in r["data"]}
    if entry:
        data, kinds = entry["data"], [entry["kind"]]
    else:
        out.append(f"{idea} has no line in lab/ledger.json yet. What follows is guessed from its text")
        data = [x for x in names if re.fullmatch(r"[A-Z0-9]{3,5}", x) and re.search(rf"\b{x}\b", text)]
        if re.search(r"kalshi|bets\.py|fresh\.py", text, re.I) and not data:
            words = set(re.findall(r"[a-z]+", text.lower()))
            data = [x for x in names if x.startswith("kalshi/") and set(re.findall(r"[a-z]+", x.split("/")[-1])) & words] or ["kalshi"]
        kinds = list(dict.fromkeys(r["kind"] for r in rows if r["id"] != idea and re.search(rf"\b{re.escape(r['id'])}\.py", text)))
    if not data:
        return [*out, "No data known to the ledger is named in it. Add the line by hand"]
    bets = any(x.startswith(("kalshi", "polymarket")) for x in data)
    lines = [x for x in text.splitlines() if CLAIM.search(x)]
    spans = [(max(a, b), c) for x in lines for a, b, c in _years(x, bets)] or [("2025-07" if bets else "2023-01", "9999-99")]
    for first, last in dict.fromkeys(spans):
        till = "now" if last == "9999-99" else last
        for kind in kinds:
            ideas = related(rows, data, kind, first, last, but=(idea,))
            n = sum(ideas.values())
            if n:
                out.append(f"{first} to {till}: opened by {n} of the same kind ({kind}): {', '.join(ideas)}. A bar of 5% there must be {bar(n):.1%}")
        other = {r["id"] for r in seen(rows, data, first, last) if r["stage"] == "opened" and r["kind"] not in kinds and r["id"] != idea}
        if other:
            out.append(f"{first} to {till}: also opened by ideas of other kinds: {', '.join(sorted(other))}. If one of them gave the idea, count it too")
    for x in (entry or {}).get("same_days_as", []):
        if any(r["id"] == x and r["stage"] == "opened" for r in rows):
            out.append(f"It holds much the same thing on the same days as {x}, whose hidden time was opened. There it can prove nothing")
    for x in lines:
        if re.search(r"nobody|never|not been|untouched|new to us|no test", x, re.I):
            for a, b, c in _years(x, bets, only=True):
                hit = {r["id"] for r in seen(rows, data, a, c) if r["stage"] != "planned" and r["id"] != idea}
                if hit:
                    out.append(f"It says nobody looked, but {a} to {'now' if c == '9999-99' else c} was seen by {', '.join(sorted(hit)[:8])}{' and more' if len(hit) > 8 else ''}")
    return list(dict.fromkeys(out))


def _years(line, bets, only=False):
    """(first, lowest first that counts as hidden, last) for the years a line names."""
    low = "0000-00" if only else "2025-07" if bets else "2023-01"
    got = [(f"{a}-01", low, f"{b}-12") for a, b in re.findall(r"\b((?:19|20)\d\d) (?:to|until|and) (?:[A-Z][a-z]+ )?((?:19|20)\d\d)\b", line)]
    got += [(f"{a}-01", low, "9999-99") for a in re.findall(r"\b((?:19|20)\d\d) on\b", line)]
    return [(a, b, c) for a, b, c in got if a <= c and b <= c]


def missing(got, read=stored, root=ROOT):
    """Experiments without a line, and lines that don't say that hidden time was opened although the results do."""
    have = {e["id"]: e for e in got["entries"]}
    fam = json.loads((root / "lab" / "families.json").read_text(encoding="utf-8"))
    ids = [i for kinds in fam.values() for v in kinds.values() for i in v]
    out = [f"{i}: no line" for i in ids if i.removesuffix("_price") not in have]
    for i in ids:
        if i in have and not any(x[2] == "opened" for x in have[i]["looks"]) and (read(f"lab-{i}") or {}).get("sealed"):
            out.append(f"{i}: its hidden time was opened, the line doesn't say so")
    return out


def main(args):
    got, rows = book()
    if args[:1] == ["missing"]:
        return print("\n".join(missing(got)) or "Every experiment has its line")
    more, gone = mills()
    rows += more
    if gone:
        print("NOT COUNTED, results not here:", ", ".join(gone), "(git fetch origin data)")
    if args[:1] == ["check"] and len(args) == 2:
        path = Path(args[1])
        text = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
        warn = check(text, path.stem, rows, next((e for e in got["entries"] if e["id"] == path.stem), None))
        return print("\n".join("- " + w for w in warn) or "Nothing against it in the ledger")
    if args == ["free"]:
        for x in sorted(got["free"], key=lambda x: x["worth"] or 9):
            hits = [r for r in seen(rows, x["data"], *x["years"]) if not x["kind"] or r["kind"] == x["kind"]]
            n = {s: sum(r["n"] for r in hits if r["stage"] == s) for s in STAGES}
            print(f"{'worn out' if not x['worth'] else 'worth ' + '***'[x['worth'] - 1:]:9} {x['name']}, {x['years'][0]} to {x['years'][1]}  opened by {n['opened']}, looked at for sorting {n['known']}\n          {x['why']}")
        return None
    spans, data = [when(a) for a in args if when(a)], [a for a in args if not when(a)]
    if not data or len(spans) > 1:
        return print(__doc__.split("\n\n")[-1])
    return print(said(rows, data, *(spans[0] if spans else ("0000-00", "9999-99"))))


if __name__ == "__main__":
    main(sys.argv[1:])
