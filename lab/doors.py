"""One small request to each data source, to see which ones let GitHub's computers in.   python -m lab.doors"""
import json
import time
import urllib.error
import urllib.request

WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)", "Accept": "application/json"}
DOORS = {
    "catalogue": "https://huggingface.co/api/datasets/open-edgar-sec/filing-catalog",
    "catalogue files": "https://huggingface.co/api/datasets/open-edgar-sec/filing-catalog/tree/main?recursive=true",
    "catalogue rows": "https://datasets-server.huggingface.co/first-rows?dataset=open-edgar-sec%2Ffiling-catalog&config=default&split=train",
    "catalogue splits": "https://datasets-server.huggingface.co/splits?dataset=open-edgar-sec%2Ffiling-catalog",
    "same people": "https://huggingface.co/api/datasets?author=open-edgar-sec&full=false",
    "8-K": "https://huggingface.co/api/datasets?search=8-k&sort=downloads&direction=-1&limit=25",
    "earnings": "https://huggingface.co/api/datasets?search=earnings&sort=downloads&direction=-1&limit=30",
    "a yearly report": "https://datasets-server.huggingface.co/first-rows?dataset=eloukas%2Fedgar-corpus&config=year_2018&split=test",
}


if __name__ == "__main__":
    for name, url in DOORS.items():
        t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=90) as r:
                b = r.read()
            print(f"OPEN   {name}: {len(b)} bytes in {time.time() - t:.1f}s", json.dumps(json.loads(b))[:6000])
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            print(f"CLOSED {name}: {e}")
