import numpy as np
import pandas as pd

from lab import bets as B, saidbefore as S


def world(seed, edge, speakers=60, words=12):
    """Speakers with fixed habits, asked every month. edge: how far the crowd's price forgets the habit (0 = knows it exactly)."""
    g, ms, seen = np.random.default_rng(seed), [], {}
    habit = np.clip(g.beta(.7, .7, (speakers, words)), .05, .95)
    for k, month in enumerate(pd.date_range("2025-09-15", "2026-11-15", freq="MS")):
        for s in range(speakers):
            day = month + pd.Timedelta(days=int(g.integers(9, 27)))
            for w in range(words):
                t = f"KXMENTION{s:02d}X-{day.strftime('%y%b%d').upper()}-W{w}"
                close = (day + pd.Timedelta(hours=22)).tz_localize("UTC")
                ms.append({"ticker": t, "event_ticker": t.rsplit("-", 1)[0], "result": "yes" if g.random() < habit[s, w] else "no", "yes_sub_title": f"Word {w}", "open_time": str(close - pd.Timedelta(days=9)), "close_time": str(close), "volume_fp": 100})
                seen[t] = (1 - edge) * habit[s, w] + edge * .5
    return ms, seen


def outcome(seed, edge):
    ms, seen = world(seed, edge)
    d = S.table(ms)
    d["seen"] = np.clip(d.ticker.map(seen) + np.random.default_rng(seed).normal(0, .02, len(d)), .03, .97)
    d["price"] = S.logit(d.seen)
    p = S.picks(d, S.chances(d, S.COLS)).sort_values("at").drop_duplicates("ticker")
    paid = np.where(p.side == "yes", p.seen, 1 - p.seen)
    return ((p.side == "yes") == (p.won == 1)).to_numpy(float) - paid - B.fee(paid), d


def test_a_forgetful_crowd_is_beaten_and_one_that_remembers_isnt():
    gain, _ = outcome(1, .5)
    assert len(gain) > 500 and gain.mean() > .04
    for s in (2, 3):
        none, _ = outcome(s, 0)
        assert len(none) < len(gain) / 4 and (len(none) < 20 or none.mean() < 2 * none.std() / len(none) ** .5)


def test_nothing_later_is_known():
    ms, _ = world(4, 0, speakers=8, words=4)
    a = S.table(ms)
    cut = pd.Timestamp("2026-05-01", tz="UTC")
    b = S.table([{**m, "result": "no" if pd.Timestamp(m["close_time"]) >= cut else m["result"]} for m in ms])
    keep = lambda d: d[d["at"] < cut].sort_values(["ticker", "left"])[["own", "last", "others", "talker", "asked"]].to_numpy()
    assert np.array_equal(keep(a), keep(b)) and len(keep(a)) > 100
    first = a[a["at"] < pd.Timestamp("2025-09-20", tz="UTC")]
    assert (first.asked == 0).all()
