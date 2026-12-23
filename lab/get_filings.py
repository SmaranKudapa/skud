"""Collects bosses' stock purchases from the SEC's quarterly files. Run it on your own computer: the SEC turns away GitHub's machines.

  python get_filings.py you@example.com

It needs only Python itself. It downloads about 44 files, one at a time, keeps just the purchases and the list of companies that filed,
and writes filings.json.gz next to this script. The big files are not kept. Stopping and starting again picks up where it left off.
The email goes to the SEC with each request, which is their rule for automated downloads. It is not written to the file.
"""
import csv
import gzip
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime
from pathlib import Path

OUT = Path(__file__).with_name("filings.json.gz")
URL = "https://www.sec.gov/files/{}/data/insider-transactions-data-sets/{}_form345.zip"       # the folder changed in mid 2026
LEAST = 10_000


def day(text):
    try:
        return datetime.strptime(text.strip().title(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return None


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def read_quarter(blob):
    """{"buys": [[company, ticker, filed, boss, dollars, price, trade day]], "seen": {ticker: year}}"""
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = {n.split("/")[-1].upper(): n for n in z.namelist()}

    def table(name):
        with z.open(names[name + ".TSV"]) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, "utf8", "replace"), delimiter="\t", quoting=csv.QUOTE_NONE):
                yield {(k or "").upper(): v or "" for k, v in row.items() if isinstance(v, str) or v is None}
    forms, seen = {}, {}
    for r in table("SUBMISSION"):
        ticker, filed = r["ISSUERTRADINGSYMBOL"].upper().strip().replace("-", "."), day(r["FILING_DATE"])
        if r["DOCUMENT_TYPE"].strip() == "4" and filed and re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", ticker) and ticker not in ("NONE", "NA", "N.A", "NULL"):
            forms[r["ACCESSION_NUMBER"]] = (r["ISSUERCIK"].lstrip("0"), ticker, filed)
            seen[ticker] = int(filed[:4])
    boss = {}
    for r in table("REPORTINGOWNER"):
        if re.search("OFFICER|DIRECTOR", r["RPTOWNER_RELATIONSHIP"].upper()):                  # a joint filing is one decision: keep one name
            a = r["ACCESSION_NUMBER"]
            boss[a] = min(boss.get(a, "~"), r["RPTOWNERCIK"])
    bought = {}
    for r in table("NONDERIV_TRANS"):
        a, price, shares = r["ACCESSION_NUMBER"], number(r["TRANS_PRICEPERSHARE"]), number(r["TRANS_SHARES"])
        if r["TRANS_CODE"] == "P" and r["TRANS_ACQUIRED_DISP_CD"] == "A" and a in forms and a in boss and price is not None and shares is not None:
            bought.setdefault(a, []).append((price * shares, price, r["TRANS_DATE"]))
    buys = []
    for a, t in bought.items():
        total, prices = sum(x[0] for x in t), sorted(x[1] for x in t)
        if total >= LEAST:
            n = len(prices)
            buys.append([*forms[a], boss[a], round(total), (prices[n // 2] + prices[(n - 1) // 2]) / 2, t[0][2]])
    return {"buys": sorted(buys, key=lambda b: (b[2], b[0], b[3])), "seen": seen}


def main(email, today=None, get=None, wait=0.5):
    today = today or date.today()
    who = {"User-Agent": f"Skud Research {email}", "Accept-Encoding": "gzip, deflate", "Host": "www.sec.gov"}

    def download(url):
        with urllib.request.urlopen(urllib.request.Request(url, headers=who), timeout=180) as r:
            b = r.read()
            return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
    get = get or download
    got = json.loads(gzip.decompress(OUT.read_bytes())) if OUT.exists() else {}
    want = ["2015q4"] + [f"{y}q{q}" for y in range(2016, today.year + 1) for q in (1, 2, 3, 4) if (y, 3 * q) < (today.year, today.month)]
    for tag in want:
        if tag in got:
            continue
        try:
            got[tag] = read_quarter(get(URL.format("structureddata" if tag < "2026q2" else "datastandardsinnovation", tag)))
        except urllib.error.HTTPError as e:
            if e.code == 404 and tag >= f"{today.year - 1}q4":
                print(tag, "isn't out yet")
                continue
            sys.exit(f"The SEC answered {e.code} for {tag}. Nothing is lost: wait ten minutes and run this again.")
        OUT.write_bytes(gzip.compress(json.dumps(got, separators=(",", ":")).encode(), mtime=0))
        print(f"{tag}: {len(got[tag]['buys'])} purchases by bosses, {len(got[tag]['seen'])} companies  ({len(got)} of {len(want)})", flush=True)
        time.sleep(wait)                                                                       # far under the SEC's 10 a second
    print("Done:", OUT)


if __name__ == "__main__":
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        sys.exit("Add your email so the SEC knows who is asking:  python get_filings.py you@example.com")
    main(sys.argv[1])
