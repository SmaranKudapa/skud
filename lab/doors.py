"""One small request to each data source, to see which ones let GitHub's computers in.   python -m lab.doors"""
import json
import time
import urllib.error
import urllib.request

WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)", "Accept": "application/json"}
DOORS = {
    "speculators": "https://publicreporting.cftc.gov/resource/6dca-aqww.json?$limit=2&cftc_contract_market_code=088691&$order=report_date_as_yyyy_mm_dd%20DESC",
    "speculators, first": "https://publicreporting.cftc.gov/resource/6dca-aqww.json?$select=cftc_contract_market_code,market_and_exchange_names,min(report_date_as_yyyy_mm_dd),max(report_date_as_yyyy_mm_dd),count(*)"
                          "&$group=cftc_contract_market_code,market_and_exchange_names&$where=cftc_contract_market_code%20in('088691','084691','067651','023651','002602','005602','001602','085692')&$limit=60",
    "reports, info": "https://huggingface.co/api/datasets/eloukas/edgar-corpus",
    "reports, files": "https://huggingface.co/api/datasets/eloukas/edgar-corpus/tree/main?recursive=true",
    "reports, search": "https://huggingface.co/api/datasets?search=edgar&sort=lastModified&direction=-1&limit=40",
    "reports, search 10-K": "https://huggingface.co/api/datasets?search=10-k&sort=downloads&direction=-1&limit=40",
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
