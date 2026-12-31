"""Is this all that a round of research may change? Looks at what is staged against HEAD, before anything a researcher wrote is run or pushed. Standard library only.

A researcher reads the open web, so its work is treated as if a stranger had sent it: only the files that a round needs, no scripts, no links, nothing that judges the results.

And what is already there stays as it was (kept): a test can't be made easier, a rule that has run can't be reworded or taken out, an idea's rules can't change while its crash is mended, and
an experiment can't reach into the judges and change their numbers for itself. This was added on 31 December 2026: until then only the names of the files were looked at."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

NOTES = {"lab/families.json", "lab/ledger.json", "lab/queue.txt", "lab/queue-stocks.txt", "lab/ideas.md", "lab/ideas-stocks.md", "lab/competitions.md", "lab/mill.txt", "lab/fundmill.txt", "lab/askmill.txt", "lab/gamemill.txt", "lab/pickmill.txt", "lab/oddsmill.txt", "lab/centurymill.txt", "lab/signalmill.txt", "lab/places.md", "tests/test_lab.py"}


def wrong(rows, waiting):
    """rows: (old mode, new mode, what happened, path). waiting: ideas in line that have no result yet."""
    out = []
    for old, new, did, path in rows:
        m = re.fullmatch(r"lab/([a-z][a-z0-9_]{1,40})\.py", path)
        if new != "100644" or did not in ("A", "M"):
            out.append(f"{path}: only plain files may be added or changed")
        elif not (path in NOTES and did == "M" or m and (did == "A" or m[1] in waiting)):
            out.append(f"{path}: not a file that a round may change")
    return out


def tests_kept(old, new, waiting):
    """Every test and helper that was there is still there, word for word. Only a test of an idea that is still waiting may change."""
    a, b, out = ast.parse(old), ast.parse(new), []
    named = lambda t: [n for n in t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    said, names = {}, [n.name for n in named(b)]
    for n in named(b):
        said.setdefault(n.name, ast.dump(n))
    for n in named(a):
        free = any(re.search(rf"\b{w}\.", ast.unparse(n)) for w in waiting)
        if not free and said.get(n.name) != ast.dump(n):
            out.append(f"the test or helper {n.name} was changed or taken out")
    out += [f"{x} is there twice, so only the last one counts" for x in sorted({x for x in names if names.count(x) > 1})]
    bound = lambda t: {(x.asname or x.name.split(".")[0]): f"{getattr(n, 'module', '')}.{x.name}" for n in t.body if isinstance(n, (ast.Import, ast.ImportFrom)) for x in n.names}
    was, now = bound(a), bound(b)
    out += [f"{k} no longer means {v}" for k, v in was.items() if now.get(k) != v]
    before = {ast.dump(n) for n in a.body}
    taken = {*was, *names, *(t.id for n in a.body if isinstance(n, ast.Assign) for x in n.targets for t in ast.walk(x) if isinstance(t, ast.Name))}
    for n in b.body:
        if ast.dump(n) in before or isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            continue
        plain = isinstance(n, ast.Assign) and all(isinstance(t, ast.Name) and t.id != "pytestmark" and t.id not in taken for t in n.targets)
        if not plain:
            out.append(f"line {n.lineno}: only imports, tests and plain names may be added")
    if new.count("autouse") > old.count("autouse"):
        out.append("nothing may be added that works on every test by itself")
    return out


def rules_kept(old, new, ran):
    """The lines of a mill or a queue. ran: the names that have a result. Those lines stay, word for word."""
    rows = lambda t: [x.strip() for x in t.splitlines() if x.strip() and not x.startswith("#")]
    have = set(rows(new))
    return [f"the line {x.split('|')[0].strip()} has run, so it can't be changed or taken out" for x in rows(old) if x.split("|")[0].strip() in ran and x not in have]


def ledger_kept(old, new):
    """A look at data can be added, never taken back."""
    out, now = [], {e["id"]: e for e in json.loads(new)["entries"]}
    for e in json.loads(old)["entries"]:
        x = now.get(e["id"], {"looks": []})
        if any(e.get(k) != x.get(k) for k in ("lab", "kind", "data")) or any(k not in x["looks"] for k in e["looks"]) or x.get("n", 1) < e.get("n", 1):
            out.append(f"the line of {e['id']} says less than before")
    return out


def families_kept(old, new):
    ids = lambda t: {(lab, i) for lab, kinds in json.loads(t).items() for v in kinds.values() for i in v}
    return [f"{i} is missing" for _, i in sorted(ids(old) - ids(new))]


def experiment_kept(old, new):
    """old: None for a new one. Rules are in the docstring, so a mended crash leaves that alone. And no experiment sets anything in a file it imports."""
    tree, out = ast.parse(new), []
    if old is not None and ast.get_docstring(ast.parse(old)) != ast.get_docstring(tree):
        out.append("its rules were written down before it ran and can't change now. A changed idea gets a new name")
    foreign = {(x.asname or x.name.split(".")[0]) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for x in n.names}

    def root(t):
        if isinstance(t, ast.Attribute) and t.attr in ("MARKETS", "HOURS"):      # bets.py's names for the two files of prices, which newer months lend out for a moment
            return None
        while isinstance(t, (ast.Attribute, ast.Subscript)):
            t = t.value
        return t.id if isinstance(t, ast.Name) else None
    for n in ast.walk(tree):
        aims = n.targets if isinstance(n, (ast.Assign, ast.Delete)) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else []
        aims = [y for t in aims for y in (t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t])]
        if any(isinstance(t, (ast.Attribute, ast.Subscript)) and root(t) in foreign for t in aims) or isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("setattr", "delattr", "exec", "eval", "globals", "vars"):
            out.append(f"line {n.lineno}: it changes something in another file")
    return out


def results(root, name):
    f = root / "data" / f"{name}.json"
    return {x["name"] for x in json.loads(f.read_text(encoding="utf-8")) if "broke" not in x} if f.exists() else None


def kept(path, old, new, waiting, root):
    """What is wrong with one changed file, in words. old: None if it is new."""
    try:
        if path == "tests/test_lab.py":
            out = tests_kept(old, new, waiting)
        elif path.startswith("lab/queue"):
            out = rules_kept(old, new, {x.strip() for x in old.splitlines()} - waiting)
        elif path.endswith("mill.txt"):
            ran = results(root, Path(path).stem)
            out = rules_kept(old, new, {x.split("|")[0].strip() for x in old.splitlines()} if ran is None else ran)      # no results here: every line counts as run
        elif path == "lab/ledger.json":
            out = ledger_kept(old, new)
        elif path == "lab/families.json":
            out = families_kept(old, new)
        elif path.endswith(".py"):
            out = experiment_kept(old, new)
        else:
            out = []
    except (SyntaxError, ValueError, KeyError, TypeError, AttributeError) as e:
        out = [f"can't be read: {type(e).__name__} {str(e)[:80]}"]
    return [f"{path}: {x}" for x in out]


def staged():
    raw = subprocess.run(["git", "diff", "--cached", "--raw", "--no-renames", "-z", "HEAD"], check=True, capture_output=True, text=True).stdout.split("\0")
    return [(*[(p := a[1:].split())[i] for i in (0, 1)], p[4], b) for a, b in zip(raw[::2], raw[1::2])]


def waiting(root):
    """Ideas in line without a result. Read from main itself, and nothing of the round is imported: this also runs where the repo can be written to."""
    lines = [x.strip() for f in ("lab/queue.txt", "lab/queue-stocks.txt") for x in subprocess.run(["git", "show", f"HEAD:{f}"], check=True, capture_output=True, text=True, cwd=root).stdout.splitlines()]
    return {x for x in lines if re.fullmatch(r"[a-z][a-z0-9_]*", x) and not (root / "data" / f"lab-{x}.json").exists()}


def main():
    root, rows = Path(__file__).resolve().parents[2], staged()
    line = waiting(root)
    bad = wrong(rows, line)
    if not bad:                                      # only plain files that a round may change are opened
        show = lambda at: subprocess.run(["git", "show", at], check=True, capture_output=True, cwd=root).stdout.decode("utf-8", "replace")
        for _, _, did, path in rows:
            bad += kept(path, None if did == "A" else show(f"HEAD:{path}"), show(f":{path}"), line, root)
    size = len(subprocess.run(["git", "diff", "--cached", "HEAD"], check=True, capture_output=True).stdout)
    if size > 400_000:
        bad.append(f"{size} bytes is too much for one round")
    print("\n".join(bad) or f"{len(rows)} files, all fine")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
