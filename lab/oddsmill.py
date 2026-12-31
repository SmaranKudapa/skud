"""The odds mill: which popular beliefs about sport cost money, tried on twenty years of bookmakers' closing prices.

Written down on 29 December 2026, before any price or result in these files was looked at. The steps are in sieve.py and are never changed after seeing a result.

Why        The game mill has five months of Kalshi games to sort rules and two and a half for the exam. A mistake of 3 cents a bet can hardly be told from luck there. The same beliefs move bookmakers' prices, and those are kept for soccer (22 leagues since 2005, 16 more since 2012) and tennis (since 2001).
           Studies to check: teams that won more than their chances deserved are too dear afterwards (Flepp and others, Economic Inquiry 2024). Whoever meets the winner of an upset next is too cheap (Tennis Edge, 2026). Promoted teams are too cheap early in the season (Bundesliga, 2002 to 2016, later gone).
What a pass means     That the mistake is real among bookmakers and large enough to pay for Kalshi's costs. NOT that Kalshi makes it. A rule that passes goes into gamemill.txt, or into a test of its own on Kalshi's prices of 2026, before anybody bets.
Rules      lab/oddsmill.txt, one a line: name | direction | side (yes or no) | rule | why somebody should keep losing the money. Read once for every answer of every game (a side wins, or soccer's draw):
           p (fair closing price), soccer tennis women, draw, home (1 for the home team in soccer, 0 in tennis), tier (1 for a country's top league), month weekday,
           about this side's own past, only from games on earlier days: won lastp form streak rest as in gamemill.py, margin (goals or sets it won or lost the last one by), met (1 if it won the last meeting of the two, 0 if not),
           soccer: played (its games so far this season in this league), new (1 promoted, -1 relegated, 0 neither), lucky (goals above what the shots on target were worth, a game, own minus the opponent's, last five games),
           tennis: ranks (how many times better its ranking is than the other's, as a power of two), sets (played in the last match), moved (1 if the last match was on another surface), clay grass five (1 for best of five), stage (1 for the first round, 2 for the next ones, 3 for quarter-finals, 4 for semi-finals and finals),
           US leagues (added the same evening, before their results were looked at): us, or nfl nba mlb nhl. record (share of the last 40 games won, minus what the points scored and allowed in them are worth: above 0 it has won more than it deserved), home and played as in soccer. All answers there are two-way, extra time counts,
           and foeform foerest foelucky foesets foerecord: the same about the other side.
Bet        One a game, on the side with the higher price if the rule fits both. It pays what the question would cost if Kalshi's price were the bookmakers' fair one: the closing price with the margin taken out (power method, which also takes out what long shots cost extra), half a cent for the gap between offers, and Kalshi's fee.
Step 1     To June 2013.   Step 2   July 2013 to June 2019.   Step 3   July 2019 on: 1% luck, and money left at double costs.
At least   300 bets on 100 days in each step.

Prices: football-data.co.uk, free to download. NFL since 2006, NBA and NHL since 2007, MLB since 2010 (to 2021 to 2026) from github.com/ethanbell528-cmd/fda-project-1, which gathered them from old bookmaker archives and names no licence. tennis-data.co.uk turns programs away, so it isn't asked any more and rules on tennis stay unjudged. Kept only in the runner's private cache, never saved in the repo.
"""
import http.client
import io
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT

from . import askmill as K, sieve as S

LIST, KEPT, SHOWN, CACHE = ROOT / "lab" / "oddsmill.txt", ROOT / "data" / "oddsmill.json", ROOT / "site" / "oddsmill.json", ROOT / "cache-odds"
EXAM, HIDDEN = pd.Timestamp("2013-07-01"), pd.Timestamp("2019-07-01")
GAP = .005
US = ["nfl", "nba", "mlb", "nhl"]
MAIN = {"E0": ("England", 1), "E1": ("England", 2), "E2": ("England", 3), "E3": ("England", 4), "EC": ("England", 5), "SC0": ("Scotland", 1), "SC1": ("Scotland", 2), "SC2": ("Scotland", 3), "SC3": ("Scotland", 4), "D1": ("Germany", 1), "D2": ("Germany", 2),
        "I1": ("Italy", 1), "I2": ("Italy", 2), "SP1": ("Spain", 1), "SP2": ("Spain", 2), "F1": ("France", 1), "F2": ("France", 2), "N1": ("Netherlands", 1), "B1": ("Belgium", 1), "P1": ("Portugal", 1), "T1": ("Turkey", 1), "G1": ("Greece", 1)}
