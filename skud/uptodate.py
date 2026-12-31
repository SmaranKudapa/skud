"""Is everything still being updated? Once a day, on what lies on the data branch. Standard library only.   python -m skud.uptodate

A step that breaks makes its workflow fail, and the owner hears of it. A step that is skipped, or does nothing and says all is well, makes no noise at all. So this looks at the results
instead: how old is each one, and does the newest price, forecast or count in it still move? Whatever is too old makes this fail, and a failed run reaches the owner.

A new result that something depends on gets a line in FILES. One that is over is given an end, or its line is taken out.
"""
import gzip
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

from .store import ROOT

MILLS = ("mill", "fundmill", "askmill", "gamemill", "pickmill", "oddsmill", "centurymill", "signalmill")
# file: (most days old, who makes it). "trading": weekends don't count, and one holiday is allowed for. from, until: only looked at between these days
FILES = {
    "site/data.json": (2, "run.yml"), "data/health.json": (2, "run.yml, the step Coach"),
    "site/labs.json": (2, "queue.yml"), "site/signal.json": (2, "queue.yml"),
    "site/bets.json": (2, "bets.yml"), "site/club.json": (2, "bets.yml"), "site/stakes.json": (2, "bets.yml"), "site/climb.json": (2, "bets.yml"), "site/track.json": (2, "bets.yml"), "site/ask.json": (2, "bets.yml"),
    "site/watch.json": (2, "watch.yml"),
    "site/words.json": (2, "words.yml"), "site/bythen.json": (2, "words.yml", {"from": "2027-01-04"}),
    "site/words-2027.json": (2, "words.yml", {"from": "2027-01-07", "until": "2027-12-30"}), "site/words-old.json": (2, "words.yml", {"from": "2027-01-07", "until": "2027-12-30"}),
    "site/earnings-2027.json": (10, "words.yml, once a week", {"from": "2027-01-12", "until": "2027-12-30"}),
    "site/films.json": (9, "films.yml, on Mondays and Tuesdays", {"from": "2027-01-07"}),
    "site/live.json": (2, "live.yml", {"trading": True}), "site/lives.json": (2, "lives.yml", {"trading": True}),
    "site/referee.json": (9, "referee.yml, on Sundays", {"from": "2027-01-05"}), "site/replay-stocks.json": (9, "replay.yml, on Sundays"),
    "site/monthend-live.json": (33, "lab.yml with monthend_live, on the 3rd", {"from": "2027-01-05"}), "site/januaryfunds-live.json": (368, "lab.yml with januaryfunds_live, on 2 February", {"from": "2027-02-04"}),
    **{f"data/repair-{m}.json": (2, "queue.yml, the repair shop") for m in MILLS},
}
FULL, HEAVY = 80_000_000, 3_000_000          # bytes in one file: GitHub refuses 100 MB. Kilobytes in the whole repo: GitHub asks for less than 5 GB


def moment(x):
    t = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def age(then, now, trading=False):
    """In days. trading: Saturdays and Sundays don't count."""
    then = moment(then)
    out = (now - then).total_seconds() / 86400
    if trading:
        out -= sum((then.date() + timedelta(days=k)).weekday() > 4 for k in range(1, (now.date() - then.date()).days + 1))
    return out


