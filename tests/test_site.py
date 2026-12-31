"""The dashboard is one file without a build, so slips that a build would catch are caught here."""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parents[1]
PAGE = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_no_id_is_used_twice():
    ids = Counter(re.findall(r'\sid="([^"]+)"', PAGE))               # one id on two pages: the heading of the century mill stayed empty for days
    assert not [k for k, n in ids.items() if n > 1]
    assert set(re.findall(r"\$\('([\w-]+)'\)", PAGE)) <= set(ids)


def test_files_are_not_downloaded_again_and_again():
    assert "no-store" not in PAGE and "?'+Date.now()" not in PAGE


def test_competitions_are_in_order():
    for x in json.loads((ROOT / "site" / "comps.json").read_text(encoding="utf-8"))["list"]:
        days = [e[0] for e in x["events"]]
        assert days == sorted(days) and all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in days) and x["state"] in ("in", "wait", "you")
