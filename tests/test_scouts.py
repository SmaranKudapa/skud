"""What a round of research may change."""
import importlib.util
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
