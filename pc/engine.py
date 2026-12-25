"""What the background program does while it is on. Every 20 seconds it asks: may I work, and is anything due?

  stocks    the same runs GitHub does, when one is due and GitHub isn't already doing it
  live      today's prices for the dashboard, every 10 minutes while the market is open
  collect   prediction market prices, every 15 minutes, kept on this computer
  nudge     starts GitHub's evening bets and other jobs when GitHub's own timer has missed them. The bets stay there, because their private record does

  practice  makes sure that GitHub is watching the news for the three practice accounts (skud/lives.py) while the market is open. Their keys are only on GitHub

It never starts anything while paused, on battery or during a full-screen game, unless told otherwise. It can't place orders or bets itself, and nothing in Skud can reach real money.
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("SKUD_HOME") or ROOT.parent)                       # settings, log and collected prices live next to the code, not in it
SETTINGS, LOG, REPO = HOME / "settings.json", HOME / "log.txt", "SmaranKudapa/skud"
KEYS = {"ALPACA_KEY_ID": "Alpaca key ID", "ALPACA_SECRET_KEY": "Alpaca secret key", "TIINGO_KEY": "Tiingo token"}
AGENTS = {"scout": "Thinking up ideas", "tester": "Testing ideas", "judge": "Judging", "trader": "Paper trading", "coach": "Learning from the results"}
BEAT, LIVE, COLLECT, LOOK, UPDATE, PRACTICE = 20 * 60, 10 * 60, 15 * 60, 10 * 60, 60 * 60, 20 * 60        # seconds
NUDGES = [("queue", 10, 45), ("watch", 15, 35), ("bets", 17, 5), ("record", 20, 10), ("bets", 21, 55), ("watch", 23, 5)]       # UTC. GitHub should have started these by then
LATE, SHORT = timedelta(hours=3), 15 * 60
QUIET = {"creationflags": 0x08000000 | 0x00000040} if os.name == "nt" else {}          # no window, and only when nothing else wants the processor


def utc():
    return datetime.now(timezone.utc)


def on_battery():
    if os.name != "nt":
        return False
    b = (ctypes.c_ubyte * 12)()
    return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(b))) and b[0] == 0


def full_screen():
    """True during a full-screen game, film or presentation, the way Windows itself decides to hold back notifications."""
    if os.name != "nt":
        return False
    s = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(s)) == 0 and s.value in (2, 3, 4)


def market_open(t):
    """Near enough in UTC: the hours the New York market can be open, summer or winter. Skud checks properly itself."""
    return t.weekday() < 5 and 13 <= t.hour < 22


def due_nudge(t, done):
    """The job GitHub should have started by now and that hasn't been looked at yet today."""
    for name, h, m in NUDGES:
        at = t.replace(hour=h, minute=m, second=0, microsecond=0)
        if at <= t < at + LATE and (name, h, at.date().isoformat()) not in done:
            return name, h, at
    return None


class Vault:
    """The keys, in Windows' own password store. They are only ever handed to Skud's own steps."""
    def __init__(self):
        import keyring
        self.k = keyring

    def get(self):
        return {n: self.k.get_password("Skud", n) or "" for n in KEYS}

    def put(self, name, value):
        self.k.set_password("Skud", name, value)


