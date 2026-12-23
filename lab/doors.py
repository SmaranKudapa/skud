"""One small request to each data source, to see which ones let GitHub's computers in.   python -m lab.doors"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)", "Accept": "application/json"}
ASK = 'SELECT ?t ?a WHERE { ?c p:P414 ?s . ?s ps:P414 wd:Q13677 ; pq:P249 ?t . ?a schema:about ?c ; schema:isPartOf <https://en.wikipedia.org/> } LIMIT 5'
DOORS = {
    "wikipedia views": "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Apple_Inc./daily/20150701/20150710",
    "wikidata tickers": "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(ASK),
    "nasa weather": "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M&community=RE&longitude=-87.65&latitude=41.85&start=20040101&end=20040110&format=JSON",
    "nasa crops dates": "https://modis.ornl.gov/rst/api/v1/MOD13Q1/dates?latitude=42.0&longitude=-93.5",
    "nasa crops": "https://modis.ornl.gov/rst/api/v1/MOD13Q1/subset?latitude=42.0&longitude=-93.5&band=250m_16_days_NDVI&startDate=A2012177&endDate=A2012257&kmAboveBelow=1&kmLeftRight=1",
}


if __name__ == "__main__":
    for name, url in DOORS.items():
        t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=90) as r:
                b = r.read()
            print(f"OPEN   {name}: {len(b)} bytes in {time.time() - t:.1f}s", json.dumps(json.loads(b))[:700])
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            print(f"CLOSED {name}: {e}")