class Look:
    def __init__(self, root, now):
        self.root, self.now, self.bad = root, now, []

    def read(self, f):
        return json.loads((self.root / f).read_text(encoding="utf-8"))

    def old(self, what, then, most, who, trading=False):
        """then: when it was last new, or None for never."""
        if then is None:
            self.bad.append(f"{what}: nothing there. Made by {who}")
        elif (a := age(then, self.now, trading)) > most:
            self.bad.append(f"{what}: last new on {str(then)[:10]}, {a:.0f} {'trading ' if trading else ''}days ago, and at most {most} are fine. Made by {who}")

    # ---- one look each
    def files(self):
        today = f"{self.now:%Y-%m-%d}"
        for f, (most, who, *more) in FILES.items():
            m = more[0] if more else {}
            if not m.get("from", "") <= today <= m.get("until", "9"):
                continue
            d = self.read(f) if (self.root / f).exists() else {}
            if not d.get("over"):                                     # a trial that has its answer isn't followed any more
                self.old(f, d.get("at"), most, who, m.get("trading", False))

    def prices(self):
        """The newest day on paper. The runs can go well for weeks on a price list that has stopped."""
        files = sorted((self.root / "data").glob("paper*.jsonl"), key=lambda f: int(f.name.split(".")[1]) if f.name.count(".") > 1 else 1)
        last = max((json.loads(x)["day"] for x in files[-1].read_text(encoding="utf-8").splitlines()[-5000:] if x.strip()), default=None) if files else None
        self.old("Prices on paper", last, 4, "run.yml, the step Trader", True)

    def weather(self):
        """Paper bets on heat, and what is written down every evening, subject by subject: one source's trouble is only printed."""
        self.old("Bets on tomorrow's heat", max((b["day"] for b in self.read("data/live-bets.json")), default=None), 3, "bets.yml, lab/live.py")
        said = {}
        for x in (self.root / "data/track.jsonl").read_text(encoding="utf-8").splitlines():
            x = json.loads(x)
            said[x["subject"]] = max(said.get(x["subject"], ""), x["at"])
        for s, trading in (("rain", False), ("heat", False), ("markets", True)):
            self.old(f"Written down before it happens, {s}", said.get(s), 3, "bets.yml, lab/track.py", trading)

    def kalshi(self):
        read = self.read("site/club.json").get("read")
        for idea, most in (("rain", 3), ("heat", 3), ("airports", 10), ("mortgages", 10)):
            if read is not None and f"{self.now:%Y-%m-%d}" >= "2027-01-12":
                self.old(f"Kalshi's questions about {idea}", read.get(idea), most, "bets.yml, lab/club.py")

    def scouts(self):
        self.old("Forecasts by the researcher", max((b["written"] for b in self.read("data/forecasts.json")), default=None), 3, "scout.yml, bets")
        labs = self.read("site/labs.json")
        for part in ("stocks", "bets"):
            self.old(f"Round of research, {part}", ((labs.get(part) or {}).get("round") or {}).get("at"), 7, "scout.yml. The line \"Last round: \" in the list of ideas")

    def recorder(self):
        """What isn't written down on the day is lost for good."""
        last = {}
        for f in sorted((self.root / "data").glob("record-*.jsonl.gz"))[-2:]:
            for x in gzip.decompress(f.read_bytes()).decode().splitlines():
                x = json.loads(x)
                last |= {k: x["at"] for k, v in x.items() if k != "at" and (k != "jobs" or len(v) >= 25)}
        for k in ("jobs", "apps", "ships", "flyers"):
            self.old(f"Written down today, {k}", last.get(k), 5, "record.yml, lab/recorder.py")

    def trials(self):
        """An idea on trial is asked again every four weeks. If that breaks it stays in line with a warning nobody reads. And whatever passes everything is attacked at once."""
        for f in sorted((self.root / "data").glob("lab-*.json")):
            x = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(x, dict) and x.get("follow") and not x.get("sealed"):
                self.old(f"On trial, {f.stem[4:]}", x["at"], 31, "queue.yml. Its last test probably broke")
        for m in MILLS:
            k, b = self.root / "data" / f"{m}.json", self.root / "data" / f"breaker-{m}.json"
            done = {x["name"] for x in self.read(b)} if b.exists() else set()
            for x in self.read(k) if k.exists() else []:
                if (x.get("hidden") or {}).get("ok") and x["name"] not in done:
                    self.old(f"Passed everything and was never attacked, {m}: {x['name']}", x["at"], 3, "queue.yml, the breaker")

    def bills(self):
        self.old("What government bills pay", max(self.read("data/bills.json"), default=None), 75, "skud/bills.py. The Treasury's page may have changed")

    def lives(self):
        if self.read("site/lives.json").get("trouble"):
            self.bad.append("The practice accounts stand still. Why is on the dashboard")

    def size(self):
        for d in ("data", "site"):
            self.bad += [f"{d}/{f.name}: {f.stat().st_size / 1e6:.0f} MB. GitHub refuses 100" for f in (self.root / d).glob("*") if f.is_file() and f.stat().st_size > FULL]

    LOOKS = (files, prices, weather, kalshi, scouts, recorder, trials, bills, lives, size)

    def all(self):
        for look in self.LOOKS:
            try:
                look(self)
            except Exception as e:                                    # a file that is gone or has another shape is news too, and must not hide the rest
                self.bad.append(f"{look.__name__}: couldn't be looked at, {type(e).__name__} {str(e)[:100]}")
        return self.bad


def repo():
    """How big the whole history is, in kilobytes."""
    q = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}", headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"})
    with urllib.request.urlopen(q, timeout=30) as f:
        return json.load(f)["size"]


def main():
    bad = Look(ROOT, datetime.now(timezone.utc)).all()
    if os.environ.get("GH_TOKEN") and (kb := repo()) > HEAVY:
        bad.append(f"The repo has grown to {kb / 1e6:.1f} GB. GitHub asks for less than 5. What grows is the history of the data branch")
    print("\n".join(f"::error::{b}" for b in bad) or "Everything is up to date")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
