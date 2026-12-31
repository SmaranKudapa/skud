"""python -m skud.run <what>

  scout | tester | judge | trader | coach    one agent's turn, on Alpaca prices
  all                                        every agent once
  page                                       rebuild the dashboard's data only
  stopped                                    marks whoever was working as stopped, after a crash
  prove                                      made-up markets: does it tell real from fake?
Add --practice to use bundled prices and no keys.
"""
import json
import pickle
import sys
import tempfile
from pathlib import Path

import numpy as np

from . import agents as A, alpaca, big, bills, checks, market, page
from .store import ROOT, Store, now

ORDER = ["scout", "tester", "judge", "trader", "coach"]
DOING = {"scout": "Thinking up strategies", "tester": "Backtesting {q} strategies", "judge": "Opening the sealed years", "trader": "Paper trading",
         "coach": "Reviewing results"}
IDEAS = 40                # was 200 until 31 December 2026. After 7,893 of them no corner of what these parts can say held more than a made-up market does, so this is a lookout now, not a search
PRICES = Path(tempfile.gettempdir()) / "skud-prices.pkl"      # one download shared by the five steps of a run, never saved to the repo


def prices(practice):
    if practice:
        return market.practice()
    if not PRICES.exists():
        m = market.alpaca()
        rates = bills.latest(ROOT / "data" / "bills.json")
        m.cash = bills.daily(rates, m.prices.index)
        m.big = big.load(lambda days: bills.daily(rates, days), m.prices.index[-1])
        PRICES.write_bytes(pickle.dumps(m))
    return pickle.loads(PRICES.read_bytes())


def turn(st, m, who, ideas=IDEAS, workers=2):
    st.begin(who, DOING[who].format(q=len(st.state["queue"])))
    st.state["prices"] = m.note
    did = {"scout": lambda: A.scout(st, m, ideas), "tester": lambda: A.tester(st, m, workers), "judge": lambda: A.judge(st, m),
           "trader": lambda: A.trader(st, m), "coach": lambda: A.coach(st, m)}[who]()
    st.finish(who, did)
    k = ORDER.index(who) + 1
    if k < len(ORDER):                       # the dashboard shows the next agent at work while its step runs
        st.begin(ORDER[k], DOING[ORDER[k]].format(q=len(st.state["queue"])))
    st.save()
    return did


def prove(worlds=10, rounds=8, per=60, finds=20):
    """The whole loop, learning included, on markets with nothing in them. Then on markets with a known pattern: does it find it, and do
    learned ideas beat random ones?"""
    def go(m, seen=("scout", "tester", "judge", "coach")):
        with tempfile.TemporaryDirectory() as d:
            st = Store(d, Path(d) / "p.json")
            for _ in range(rounds):
                for who in seen:
                    turn(st, m, who, per)
            return st.read("attempts"), st.read("sealed")
    rows, sealed, hits = [], [], 0
    for w in range(worlds):
        a, b = go(market.synthetic(1000 + w))
        rows += a
        sealed += b
    out = {"version": checks.VERSION, "nothing_there": {"tried": len(rows), "sealed_looks": len(sealed), "passed": sum(r["check"]["ok"] for r in sealed)}}
    real = []
    for w in range(worlds):
        a, b = go(market.synthetic(9000 + w, edge_bps=4))
        real += a
        hits += any(r["check"]["ok"] for r in b)
    out["pattern_there"] = {"worlds": worlds, "found_in": hits, **A.learning(real, recent=10 ** 9)}
    s = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0},
         "exit": {"kind": "none", "x": 0}, "hold": 5, "top": 5, "size": "equal", "pool": "all"}
    found = []
    for e in (0, 2, 4, 6, 8):
        hit, ahead = 0, []
        for w in range(finds):
            m = market.synthetic(9000 + w, edge_bps=e)
            r = checks.research(s, m.research(), rounds * per, 77 + w)
            x = r["curve"]
            ahead.append((x.mean() - m.returns[:len(x)].mean()) * 252)
            hit += A.far(r) == checks.RESEARCH and checks.sealed(s, m, 78 + w)["ok"]
        found.append({"ahead_per_year": round(float(np.mean(ahead)), 3), "found": int(hit), "of": finds})
    out["one_known_strategy"] = found
    (ROOT / "data" / "proof.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def stop(st):
    """Leaves the last good page up, with the error on it."""
    for a in st.state["agents"].values():
        if a.get("state") == "working":
            a.update(state="stopped")
    st.save()
    d = json.loads(st.page.read_text()) if st.page.exists() else {"at": now(), "practice": False, "activity": [], "failed": {}, "strategies": [], "lessons": []}
    st.page.parent.mkdir(exist_ok=True)
    st.page.write_text(json.dumps({**d, "agents": st.state["agents"], "errors": st.read("errors")[-20:][::-1]}, separators=(",", ":")))


def main(args):
    practice = "--practice" in args
    what = [a for a in args if not a.startswith("--")]
    if len(what) != 1 or what[0] not in ORDER + ["all", "page", "stopped", "prove"]:
        raise SystemExit(__doc__)
    if what[0] == "prove":
        return prove()
    st = Store()
    if what[0] == "stopped":
        return stop(st)
    who = what[0] if what[0] in ORDER else "scout"
    try:
        m = prices(practice)
        order = [market.SHORT, market.LONG, market.FULL]
        if m.name in order and any(r["market"] in order[order.index(m.name) + 1:] for r in st.read("attempts")):
            raise SystemExit("The older prices are being downloaded again. Testing carries on when they are back.")
        for who in ORDER if what[0] == "all" else [] if what[0] == "page" else what:
            print(f"{who}: {turn(st, m, who)}", flush=True)
        page.build(st, m)
    except (Exception, SystemExit) as e:                                    # whatever breaks goes on the dashboard, then the run still fails
        st = Store()
        st.broke(who, str(e) if isinstance(e, alpaca.KeysRejected) else str(e) if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}")
        stop(st)
        raise


if __name__ == "__main__":
    main(sys.argv[1:])