class Engine:
    def __init__(self, vault):
        self.vault, self.lock, self.stopping, self.child = vault, threading.Lock(), threading.Event(), None
        self.s = {"on": True, "until": None, "battery": True, "games": True, "ready": False, "last": {}} | (json.loads(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.exists() else {})
        self.fresh = lambda: None                                             # called when the program itself has a newer version
        self.doing, self.trouble, self.told, self.last, self.nudged, self.since = "Starting", None, None, {}, set(), None
        self.sh = self.find_sh()

    # ---- small things
    def find_sh(self):
        if os.name != "nt":
            return "sh"
        git = Path(shutil.which("git") or r"C:\Program Files\Git\cmd\git.exe").resolve()
        for up in git.parents:
            if (up / "bin" / "sh.exe").exists():
                return str(up / "bin" / "sh.exe")
        return "sh"

    def keep(self, **new):
        with self.lock:
            self.s.update(new)
            HOME.mkdir(parents=True, exist_ok=True)
            SETTINGS.write_text(json.dumps(self.s, indent=1), encoding="utf-8")

    def log(self, text):
        if LOG.exists() and LOG.stat().st_size > 2_000_000:
            LOG.replace(LOG.with_suffix(".old.txt"))
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%b %d %H:%M:%S}  {text.rstrip()}\n")

    def call(self, args, limit=1800, quiet=False, **env):
        """Runs one step quietly, logs what it says, and raises if it breaks."""
        base = {**os.environ, "PYTHONUTF8": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "SKUD_PC": "1"}
        self.child = subprocess.Popen(args, cwd=ROOT, env={**base, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **QUIET)
        try:
            out = self.child.communicate(timeout=limit)[0]
        except subprocess.TimeoutExpired:
            self.stop_child()
            raise RuntimeError("took too long")
        code, self.child = self.child.returncode, None
        if out.strip() and not quiet:
            self.log(out[-3000:])
        if code:
            raise RuntimeError(f"{Path(args[0]).stem} {' '.join(args[1:4])} ended with {code}")
        return out

    def stop_child(self):
        p = self.child
        if p and p.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, **QUIET)
            else:
                p.kill()

    def python(self, *what, **env):
        exe = Path(sys.executable)
        return self.call([str(exe.with_name("python.exe") if exe.name.lower() == "pythonw.exe" else exe), "-m", *what], **env)

    def says(self, *what, quiet=False, **env):
        """Runs a step that answers the way GitHub's steps do, as name=value lines in a file."""
        f = Path(tempfile.mkdtemp()) / "said"
        f.touch()
        self.python(*what, quiet=quiet, GITHUB_OUTPUT=str(f), **env)
        return dict(x.split("=", 1) for x in f.read_text(encoding="utf-8").split())

    def token(self):
        """The GitHub sign-in that Git already keeps on this computer. Used only to ask for this one repo's jobs."""
        r = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True, timeout=30,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}, **QUIET)
        return dict(x.split("=", 1) for x in r.stdout.splitlines() if "=" in x).get("password")

    def github(self, path, body=None):
        head = {"Accept": "application/vnd.github+json", "User-Agent": "skud"}
        if t := self.token():
            head["Authorization"] = f"Bearer {t}"
        q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/actions/workflows/{path}", None if body is None else json.dumps(body).encode(), head)
        with urllib.request.urlopen(q, timeout=30) as r:
            x = r.read()
        return json.loads(x) if x else {}

    # ---- may I?
    def held(self):
        """Why nothing may start now, or None."""
        if self.s["until"] and time.time() >= self.s["until"]:
            self.keep(on=True, until=None)
        if not self.s["on"]:
            return "Paused" + (f" until {datetime.fromtimestamp(self.s['until']):%H:%M}" if self.s["until"] else "")
        if not all(self.vault.get().values()):
            return "Waiting for your keys"
        if self.s["battery"] and on_battery():
            return "Resting while on battery"
        if self.s["games"] and full_screen():
            return "Resting while something is full screen"
        return None

    def every(self, what, seconds):
        if time.time() - self.last.get(what, 0) < seconds:
            return False
        self.last[what] = time.time()
        return True

    def beat(self, on, running=False):
        """Tells GitHub whether this computer is doing the runs."""
        (ROOT / "site" / "pc.json").write_text(json.dumps({"on": on, "running": running, "ready": self.s["ready"], "at": utc().strftime("%Y-%m-%dT%H:%M:%SZ")}), encoding="utf-8")
        self.call([self.sh, "pc/put.sh", "Computer", "site/pc.json"], 120)
        self.told, self.last["beat"] = on, time.time()

    # ---- the jobs
    def update(self):
        """The newest code, so that this computer and GitHub always do the same thing. This folder is Skud's own, so nothing of yours is overwritten."""
        old = self.call(["git", "rev-parse", "HEAD"], 30, quiet=True).strip()
        before, mine = (ROOT / "requirements.txt").read_bytes(), self.call(["git", "rev-parse", "HEAD:pc"], 30, quiet=True)
        self.call(["git", "fetch", "-q", "origin", "main"], 120)
        self.call(["git", "reset", "-q", "--hard", "origin/main"], 120)
        if (ROOT / "requirements.txt").read_bytes() != before:
            self.call(["uv", "pip", "install", "-q", "--python", sys.executable, "-r", "requirements.txt"], 1200)
        if self.call(["git", "rev-parse", "HEAD:pc"], 30, quiet=True) != mine:
            try:                                                               # a version that can't start mustn't replace one that works
                self.python("compileall", "-q", "pc", "skud")
                self.python("pc", "--try")
            except RuntimeError:
                self.call(["git", "reset", "-q", "--hard", old], 120)
                return self.log("The new version doesn't start, so this one stays")
            self.log("Skud has a new version, starting it")
            self.stopping.set()
            self.fresh()

    def check(self):
        """What Alpaca and Tiingo say about the saved keys. Works while resting too, and next to a running job."""
        exe = Path(sys.executable)
        r = subprocess.run([str(exe.with_name("python.exe") if exe.name.lower() == "pythonw.exe" else exe), "-m", "pc.check"], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1", **self.vault.get()},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=120, **QUIET)
        said = r.stdout.strip() or "The check itself broke"
        self.log("Keys checked. " + said.replace("\n", " | "))
        return said

    def unlock(self):
        for f in (ROOT / ".git").glob("*.lock"):                              # left behind when a step was stopped halfway
            f.unlink(missing_ok=True)

    def load(self):
        for f in (ROOT / "data").glob("*"):                                   # leftovers of a run that broke must not be mixed in
            if f.is_file():
                f.unlink()
        self.call([self.sh, "load.sh"], 180)

    def stocks(self):
        keys = self.vault.get()
        self.load()
        go, ready = self.says("skud.due", quiet=True).get("go") == "yes", self.s["ready"] and (ROOT / "cache" / "history.json").exists()
        if go if ready else self.every("older", 3700):                         # also before every run, in case a new name was added to the list
            ready = self.says("skud.tiingo", TIINGO_KEY=keys["TIINGO_KEY"]).get("ready") == "yes"
            if ready != self.s["ready"]:
                self.keep(ready=ready)
                self.beat(True)
        if not self.s["ready"] or not go:
            return
        if any(self.github(f"run.yml/runs?per_page=1&status={s}").get("total_count") for s in ("in_progress", "queued")):
            return self.log("GitHub is already doing this one")
        self.beat(True, running=True)
        shared = Path(tempfile.gettempdir()) / "skud-prices.pkl"
        shared.unlink(missing_ok=True)
        try:
            for who, words in AGENTS.items():
                self.doing = words
                if who == "coach":
                    self.runs_page()
                self.python("skud.run", who, **keys)
                self.call([self.sh, "save.sh", who.capitalize()], 180)
            self.keep(last={**self.s["last"], "stocks": time.time()})
        except Exception:
            if not self.stopping.is_set():
                try:
                    self.python("skud.run", "stopped")
                    self.call([self.sh, "save.sh", "Stopped"], 180)
                except RuntimeError:
                    pass                                                       # save.sh refuses when GitHub has done the run meanwhile, for example while this computer slept
            raise
        finally:
            shared.unlink(missing_ok=True)
            if not self.stopping.is_set():
                self.beat(True)

    def runs_page(self):
        """How GitHub's own jobs went, for the Health tab. Without it that page would only be fresh after GitHub's runs."""
        try:
            self.python("skud.health", GITHUB_TOKEN=self.token() or "", GITHUB_REPOSITORY=REPO)
        except Exception as e:
            self.log(f"No news about GitHub's jobs ({type(e).__name__})")

    def live(self):
        keys = self.vault.get()
        self.load()
        self.python("skud.tick", **keys)
        self.call([self.sh, "pc/put.sh", "Live prices", "site/live.json"], 180)          # only this file, in case GitHub is in the middle of a run
        self.keep(last={**self.s["last"], "live": time.time()})

    def collect(self):
        self.python("pc.collect", str(HOME / "prices"))
        self.keep(last={**self.s["last"], "collect": time.time()})

    def nudge(self, name, h, at):
        """Starts a GitHub job that its own timer missed."""
        self.nudged.add((name, h, at.date().isoformat()))                      # once is enough, even if GitHub refuses
        runs = self.github(f"{name}.yml/runs?per_page=10&branch=main").get("workflow_runs", [])
        if not any(r["status"] != "completed" or r["created_at"] >= (at - timedelta(minutes=70)).strftime("%Y-%m-%dT%H:%M:%SZ") for r in runs):
            self.github(f"{name}.yml/dispatches", {"ref": "main"})
            self.log(f"Started {name} on GitHub, its timer had missed it")

    def practice(self):
        """GitHub's timer skips too much for something that has an hour to do its job in."""
        runs = self.github("lives.yml/runs?per_page=5&branch=main").get("workflow_runs", [])
        calm = bool(runs) and runs[0]["conclusion"] == "success"               # it looked and had nothing to do, as on a holiday
        since = (utc() - timedelta(minutes=55 if calm else 18)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not any(r["status"] != "completed" or r["created_at"] >= since for r in runs):
            self.github("lives.yml/dispatches", {"ref": "main"})

    def step(self):
        why = self.held()
        if why:
            self.doing = why
            self.since = self.since or time.time()
            short = self.s["on"] and time.time() - self.since < SHORT           # a video or a minute unplugged isn't worth telling GitHub
            if self.told is not False and not short and all(self.vault.get().values()):
                self.beat(False)
            return
        self.since, t = None, utc()
        if self.told is not True or self.every("beat", BEAT):
            self.doing = "Telling GitHub this computer is on"
            self.beat(True)
        for name, seconds, may, job, words in (("update", UPDATE, True, self.update, "Getting the newest code"), ("collect", COLLECT, True, self.collect, "Writing down prediction prices"),
                                               ("live", LIVE, market_open(t), self.live, "Checking today's prices"), ("practice", PRACTICE, market_open(t), self.practice, "Looking after the practice accounts"), ("stocks", LOOK, True, self.stocks, "Seeing if a stock run is due")):
            if may and self.every(name, seconds):
                self.doing = words
                job()
                if self.stopping.is_set() or self.held():
                    return
        n = due_nudge(utc(), self.nudged)
        if n:
            self.doing = "Checking GitHub's jobs"
            self.nudge(*n)
        self.doing, self.trouble = "Waiting for the next job", None

    def run(self):
        self.log("Started")
        self.unlock()
        while not self.stopping.is_set():
            try:
                self.step()
            except Exception as e:                                             # say so, wait, carry on
                self.trouble, self.doing = f"{type(e).__name__}: {e}"[:160], "Something went wrong. Trying again soon"
                self.log(self.trouble)
                self.stopping.wait(60)
            self.stopping.wait(20)

    def leave(self):
        """Stops at once and hands over to GitHub."""
        self.stopping.set()
        self.stop_child()
        try:
            self.unlock()
            if self.told:
                self.beat(False)
        except Exception as e:
            self.log(f"Couldn't tell GitHub: {e}")
        self.log("Closed")
