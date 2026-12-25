"""Asks Alpaca and Tiingo whether they know your keys. python -m pc.check   Never shows a key."""
import contextlib
import io
import os
import urllib.error

from skud import alpaca


def try_alpaca(get=None):
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):                       # its own words are for GitHub's log
            alpaca.sign_in(*alpaca.keys(), **({"get": get} if get else {}))
    except alpaca.KeysRejected as e:
        return {"Alpaca keys missing": "missing", "Alpaca keys swapped": "the ID and the secret are swapped"}.get(str(e), "not accepted. Copy the ID and the secret again")
    except Exception as e:
        return f"couldn't ask ({type(e).__name__})"
    return "works"


def try_tiingo(get=alpaca.fetch):
    key = os.environ.get("TIINGO_KEY", "").strip()
    if not key:
        return "missing"
    try:
        get("https://api.tiingo.com/api/test", {"Authorization": f"Token {key}"}, tries=1)
    except urllib.error.HTTPError as e:
        return "not accepted. Copy the token again" if e.code in (401, 403) else "used up for this hour, so ask again later" if e.code == 429 else f"couldn't ask ({e.code})"
    except Exception as e:
        return f"couldn't ask ({type(e).__name__})"
    return "works"


if __name__ == "__main__":
    print("Alpaca:", try_alpaca())
    print("Tiingo:", try_tiingo())
