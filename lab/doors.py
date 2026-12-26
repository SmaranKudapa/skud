"""Where does the Fed keep its older calendars? Prints links and headings only."""
import re
import urllib.parse

from . import fedday as F


def main():
    page = F.read(F.PAST)
    links = sorted(set(re.findall(r'href="([^"]*)"', page)))
    print("LOOK links", [u for u in links if re.search(r"histor|fomc|20[01]\d", u)][:80])
    for u in [u for u in links if re.search(r"histor", u) and u.endswith(".htm") and "fomc_historical.htm" not in u][:3]:
        u = urllib.parse.urljoin(F.PAST, u)
        p = F.read(u)
        print("LOOK page", u, len(p), sorted(set(re.findall(r'href="([^"]*(?:19|20)\d\d\.htm)"', p)))[:80])
        for v in sorted(set(re.findall(r'href="([^"]*historical20\d\d\.htm)"', p))):
            q = F.read(urllib.parse.urljoin(u, v))
            print("LOOK", v[-8:-4], re.findall(r"<h\d[^>]*>\s*([^<]*-\s*\d{4})\s*</h\d>", q), "read", [d.strftime("%m-%d") for d in F.old(q)])


if __name__ == "__main__":
    main()
