"""Can the Fed's calendar be read by machine? Prints dates only."""
from collections import Counter

from . import fedday as F


def main():
    index = F.read(F.PAST)
    print("LOOK index", len(index), index.count("fomchistorical"))
    now = F.read(F.NOW)
    k = now.find("fomc-meeting__month")
    print("LOOK now", len(now), " ".join(now[k - 200:k + 500].split()))
    at = F.meetings()
    print("LOOK years", sorted(Counter(d.year for d in at).items()))
    for y in sorted({d.year for d in at}):
        print("LOOK", y, " ".join(d.strftime("%m-%d") for d in at if d.year == y))


if __name__ == "__main__":
    main()
