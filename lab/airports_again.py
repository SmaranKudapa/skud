"""Airport passengers again, with the months since the archive ended. The rules are in later.py."""
from . import airports, later

if __name__ == "__main__":
    later.two("airports_again", "Airport passengers, with new months", airports, ["KXTSAW"])
