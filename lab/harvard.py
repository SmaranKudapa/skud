"""The Layline insider trading dataset (Balogh 2023), an open copy of the same SEC filings kept on Harvard Dataverse.

  python -m lab.harvard     prints what is there: licence, version, dates and file sizes. Downloads nothing.
"""
import json
import urllib.request

DOI = "doi:10.7910/DVN/VH6GVH"
API = "https://dataverse.harvard.edu/api"
WHO = {"User-Agent": "Skud Research (github.com/SmaranKudapa/skud)"}


def about():
    with urllib.request.urlopen(urllib.request.Request(f"{API}/datasets/:persistentId/versions/:latest-published?persistentId={DOI}", headers=WHO), timeout=60) as r:
        return json.loads(r.read())["data"]


if __name__ == "__main__":
    d = about()
    print({k: d.get(k) for k in ("versionNumber", "versionMinorNumber", "versionState", "releaseTime", "lastUpdateTime", "license", "termsOfUse", "termsOfAccess", "fileAccessRequest")})
    for f in d["files"]:
        x = f["dataFile"]
        print(x["id"], f.get("directoryLabel", ""), x["filename"], round(x["filesize"] / 1e6, 1), "MB", x.get("publicationDate"), "restricted" if f.get("restricted") else "open", x.get("md5"), (f.get("description") or "")[:120])
