"""Plain files in data/. The .jsonl files are append only, so nothing that failed can be quietly forgotten.

  attempts.jsonl  every strategy ever tested, with its research checks
  sealed.jsonl    every look at the sealed years
  paper.jsonl     one line per paper strategy per trading day, written before the next day's prices exist
  activity.jsonl  what each agent did
  state.json      idea queue, paper slots, lessons, who is working
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, root=ROOT / "data", page=ROOT / "site" / "data.json"):
        self.root, self.page = Path(root), Path(page)
        self.root.mkdir(parents=True, exist_ok=True)
        f = self.root / "state.json"
        self.state = json.loads(f.read_text()) if f.exists() else {"queue": [], "slots": {}, "retired": {}, "lessons": {}, "agents": {}, "round": 0}

    def read(self, name):
        f = self.root / f"{name}.jsonl"
        return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []

    def add(self, name, rows):
        with (self.root / f"{name}.jsonl").open("a") as f:
            for r in rows:
                f.write(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")

    def save(self):
        (self.root / "state.json").write_text(json.dumps(self.state, indent=1, sort_keys=True))

    def begin(self, agent, doing):
        self.state["agents"][agent] = {**self.state["agents"].get(agent, {}), "state": "working", "doing": doing, "since": now()}

    def finish(self, agent, did):
        self.state["agents"][agent] = {"state": "idle", "last": did, "at": now()}
        self.add("activity", [{"agent": agent, "did": did, "at": now()}])