MORE = "ARG AUT BRA CHN DNK FIN IRL JPN MEX NOR POL ROU RUS SWE SWZ USA".split()
OWN = ["won", "lastp", "form", "streak", "rest", "margin", "met", "lucky", "sets", "moved", "record"]
FOE = ["form", "rest", "lucky", "sets", "record"]
WORDS = {"p", "soccer", "tennis", "women", "draw", "home", "tier", "month", "weekday", "played", "new", "ranks", "clay", "grass", "five", "stage", "us", *US, *OWN, *("foe" + k for k in FOE)}


def test(x):
    if x["side"] not in ("yes", "no"):
        raise ValueError(f"{x['name']}: side must be yes or no")
    S.check(x["rule"], WORDS, {})


def lines(text):
    return S.lines(text, K.FIELDS, test)


# ---- prices

def fair(odds):
    """Chances from odds with the bookmaker's margin taken out: every 1/odds to the power that makes them add up to one."""
    q = 1 / np.asarray(odds, float)
    low, high = np.full(len(q), .5), np.full(len(q), 3.0)
    for _ in range(40):
        k = (low + high) / 2
        big = (q ** k[:, None]).sum(1) > 1
        low, high = np.where(big, k, low), np.where(big, high, k)
    return q ** ((low + high) / 2)[:, None]


