"""Mortgage rates again, with the months since the archive ended. The rules are in later.py."""
from . import later, mortgages

if __name__ == "__main__":
    later.two("mortgages_again", "Mortgage rates, with new months", mortgages, ["KX30YMORTW"])
