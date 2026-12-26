"""Signing in to Alpaca and asking for prices. Standard library only, so the hourly price check needs nothing installed.
Reads data only. Practice orders are sent from lives.py."""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


def fetch(url, headers, form=None, tries=8, wait=time.sleep):
    """Waits and asks again when Alpaca is busy or says to slow down. Any other refusal comes back at once."""
    data = urllib.parse.urlencode(form).encode() if form else None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, {"User-Agent": "skud/1.0", "Accept": "application/json", **headers}), timeout=60) as f:
                return json.load(f)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if getattr(e, "code", 429) not in (429, 500, 502, 503, 504) or k == tries - 1:
                raise
            wait(4 * (k + 1))


class KeysRejected(Exception):
    """Says what looks wrong without ever showing a key."""


def sign_in(key, secret, get=None):
    """Alpaca has two kinds of account. Trading accounts send the keys with each request. Broker accounts, sandbox or live,
    swap them for a token that lasts 15 minutes. Returns (price host, headers) for whichever kind these keys are."""
    get = get or fetch
    ways = [("https://data.alpaca.markets", {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}, None),
            ("https://data.sandbox.alpaca.markets", None, "https://authx.sandbox.alpaca.markets/v1/oauth2/token"),
            ("https://data.alpaca.markets", None, "https://authx.alpaca.markets/v1/oauth2/token")]
    basic = {"Authorization": "Basic " + base64.b64encode(f"{key}:{secret}".encode()).decode()}
    ways[2:2] = [("https://data.sandbox.alpaca.markets", basic, None)]          # broker keys from before tokens existed
    said = []
    for host, headers, login in ways:
        try:
            if login:
                t = get(login, {"Content-Type": "application/x-www-form-urlencoded"},
                        {"grant_type": "client_credentials", "client_id": key, "client_secret": secret})
                headers = {"Authorization": f"Bearer {t['access_token']}"}
            get(f"{host}/v2/stocks/bars?symbols=SPY&timeframe=1Day&start=2020-01-02&end=2020-01-10&feed=sip", headers)
            print("Prices from", host)
            return host, headers
        except urllib.error.HTTPError as e:
            if e.code not in (400, 401, 403, 404):
                raise
            try:                                        # Alpaca's own reason, if it gives one; never the keys
                why = json.loads(e.read()).get("message", "")[:80]
            except (ValueError, AttributeError):
                why = ""
            said.append(f"{login or host} answered {e.code} {why}".strip())
    print("; ".join(said))
    raise KeysRejected("Alpaca rejected the keys")


def keys():
    key, secret = ((os.environ.get(k) or "").strip().strip("\"'") for k in ("ALPACA_KEY_ID", "ALPACA_SECRET_KEY"))
    if not key or not secret:
        raise KeysRejected("Alpaca keys missing")
    if secret.startswith(("PK", "AK")) and not key.startswith(("PK", "AK")):
        raise KeysRejected("Alpaca keys swapped")
    return key, secret


def bars(get, host, headers, **q):
    """Every page of a bars request: {symbol: [bar, ...]}."""
    out, token, pages = {}, None, 0
    while True:
        page = get(f"{host}/v2/stocks/bars?" + urllib.parse.urlencode({"feed": "sip", "limit": 10000, **q, **({"page_token": token} if token else {})}), headers)
        pages += 1
        for s, b in (page.get("bars") or {}).items():
            out.setdefault(s, []).extend(b)
        token = page.get("next_page_token")
        if not token:
            return out, pages
