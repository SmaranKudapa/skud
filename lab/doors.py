"""A look before building: would holding SPY and switching to bonds at month-end have paid? 2003 to 2022 only.   python -m lab.doors"""
import os

import numpy as np
import pandas as pd

from skud import engine as E

from . import clock as C, monthend as M, timing as T

if __name__ == "__main__":
    key = os.environ["TIINGO_KEY"].strip()
    close = pd.concat({k: T.tiingo(k, key, "2002-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    h = M.holding(close)
    keep = (close.index >= M.START) & (close.index < C.SEALED)
    r = close.pct_change().fillna(0)[keep]
    on = h["bonds"]["tlt"][keep].to_numpy()
    extra = on * (r["tlt"] - r["spy"]).to_numpy()
    s = C.spells(on[:, None])
    each = np.array([extra[a:b].sum() for a, b, _ in s])
    fee = 2 * np.abs(np.diff(on, prepend=0)) * C.COST
    spy = r["spy"].to_numpy()
    print("LOOK switches", len(each), "| bonds less SPY per switch", round(each.mean(), 5), "+-", round(2 * each.std() / len(each) ** .5, 5), "| won", round((each > 0).mean(), 2), "| fees per switch", 4 * C.COST)
    print("LOOK SPY", E.stats(spy))
    print("LOOK switching, no fees", E.stats(spy + extra))
    print("LOOK switching, fees", E.stats(spy + extra - fee))
    print("LOOK by quarter of history", [round(float(q.mean()), 5) for q in np.array_split(each, 4)])
