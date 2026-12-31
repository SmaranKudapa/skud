import numpy as np
import pandas as pd

from lab import ruler as R
from skud import market


def fake(seed=1, good=0.0):
    """Every name Skud knows, all worth the same, except that the ten broad funds may be better."""
    g, names = np.random.default_rng(seed), market.WIDE
    r = .0002 + .008 * g.standard_normal((2600, 1)) + .008 * g.standard_normal((2600, len(names)))
    r[:, [n in market.POOLS["funds"] for n in names]] += good
    kind = {s: i for i, k in enumerate(market.KINDS) for s in k}
    days = pd.bdate_range("2009-01-02", periods=2600)
    return market.Market(pd.DataFrame(100 * np.cumprod(1 + r, 0), days, names), "made up", "2018-01-01", [kind[n] for n in names])


def test_a_good_list_is_not_skill():
    m, g = fake(good=.0006), np.random.default_rng(2)
    rows = [R.sticks(R.blind(m, "funds", g), m, "funds", i) for i in range(25)]
    old, new = R.told(rows, "now")["mean"], R.told(rows, "list")["mean"]
    assert old > 1 and abs(new) < .6 and new < old - .8


def test_only_names_on_the_list_are_swapped_with_each_other():
    names = ["SPY", "XLK", "TLT", "IEF"]
    k = R.listed([0, 0, 1, 1], names, "funds")
    assert len(set(k)) == 4 and len(set(R.listed([0, 0, 1, 1], names, "all"))) == 2


def test_a_steady_taste_earns_nothing():
    m = fake()
    W = np.zeros(m.returns.shape)
    W[:, 3] = 1.0
    x, held, turn = R.E.daily(W, m.returns)
    assert abs(R.choices(x, held, m.returns)) < 1.2


def test_the_sealed_years_are_not_there(monkeypatch):
    seen = []
    monkeypatch.setattr(R, "sticks", lambda W, m, *a: seen.append(m.prices.index[-1]) or {"now": 0., "list": 0., "choices": 1.})
    spec = {"signal": {"kind": "momentum", "n": 60, "skip": 0, "min": None, "blend": False}, "filter": {"kind": "none", "n": 0}, "exit": {"kind": "none", "x": 0}, "hold": 21, "top": 3, "size": "equal", "pool": "all"}
    R.study(fake(), [spec, spec], many=1, say=lambda *a, **k: None)
    assert max(seen) < pd.Timestamp("2018-01-01")
