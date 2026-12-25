"""What Windows starts when you sign in, since it can't say which folder to start in."""
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent)
sys.path.insert(0, os.getcwd())
from pc.__main__ import main  # noqa: E402

main()
