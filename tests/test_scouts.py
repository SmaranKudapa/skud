"""What a round of research may change."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("allowed", Path(__file__).resolve().parents[1] / ".github/scouts/allowed.py")
allowed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(allowed)


@pytest.mark.parametrize("row", [("000000", "100644", "A", "lab/new_idea.py"), ("100644", "100644", "M", "lab/broken.py"), ("100644", "100644", "M", "lab/ideas.md"), ("100644", "100644", "M", "tests/test_lab.py")])
def test_fine(row):
    assert not allowed.wrong([row], {"broken"})


@pytest.mark.parametrize("row", [("100644", "100644", "M", "lab/bets.py"), ("100644", "100644", "M", "skud/lives.py"), ("100755", "100755", "M", "pc/put.sh"), ("000000", "100755", "A", "lab/x.py"), ("000000", "120000", "A", "lab/y.py"),
                                 ("000000", "100644", "A", ".github/workflows/z.yml"), ("100644", "000000", "D", "lab/ideas.md"), ("000000", "100644", "A", "lab/sub/z.py"), ("000000", "100644", "A", "lab/__main__.py"), ("100644", "100644", "M", "lab/line.py")])
def test_refused(row):
    assert allowed.wrong([row], {"broken"})


# ---------- what is there stays as it was

TESTS = "from lab import proof as P\nX = 1\ndef helper():\n    return 1\ndef test_a():\n    assert P.SURE == 100\ndef test_stuck():\n    assert stuck.x == 1\n"


def bad(path, old, new, waiting=frozenset({"stuck"}), root=Path("nowhere")):
    return allowed.kept(path, old, new, waiting, root)


def test_tests_can_be_added_but_not_made_easier():
    f = "tests/test_lab.py"
    assert not bad(f, TESTS, TESTS.replace("import proof as P", "import (new, proof as P)") + "Y = 2\ndef test_new():\n    pass\n")
    assert not bad(f, TESTS, TESTS.replace("x == 1", "x == 2"))                      # belongs to an idea that is still waiting
    for new in (TESTS.replace("== 100", ">= 1"), TESTS.replace("def test_a", "def _a"), TESTS + "def test_a():\n    pass\n", TESTS.replace("return 1", "return 2"), TESTS.replace("proof as P", "easy as P"),
                TESTS + "pytestmark = 1\n", TESTS + "P.SURE = 1\n", TESTS + "X = 2\n", TESTS + "@pytest.fixture(autouse=True)\ndef z():\n    pass\n", TESTS + "def ("):
        assert bad(f, TESTS, new), new


def test_lines_that_have_run_stay(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/fundmill.json").write_text('[{"name": "a"}, {"name": "b", "broke": "x"}]')
    old = "# head\na | spy | r > 1\nb | spy | r > 2\nc | spy | r > 3\n"
    assert not bad("lab/fundmill.txt", old, old.replace("r > 2", "r > 9").replace("r > 3", "r > 8") + "d | spy | r\n", root=tmp_path)
    assert bad("lab/fundmill.txt", old, old.replace("r > 1", "r > 9"), root=tmp_path) and bad("lab/fundmill.txt", old, "", root=tmp_path) and bad("lab/mill.txt", old, "", root=tmp_path)
    assert not bad("lab/queue.txt", "done\nstuck\n", "done\nnew\n") and bad("lab/queue.txt", "done\nstuck\n", "stuck\n")


def test_the_ledger_and_the_kinds_only_grow():
    e = {"id": "a", "lab": "bets", "kind": "k", "data": ["kalshi"], "looks": [["2025-01", "2025-06", "known"]]}
    book = lambda *x: json.dumps({"entries": list(x)})
    assert not bad("lab/ledger.json", book(e), book({**e, "id": "b"}, {**e, "looks": [*e["looks"], ["2025-07", "2026-01", "opened"]]}))
    assert bad("lab/ledger.json", book(e), book()) and bad("lab/ledger.json", book(e), book({**e, "looks": []})) and bad("lab/ledger.json", book(e), "{")
    assert not bad("lab/families.json", '{"bets": {"k": ["a"]}}', '{"bets": {"k": [], "z": ["a", "b"]}}') and bad("lab/families.json", '{"bets": {"k": ["a"]}}', '{"bets": {"k": ["b"]}}')


def test_an_experiment_keeps_its_rules_and_leaves_the_judges_alone():
    old = '"""Rule: 8 cents."""\nfrom . import bets as B, fresh as F\nx = 1 / 0\n'
    assert not bad("lab/stuck.py", old, old.replace("1 / 0", "1")) and bad("lab/stuck.py", old, old.replace("8 cents", "2 cents"))
    assert not bad("lab/new.py", None, old + "B.MARKETS, B.HOURS = 1, 2\nd = {}\nd['a'] = 1\n")
    for line in ("F.SORT = .5", "F.PROOF, y = 1, 2", "F.STAKES[0] = 1", "setattr(F, 'SORT', 1)", "F.SORT += 1", "def f():\n    F.prove = None"):
        assert bad("lab/new.py", None, old + line + "\n"), line


def test_the_line_about_the_last_round_is_found_however_it_begins():
    from lab import coach
    for line in ("Last round: 2027-01-02. No test.", "Last round: 2027-01-02, the twelfth of the day. No test."):
        assert coach.notes(line + "\nLast round: 2027-01-01. Older.\n")["round"] == {"at": "2027-01-02", "text": "No test."}


def test_the_usual_shape_of_an_experiment_is_let_through():
    for f in ("mortgages", "colder", "thirds_again", "tugofwar", "inplay", "stale", "reviews", "earnings"):
        assert not bad(f"lab/{f}.py", None, (Path(__file__).resolve().parents[1] / "lab" / f"{f}.py").read_text(encoding="utf-8")), f
