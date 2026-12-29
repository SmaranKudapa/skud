"""What bookmakers said about the games Kalshi asks about: their first price of each game, for gamemill.py.

minmaxxxer on Hugging Face, CC-BY 4.0: the median of 15 to 23 bookmakers with the margin taken out, for baseball 2025, basketball 2024 to 2026, football 2025 and hockey 2025. Only the FIRST price recorded is used, normally from the day before or earlier. The page doesn't say when exactly,
so in a few cases it may be from later than Skud's look at 17:00 UTC. The last price and the result are never read here. Downloaded for each run, not saved.
"""
import io
import json
import re
import urllib.request

import numpy as np
import pandas as pd

SETS = {"nba-closing-lines-ats-2024-25": "nba", "nba-closing-lines-ats-2025-26": "nba", "nfl-closing-lines-ats-2025": "nfl", "nhl-closing-odds-2025-26": "nhl", "mlb-closing-odds-2025": "mlb"}
SITE = "https://huggingface.co/"
# the end of a team's name, and every short form Kalshi might use for it
TEAMS = {
    "mlb": "Diamondbacks AZ ARI|Braves ATL|Orioles BAL|Red Sox BOS|Cubs CHC|White Sox CWS CHW|Reds CIN|Guardians CLE|Rockies COL|Tigers DET|Astros HOU|Royals KC KCR|Angels LAA|Dodgers LAD|Marlins MIA|Brewers MIL|Twins MIN|Mets NYM|Yankees NYY|Athletics ATH OAK|Phillies PHI|Pirates PIT|Padres SD SDP|Giants SF SFG|Mariners SEA|Cardinals STL|Rays TB TBR|Rangers TEX|Blue Jays TOR|Nationals WSH WAS",
    "nba": "Hawks ATL|Celtics BOS|Nets BKN BRK|Hornets CHA|Bulls CHI|Cavaliers CLE|Mavericks DAL|Nuggets DEN|Pistons DET|Warriors GSW GS|Rockets HOU|Pacers IND|Clippers LAC|Lakers LAL|Grizzlies MEM|Heat MIA|Bucks MIL|Timberwolves MIN|Pelicans NOP NO|Knicks NYK NY|Thunder OKC|Magic ORL|76ers PHI|Suns PHX PHO|Trail Blazers POR|Kings SAC|Spurs SAS SA|Raptors TOR|Jazz UTA UTAH|Wizards WAS WSH",
    "nfl": "Cardinals ARI AZ|Falcons ATL|Ravens BAL|Bills BUF|Panthers CAR|Bears CHI|Bengals CIN|Browns CLE|Cowboys DAL|Broncos DEN|Lions DET|Packers GB|Texans HOU|Colts IND|Jaguars JAC JAX|Chiefs KC|Raiders LV|Chargers LAC|Rams LA LAR|Dolphins MIA|Vikings MIN|Patriots NE|Saints NO|Giants NYG|Jets NYJ|Eagles PHI|Steelers PIT|49ers SF|Seahawks SEA|Buccaneers TB|Titans TEN|Commanders WAS WSH",
    "nhl": "Ducks ANA|Bruins BOS|Sabres BUF|Flames CGY|Hurricanes CAR|Blackhawks CHI|Avalanche COL|Blue Jackets CBJ|Stars DAL|Red Wings DET|Oilers EDM|Panthers FLA|Kings LA LAK|Wild MIN|Canadiens MTL|Predators NSH|Devils NJ NJD|Islanders NYI|Rangers NYR|Senators OTT|Flyers PHI|Penguins PIT|Sharks SJ SJS|Kraken SEA|Blues STL|Lightning TB TBL|Maple Leafs TOR|Utah UTA UTAH|Mammoth UTA UTAH|Hockey Club UTA UTAH|Canucks VAN|Golden Knights VGK|Capitals WSH WAS|Jets WPG"}


def codes(league, name):
    for t in TEAMS[league].split("|"):
        *end, first = re.match(r"(.*?)((?: [A-Z]{2,4})+)$", t).groups()
        if str(name).strip().endswith(end[0]):
            return first.split()
    return []


def read(url):
    return urllib.request.urlopen(urllib.request.Request(SITE + url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()


def fetch():
    out = []
    for name, league in SETS.items():
        files = [f["rfilename"] for f in json.loads(read(f"api/datasets/minmaxxxer/{name}"))["siblings"] if f["rfilename"].endswith(".csv")]
        for f in files:
            d = pd.read_csv(io.BytesIO(read(f"datasets/minmaxxxer/{name}/resolve/main/{f}")), usecols=["date_et", "start_time_utc", "home_team", "away_team", "open_home_win_prob"])
            out.append(d.assign(league=league))
    return pd.concat(out, ignore_index=True)


def lookup(b):
    """{(league, day, this side, other side): (chance, start)}. Days on which the same two teams play twice are left out."""
    b = b.dropna(subset=["open_home_win_prob"]).drop_duplicates(["league", "date_et", "home_team", "away_team"], keep=False)
    out, unknown = {}, set()
    for x in b.itertuples():
        home, away, day, start = codes(x.league, x.home_team), codes(x.league, x.away_team), str(x.date_et)[:10], pd.Timestamp(x.start_time_utc)
        unknown |= {n for n, c in ((x.home_team, home), (x.away_team, away)) if not c}
        for h in home:
            for a in away:
                out[x.league, day, h, a], out[x.league, day, a, h] = (float(x.open_home_win_prob), start), (1 - float(x.open_home_win_prob), start)
    return out, unknown


def join(d, look):
    """book: the bookmakers' first chance for this side. hours: from now to the start. Nothing for games that have begun."""
    book, hours = np.full(len(d), np.nan), np.full(len(d), np.nan)
    for i, (sport, event, ticker, game, at) in enumerate(zip(d.what, d.event, d.ticker, d.game, d["at"])):
        m = re.match(r"(\d{2}[A-Z]{3}\d{2})\d*([A-Z]+)", event.split("-")[-1]) if game and sport in TEAMS else None
        if not m:
            continue
        me, both = ticker.rsplit("-", 1)[-1], m[2]
        foe = both[len(me):] if both.startswith(me) and (sport, _day(m[1]), me, both[len(me):]) in look else both[:-len(me)] if both.endswith(me) else ""
        got = look.get((sport, _day(m[1]), me, foe))
        if got and got[1] > at:
            book[i], hours[i] = got[0], (got[1] - at).total_seconds() / 3600
    return book, hours


def _day(code):
    return pd.to_datetime(code.title(), format="%y%b%d").strftime("%Y-%m-%d")
