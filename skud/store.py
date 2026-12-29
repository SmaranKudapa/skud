"""Plain files in data/. The .jsonl files are append only, so nothing that failed can be quietly forgotten.

  attempts.jsonl  every strategy ever tested, with its checks and the cause of its failure
  sealed.jsonl    every look at the sealed years
  paper.jsonl     one line per paper strategy per trading day, written before the next day's prices exist
  activity.jsonl  what each agent did
  lessons.jsonl   what went wrong or right on paper, and what is being tried because of it
  errors.jsonl    anything that broke
  state.json      idea queue, paper slots, repairs to try, who is working
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMAT = 2


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


FULL = 50_000_000            # bytes


class Store:
    def __init__(self, root=ROOT / "data", page=ROOT / "site" / "data.json"):
        self.root, self.page = Path(root), Path(page)
        self.root.mkdir(parents=True, exist_ok=True)
        f = self.root / "state.json"
        self.state = json.loads(f.read_text()) if f.exists() else {}
        if self.state.get("format") != FORMAT:                # a new format starts its paper slots over; the old files stay
            self.state = {"format": FORMAT, "queue": [], "slots": {}, "gone": {}, "repairs": [], "agents": self.state.get("agents", {}),
                          "round": self.state.get("round", 0), "learning": {}, "prices": {}}

    def files(self, name):
        """name.jsonl, then name.2.jsonl and so on: GitHub refuses files over 100 MB, so a full one is followed by a new one."""
        out = [self.root / f"{name}.jsonl"]
        while (nxt := self.root / f"{name}.{len(out) + 1}.jsonl").exists():
            out.append(nxt)
        return [f for f in out if f.exists()]

    def read(self, name):
        return [json.loads(x) for f in self.files(name) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]

    def add(self, name, rows):
        old = self.files(name)
        full = old and old[-1].stat().st_size > FULL
        with (self.root / f"{name}.{len(old) + 1}.jsonl" if full else old[-1] if old else self.root / f"{name}.jsonl").open("a") as f:
            for r in rows:
                f.write(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")

    def save(self):
        (self.root / "state.json").write_text(json.dumps(self.state, indent=1, sort_keys=True))

    def begin(self, agent, doing):
        self.state["agents"][agent] = {**self.state["agents"].get(agent, {}), "state": "working", "doing": doing, "since": now()}

    def finish(self, agent, did):
        self.state["agents"][agent] = {"state": "idle", "last": did, "at": now()}
        self.add("activity", [{"agent": agent, "did": did, "at": now()}])

    def broke(self, agent, what):
        self.state["agents"][agent] = {"state": "stopped", "doing": what[:120], "since": now()}
        self.add("errors", [{"agent": agent, "what": what[:300], "at": now()}])