def odds(d, sets):
    """The first set of columns that a row has, best source first."""
    out = np.full((len(d), len(sets[0])), np.nan)
    for cols in sets:
        if set(cols) <= set(d.columns):
            v = d[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            fine = np.isfinite(v).all(1) & (v > 1).all(1) & (np.abs((1 / np.where(v > 0, v, np.nan)).sum(1) - 1.06) < .12)
            out = np.where((np.isnan(out).any(1) & fine)[:, None], v, out)
    return out


def soccer(d, country, tier, season):
    """One row a game from one file of football-data.co.uk."""
    d = d.rename(columns={"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG"})
    v = odds(d, [["PSCH", "PSCD", "PSCA"], ["AvgCH", "AvgCD", "AvgCA"], ["BbAvH", "BbAvD", "BbAvA"], ["AvgH", "AvgD", "AvgA"], ["PSH", "PSD", "PSA"], ["PH", "PD", "PA"], ["B365H", "B365D", "B365A"]])
    n = lambda c: pd.to_numeric(d[c], errors="coerce") if c in d else pd.Series(np.nan, d.index)
    g = pd.DataFrame({"at": pd.to_datetime(d.Date, format="mixed", dayfirst=True, errors="coerce"), "a": d.HomeTeam, "b": d.AwayTeam, "ga": n("FTHG"), "gb": n("FTAG"), "sa": n("HST"), "sb": n("AST")})
    g[["o1", "ox", "o2"]] = v
    g = g.assign(place=country, tier=tier, season=d.Season.astype(str) if season is None else season, sport="soccer")
    return g.dropna(subset=["at", "a", "b", "ga", "gb", "o1", "ox", "o2"])


def american(m):
    """Decimal odds from an American price: 150 is 2.5, -200 is 1.5."""
    m = pd.to_numeric(m, errors="coerce")
    return np.where(m >= 100, 1 + m / 100, np.where(m <= -100, 1 - 100 / m, np.nan))


def league(d, name):
    """One row a game from a file with one row a team."""
    d = d.assign(odds=american(d.moneyline), date=pd.to_datetime(d.date, errors="coerce"))
    a, b = d[d.home_away == "H"].drop_duplicates("game_id"), d[d.home_away == "A"].drop_duplicates("game_id")
    g = a.merge(b[["game_id", "odds"]], on="game_id", suffixes=("", "_b"))
    g = pd.DataFrame({"at": g.date, "a": g.team, "b": g.opponent, "ga": pd.to_numeric(g.score_for, errors="coerce"), "gb": pd.to_numeric(g.score_against, errors="coerce"), "o1": g.odds, "o2": g.odds_b, "season": g.season.astype(str), "place": name, "tier": 1, "sport": name})
    q = 1 / g.o1 + 1 / g.o2
    return g[q.between(.99, 1.12) & g["at"].notna() & (g.ga != g.gb)]


STAGE = {"1st Round": 1, "Round Robin": 2, "2nd Round": 2, "3rd Round": 2, "4th Round": 2, "Quarterfinals": 3, "Semifinals": 4, "The Final": 4}


def tennis(d, women):
    """One row a match from one year of tennis-data.co.uk. The winner is listed first there, so the two are put in the order of their names."""
    d = d[~d.get("Comment", pd.Series("", d.index)).astype(str).str.contains("alkover")].reset_index(drop=True)
    v = odds(d, [["PSW", "PSL"], ["AvgW", "AvgL"], ["B365W", "B365L"]])
    turn = (d.Winner.astype(str) > d.Loser.astype(str)).to_numpy()
    two = lambda x, y: (np.where(turn, y, x), np.where(turn, x, y))
    n = lambda c: pd.to_numeric(d[c], errors="coerce").to_numpy(float) if c in d else np.full(len(d), np.nan)
    g = pd.DataFrame({"at": pd.to_datetime(d.Date, errors="coerce")})
    g["a"], g["b"] = two(d.Winner.astype(str).str.strip(), d.Loser.astype(str).str.strip())
    g["ga"], g["gb"] = two(n("Wsets"), n("Lsets"))
    g["first"] = (~turn).astype(float)
    g["ra"], g["rb"] = two(n("WRank"), n("LRank"))
    g["o1"], g["o2"] = two(v[:, 0], v[:, 1])
    g = g.assign(surface=d.Surface.astype(str), five=(n("Best of") == 5).astype(float), stage=d.Round.astype(str).str.strip().map(STAGE), place="women" if women else "men", sport="tennis", tier=1, season="")
    return g.dropna(subset=["at", "o1", "o2"])


def ready(g):
    """One row for every answer of every game, with what was known the day before. g: games, one a row."""
    g = g.sort_values(["at", "place", "a"], kind="stable").reset_index(drop=True)
    s, court = g.sport == "soccer", g.sport.isin(US)
    f = np.full((len(g), 3), np.nan)
    f[s.to_numpy()] = fair(g.loc[s, ["o1", "o2", "ox"]]) if s.any() else f[s.to_numpy()]
    if (~s).any():
        f[np.ix_((~s).to_numpy(), [0, 1])] = fair(g.loc[~s, ["o1", "o2"]])
    won = np.where(s | court, (g.ga > g.gb).astype(float), g.get("first", np.nan)), np.where(s | court, (g.gb > g.ga).astype(float), 1 - g.get("first", pd.Series(np.nan, g.index)))
    side, rows = [("a", "b", "ga", "gb", "sa", "sb", "ra", "rb"), ("b", "a", "gb", "ga", "sb", "sa", "rb", "ra")], []
    for c in ("sa", "sb", "ra", "rb", "surface", "five", "stage"):
        if c not in g:
            g[c] = np.nan
    for i, (me, foe, x, y, sx, sy, r, q) in enumerate(side):
        t = g[["at", "sport", "place", "tier", "season", "surface", "five", "stage"]].copy()
        t["game"], t["who"], t["foe"], t["p"], t["result"] = g.index, g.place + " " + g[me].astype(str), g.place + " " + g[foe].astype(str), f[:, i], won[i]
        t["home"], t["margin_"], t["sets_"] = float(i == 0) * (s | court).astype(float), g[x] - g[y], np.where(s | court, np.nan, g[x] + g[y])
        t["lucky_"] = np.where(s, (g[x] - g[y]) - .3 * (g[sx] - g[sy]), np.nan)
        t["for_"], t["against_"] = g[x].where(court), g[y].where(court)
        t["ranks"] = np.log2(g[q].astype(float) / g[r].astype(float)) if (~s).any() else np.nan
        rows.append(t)
    d = pd.concat(rows, ignore_index=True).sort_values(["who", "at", "game"], kind="stable").reset_index(drop=True)
    by = d.groupby("who", sort=False)
    d["lastp"], d["won"], d["margin"], d["sets"] = by.p.shift(), by.result.shift(), by.margin_.shift(), by.sets_.shift()
    more = d.result - d.p
    d["form"] = more.groupby(d.who).transform(lambda x: x.shift().rolling(5, min_periods=3).mean())
    d["lucky"] = d.lucky_.groupby(d.who).transform(lambda x: x.shift().rolling(5, min_periods=5).mean())
    power = d.sport.map({"nfl": 2.37, "nba": 13.9, "mlb": 1.83, "nhl": 2.05})                               # how strongly points turn into wins, the usual numbers
    last40 = lambda x: x.shift().rolling(40, min_periods=25).mean()
    ratio = (d["for_"].groupby(d.who).transform(last40) / d["against_"].groupby(d.who).transform(last40)) ** power
    d["record"] = d.result.where(d["for_"].notna()).groupby(d.who).transform(last40) - ratio / (1 + ratio)
    run = (d.result != by.result.shift()).groupby(d.who).cumsum()
    d["run"] = (d.groupby(["who", run]).cumcount() + 1) * np.where(d.result > 0, 1, -1)
    d["streak"] = d.groupby("who").run.shift()
    d["rest"] = (d["at"] - by["at"].shift()).dt.days
    d["moved"] = np.where(d.sport == "tennis", (d.surface != by.surface.shift()).astype(float), np.nan)
    d["met"] = d.groupby(["who", "foe"], sort=False).result.shift()
    old = d.rest <= 0                                                                                       # two games on one day: the first one's result may not have been known
    d.loc[old, [*OWN]] = np.nan
    soc = d.sport == "soccer"
    d["played"] = d.groupby(["who", "season", "tier"]).cumcount().where(soc | d.sport.isin(US))
    seasons = d[soc].groupby(["who", "season"], sort=False).agg(tier=("tier", "first"), start=("at", "min")).reset_index().sort_values(["who", "start"])
    before = seasons.groupby("who").tier.shift()
    seasons["new"] = np.sign(before - seasons.tier).where((seasons.start - seasons.groupby("who").start.shift()).dt.days < 500, 0).fillna(0)
    d = d.merge(seasons[["who", "season", "new"]], on=["who", "season"], how="left")
    foe = d[["game", "who", *FOE]].rename(columns={"who": "foe", **{k: "foe" + k for k in FOE}})
    d = d.merge(foe, on=["game", "foe"], how="left")
    d["draw"] = 0
    x = g[s]
    level = pd.DataFrame({"at": x["at"], "sport": "soccer", "place": x.place, "tier": x.tier, "season": x.season, "game": x.index, "p": f[s.to_numpy(), 2], "result": (x.ga == x.gb).astype(float), "draw": 1, "home": 0.0})
    d = pd.concat([d, level], ignore_index=True)
    d["soccer"], d["tennis"], d["women"], d["month"], d["weekday"] = (d.sport == "soccer").astype(int), (d.sport == "tennis").astype(int), (d.place == "women").astype(int), d["at"].dt.month, d["at"].dt.dayofweek
    d["us"] = d.sport.isin(US).astype(int)
    for k in US:
        d[k] = (d.sport == k).astype(int)
    d["clay"], d["grass"] = (d.surface == "Clay").astype(int), (d.surface == "Grass").astype(int)
    return d[(d.p > .02) & (d.p < .98) & d.result.notna()].sort_values(["at", "game", "p"], kind="stable").reset_index(drop=True)


def picks(x, d):
    got = eval(S.check(x["rule"], WORDS, {}), {"__builtins__": {}}, {k: d[k] for k in WORDS})
    b = d[np.asarray(got, bool)].drop_duplicates("game", keep="last")
    q, w = (b.p, b.result) if x["side"] == "yes" else (1 - b.p, 1 - b.result)
    cost = GAP + .07 * q * (1 - q)
    return b.assign(gain=(w - q - cost) * 100, cost=cost * 100, q=q)


def seen(b):
    day = b.groupby("at").gain.sum()
    if len(b) < 300 or len(day) < 100:
        return f"only {len(b)} bets"
    z = min(float(day.mean() / day.std() * np.sqrt(len(day))), float(b.gain.sum() / 100 / np.sqrt((b.q * (1 - b.q)).sum())))      # also against prices that are exactly fair, as in askmill.py: favourites rarely lose, which makes the days look calmer than they are
    return {"ahead": round(float(b.gain.mean()), 2), "z": round(z, 2), "bets": len(b), "p": round(float(checks.tail(z)), 5), "fees": round(float(b.cost.mean()), 2), "paid": round(float((b.gain - b.cost).mean()), 2)}


def steps(d, begin=EXAM, sealed=HIDDEN):
    old, mid, late = d[d["at"] < begin], d[(d["at"] >= begin) & (d["at"] < sealed)], d[d["at"] >= sealed]

    def first(x):
        b = picks(x, old)
        s = seen(b)
        return s if isinstance(s, str) else (s, b.groupby("at").gain.sum())

    def hidden(x):
        s = seen(picks(x, late))
        return {"why": s, "ok": False} if isinstance(s, str) else {**s, "ok": bool(s["p"] <= .01 and s["paid"] > 0)}
    return first, lambda x: seen(picks(x, mid)), hidden


# ---- files

def fetch(url, name, fresh):
    """One file, from the cache if it is there. Seasons that are over never change. None where there is no such file."""
    f = CACHE / name
    if f.exists() and (not fresh or time.time() - f.stat().st_mtime < 30 * 86400):
        return f.read_bytes() or None
    raw = b""
    for wait in (2, 10, None):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            break
        except urllib.error.HTTPError as e:
            if e.code < 500:                                       # no such file
                break
            if wait is None:
                return None
        except (OSError, http.client.HTTPException):
            if wait is None:
                return None                                        # not kept, so the next run asks again
        time.sleep(wait)
    time.sleep(.25)
    CACHE.mkdir(exist_ok=True)
    f.write_bytes(raw)
    return raw or None


def csv(raw):
    text = raw.decode("utf-8-sig", errors="ignore") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")
    return pd.read_csv(io.StringIO(text), on_bad_lines="skip", low_memory=False).dropna(how="all")


def table():
    out, missing = [], []
    for y in range(2005, 2027):
        season = f"{y % 100:02}{(y + 1) % 100:02}"
        for code, (country, tier) in MAIN.items():
            raw = fetch(f"https://www.football-data.co.uk/mmz4281/{season}/{code}.csv", f"{season}-{code}.csv", y >= 2026)
            try:
                out.append(soccer(csv(raw), country, tier, season))
            except Exception as e:
                missing.append(f"{season}-{code} {type(e).__name__}")
    for code in MORE:
        raw = fetch(f"https://www.football-data.co.uk/new/{code}.csv", f"new-{code}.csv", True)
        try:
            out.append(soccer(csv(raw), code, 1, None))
        except Exception as e:
            missing.append(f"{code} {type(e).__name__}")
    for name in US:
        raw = fetch(f"https://raw.githubusercontent.com/ethanbell528-cmd/fda-project-1/HEAD/data/{name}.csv", f"us-{name}.csv", False)
        try:
            out.append(league(pd.read_csv(io.BytesIO(raw), low_memory=False, na_values=["n/a"]), name))
        except Exception as e:
            missing.append(f"{name} {type(e).__name__}")
    print("::notice::CHECK not read:", missing, flush=True)
    return pd.concat(out, ignore_index=True)


def load():
    d = ready(table())
    o = d[d["at"] < EXAM]
    print("::notice::CHECK", d.game.nunique(), "games, by sport and step:", {k: [int(v[v["at"] < EXAM].game.nunique()), int(v[(v["at"] >= EXAM) & (v["at"] < HIDDEN)].game.nunique()), int(v[v["at"] >= HIDDEN].game.nunique())] for k, v in d.groupby("sport")}, "| fair prices before", EXAM.year, "against results:",
          {f"{b:.1f}": [round(float(v.p.mean()), 3), round(float(v.result.mean()), 3), len(v)] for b, v in o.groupby((o.p * 5).astype(int) / 5)}, "| known:", {k: round(float(o[k].notna().mean()), 2) for k in [*OWN, "new", "ranks", "foelucky"]}, flush=True)
    return steps(d)


def main():
    S.run("a bet", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "rules, all readable")
