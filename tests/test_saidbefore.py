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


def test_the_whole_run_on_a_made_up_exchange(tmp_path, monkeypatch):
    """From Kalshi's answers to what is published, with fetching replaced."""
    from lab import heat, later
    ms, seen = world(5, .5, speakers=30, words=8)
    g, trades = np.random.default_rng(5), []
    for m in ms:
        for left in S.LOOKS:
            at = S.moment(m["ticker"], left)
            for hours, side in ((-2, "yes"), (1, "yes"), (2, "no")):
                trades.append({"ticker": m["ticker"], "created_time": (at + pd.Timedelta(hours=hours)).isoformat(), "taker_outcome_side": side, "yes_price_dollars": f"{float(np.clip(seen[m['ticker']] + g.normal(0, .01), .03, .97)):.2f}", "count_fp": "50.00", "trade_id": f"{m['ticker']}{left}{hours}"})
    d = pd.DataFrame({"ticker": [m["ticker"] for m in ms], "event_ticker": [m["event_ticker"] for m in ms], "result": [m["result"] for m in ms], "close_time": pd.to_datetime([m["close_time"] for m in ms], utc=True, format="ISO8601")})
    d.to_parquet(tmp_path / "m.parquet"); later.hours(trades).to_parquet(tmp_path / "h.parquet")
    asked, out = {}, {}

    def fetch(series, keep, window, start):
        asked.update(series=series, kept=sum(keep(m) for m in ms), window=window(ms[0]))
        return tmp_path / "m.parquet", tmp_path / "h.parquet", ms
    monkeypatch.setattr(later, "fetch", fetch)
    monkeypatch.setattr(heat, "get", lambda url: '{"series": [{"ticker": "KXMENTION00X"}, {"ticker": "KXOTHER"}]}')
    monkeypatch.setattr(S.bills, "rates", lambda: {str(x.date()): 4.0 for x in pd.date_range("2025-01-01", "2026-12-31", freq="ME")})
    monkeypatch.setattr(B, "tried", lambda id: 20)
    monkeypatch.setattr(S, "publish", lambda id, name, labels, note, test: out.update(test(None), id=id, labels=labels))
    S.main()
    assert asked["series"] == ["KXMENTION00X"] and asked["kept"] == len(ms) and asked["window"][0] < asked["window"][1]
    assert out["id"] == "saidbefore" and out["bets"] > 100 and out["ahead"] > .02 and set(out["levels"]) == {"0", "1"}


def test_a_code_that_only_looks_like_a_date_is_left_out():
    m = {"ticker": "KXMVEMENTIONSSINGLE-13ACA05B348-4F10C2F95E2", "open_time": "2025-09-01T00:00:00Z", "close_time": "2025-10-01T00:00:00Z"}
    assert not S.usable(m) and S.usable({**m, "ticker": "KXMENTION-25SEP20-A"})


def test_one_question_without_trades_is_skipped_but_not_many(monkeypatch):
    import json
    import urllib.error

    import pytest

    from lab import later
    ms = [{"ticker": f"KXMENTION-26MAR{d:02d}-A{k}", "event_ticker": f"KXMENTION-26MAR{d:02d}", "result": "yes", "yes_sub_title": "A", "volume_fp": "50", "open_time": "2026-02-01T00:00:00Z", "close_time": f"2026-03-{d:02d}T12:00:00Z"} for d in range(1, 29) for k in range(5)]
    lost = {ms[7]["ticker"]}

    def get(url):
        if "cutoff" in url:
            return '{"trades_created_ts": "2026-06-01T00:00:00Z"}'
        if "markets?" in url:
            return json.dumps({"markets": ms if "historical" in url else []})
        t = url.split("ticker=")[1].split("&")[0]
        if t in lost:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        return json.dumps({"trades": [{"ticker": t, "created_time": "2026-02-27T10:00:00Z", "taker_outcome_side": "yes", "yes_price_dollars": "0.40", "count_fp": "20", "trade_id": t}]})
    monkeypatch.setattr(later.heat, "get", get)
    monkeypatch.setattr(later.time, "sleep", lambda s: None)
    a, b, got = later.fetch(["KXMENTION"])
    assert len(got) == len(ms) and len(pd.read_parquet(b)) == len(ms) - 1
    lost |= {m["ticker"] for m in ms[:20]}
    with pytest.raises(ValueError):
        later.fetch(["KXMENTION"])


def test_new_months_are_bet_on_alone_and_the_old_ones_come_out_as_before(tmp_path, monkeypatch):
    from lab import heat, later, saidbefore_again as R
    ms, seen = world(6, .5, speakers=30, words=8)
    g, trades = np.random.default_rng(6), []
    for m in ms:
        for left in S.LOOKS:
            at = S.moment(m["ticker"], left)
            for hours, side in ((-2, "yes"), (1, "yes"), (2, "no")):
                trades.append({"ticker": m["ticker"], "created_time": (at + pd.Timedelta(hours=hours)).isoformat(), "taker_outcome_side": side, "yes_price_dollars": f"{float(np.clip(seen[m['ticker']] + g.normal(0, .01), .03, .97)):.2f}", "count_fp": "50.00", "trade_id": f"{m['ticker']}{left}{hours}"})
    pd.DataFrame({"ticker": [m["ticker"] for m in ms], "result": [m["result"] for m in ms], "close_time": pd.to_datetime([m["close_time"] for m in ms], utc=True, format="ISO8601")}).to_parquet(tmp_path / "m.parquet")
    later.hours(trades).to_parquet(tmp_path / "h.parquet")
    out, got, real = {}, [], R.stretch
    monkeypatch.setattr(R, "stretch", lambda *a: got.append(real(*a)) or got[-1])
    monkeypatch.setattr(later, "fetch", lambda *a, **k: (tmp_path / "m.parquet", tmp_path / "h.parquet", ms))
    monkeypatch.setattr(heat, "get", lambda url: '{"series": [{"ticker": "KXMENTION00X"}]}')
    monkeypatch.setattr(R.bills, "rates", lambda: {str(x.date()): 4.0 for x in pd.date_range("2025-01-01", "2026-12-31", freq="ME")})
    monkeypatch.setattr(B, "tried", lambda id: 20)
    monkeypatch.setattr(R, "publish", lambda id, name, labels, note, test: out.update(test(None), id=id))
    before = S.BETS
    R.main()
    new, old = got[0][0], got[1][0]
    assert S.BETS == before and new["at"].min() >= R.BEGIN and new["at"].max() < before <= old["at"].min() and out["bets"] == len(new) + len(old) and out["alone"]["bets"] == len(new) > 50
