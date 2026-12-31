"""Talks to Metaculus: which questions are open, and handing in an answer. Standard library only.

    python3 -m metac.talk look /tmp/q.json          open questions this bot hasn't answered, the ones that close first on top
    python3 -m metac.talk send /tmp/q.json /tmp/a.json   hands in, and leaves what may be public in site/metac.json
    python3 -m metac.talk settle                    looks up what became of the answered ones

The log on GitHub is public and other bots are still answering, so no forecast is ever printed or saved. Metaculus itself shows them once a question is over.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from skud.store import ROOT, now

from . import shape

API, SHOWN = "https://www.metaculus.com/api", ROOT / "site" / "metac.json"
# 33232: Spring 2027 FutureEval Bot Tournament, 25 January to 1 May 2027. Market Pulse asks about markets every quarter and lets programs win too. Its page for 2027 isn't there yet, and is used once it is.
# Not entered: Animal Futures (33016), because prizes need forecasts that stood for most of a tournament already half over on 30 December 2026. In all others programs can't win.
PLACES, PRACTICE = ("33232", "minibench", "market-pulse-27q1"), "bot-testing-area"
KINDS = ("binary", "multiple_choice", "numeric", "discrete")
DAY, ROUND = int(os.environ.get("METAC_DAY") or 15), 6                                              # each question is three long talks with Claude, on the plan that everything else runs on too


def call(path, body=None, wait=time.sleep):
    head = {"Authorization": f"Token {os.environ['METACULUS_TOKEN'].strip()}", "Accept": "application/json", "User-Agent": "skud-forecaster (+https://github.com/SmaranKudapa/skud)"}
    data = None if body is None else json.dumps(body).encode()
    if data:
        head["Content-Type"] = "application/json"
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, data, head), timeout=60) as r:
                t = r.read()
                return json.loads(t) if t.strip() else {}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit("::error::Metaculus refuses the key. Make a new one under Settings, My Forecasting Bots, and replace the secret METACULUS_TOKEN.")
            if e.code < 429 or k == 3:
                raise RuntimeError(f"Metaculus answered {e.code} to {path.split('?')[0]}: {e.read()[:200]!r}") from None
            wait(65 if e.code == 429 else 5 * (k + 1))
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == 3:
                raise
            wait(5 * (k + 1))


def stands(q, t=None):
    """Has this bot a forecast there that still counts? One that has run out doesn't."""
    last = (q.get("my_forecasts") or {}).get("latest") or {}
    return bool(last.get("forecast_values")) and not (last.get("end_time") and float(last["end_time"]) < (t or time.time()))


def read(post):
    """What is needed of each question of a post. A group keeps the rules that all its questions share in one place."""
    group, out = post.get("group_of_questions") or {}, []
    for q in [post["question"]] if post.get("question") else group.get("questions") or []:
        if q.get("status") != "open" or q.get("type") not in KINDS:
            continue
        both = lambda k, most: "\n\n".join(dict.fromkeys(x.strip() for x in (group.get(k), q.get(k)) if x and x.strip()))[:most]
        title = q.get("title") or q.get("label") or ""
        if group and post.get("title") and post["title"] not in title:
            title = f"{post['title']}: {q.get('label') or title}"
        x = {"id": q["id"], "post": post["id"], "title": title, "type": q["type"], "closes": q.get("actual_close_time") or q["scheduled_close_time"], "ends": q.get("scheduled_resolve_time"),
             "background": both("description", 6000), "rules": both("resolution_criteria", 6000), "small": both("fine_print", 4000), "mine": stands(q)}
        if q["type"] == "multiple_choice":
            x["options"] = list(q["options"])
        if q["type"] in ("numeric", "discrete"):
            x |= {"scaling": q["scaling"], "open_lower_bound": bool(q.get("open_lower_bound")), "open_upper_bound": bool(q.get("open_upper_bound")), "unit": q.get("unit") or ""}
        out.append(x)
    return out


def opened(place):
    want = urllib.parse.urlencode({"limit": 100, "tournaments": place, "statuses": "open", "include_description": "true"})
    return [q for post in call(f"/posts/?{want}")["results"] for q in read(post)]


def everywhere(places=PLACES):
    out = {}
    for p in places:
        try:
            out[p] = opened(p)
        except RuntimeError as e:                                                                # one that isn't there yet, or any more, must not stop the others
            print(f"{p}: {str(e)[:120]}")
    if not out:
        raise SystemExit("::error::Metaculus shows none of the tournaments")
    return out


def choose(found, done, t, day=DAY):
    """found: {place: questions}. The season before the practice rounds, then what closes first. Not more a day than the plan can bear, and nothing that closes before there is time to think."""
    today = sum(x["at"][:10] == t.strftime("%Y-%m-%d") for x in done)
    late = lambda q: (datetime.fromisoformat(q["closes"].replace("Z", "+00:00")) - t).total_seconds() < 25 * 60
    out, seen = [], {x["id"] for x in done}
    for place, qs in found.items():
        out += [{**q, "place": place} for q in sorted(qs, key=lambda q: q["closes"]) if not q["mine"] and q["id"] not in seen and not late(q)]
        seen |= {q["id"] for q in qs}
    return out[:max(0, min(ROUND, day - today))]


def look(to, practice=False):
    t, done = datetime.now(timezone.utc), json.loads(SHOWN.read_text(encoding="utf-8"))["done"] if SHOWN.exists() else []
    if practice:
        kinds = {}
        for q in opened(PRACTICE):
            kinds.setdefault(q["type"], {**q, "place": PRACTICE})
        out = list(kinds.values())
    else:
        out = choose(everywhere(), done, t)
    with open(to, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print(len(out), "to answer")
    return len(out)


def payload(q, a):
    """a: {"chance"} or {"chances"} or {"values"}, as think.py leaves it."""
    out = {"question": q["id"], "source": "api", "probability_yes": None, "probability_yes_per_category": None, "continuous_cdf": None}
    if q["type"] == "binary":
        out["probability_yes"] = min(max(float(a["chance"]), shape.LOW), shape.HIGH)
    elif q["type"] == "multiple_choice":
        if set(a["chances"]) != set(q["options"]) or abs(sum(a["chances"].values()) - 1) > 1e-6:
            raise ValueError("other answers than the question has")
        out["probability_yes_per_category"] = a["chances"]
    else:
        out["continuous_cdf"] = shape.ladder(a["chances"], q) if "chances" in a else shape.curve(a["values"], q)
    return out


def send(q, a):
    call("/questions/forecast/", [payload(q, a)])
    try:                                                                                         # the forecast stands from here on, so it must get into the log whatever becomes of the reasons
        call("/comments/create/", {"text": a["why"][:9000], "parent": None, "included_forecast": True, "is_private": True, "on_post": q["post"]})
    except (RuntimeError, OSError) as e:
        print(f"::warning::Question {q['post']} was answered, but the reasons weren't taken: {str(e)[:200]}")


def settle(book, t, ask=call, most=10):
    """What became of the answered questions: the answer and Metaculus's own score, both public by then. Each is asked for once a day at most. Says whether anything is new."""
    new, day = False, t.strftime("%Y-%m-%d")
    late = lambda x: datetime.fromisoformat(x["closes"].replace("Z", "+00:00")) < t
    for x in [x for x in book["done"] if x.get("result") is None and x.get("asked") != day and late(x)][:most]:
        try:
            post = ask(f"/posts/{x['post']}/")
        except RuntimeError as e:
            print(f"{x['post']}: {str(e)[:120]}")
            continue
        q = next((q for q in [post.get("question") or {}] + ((post.get("group_of_questions") or {}).get("questions") or []) if q.get("id") == x["id"]), {})
        x["asked"], new = day, True
        if q.get("resolution") is not None:
            marks = (q.get("my_forecasts") or {}).get("score_data") or {}
            x["result"], x["score"] = str(q["resolution"])[:80], next((round(float(marks[k]), 2) for k in ("spot_peer_score", "peer_score") if marks.get(k) is not None), None)
    return new


def main(args):
    if args[0] == "settle":
        book = json.loads(SHOWN.read_text(encoding="utf-8")) if SHOWN.exists() else {"done": []}
        if settle(book, datetime.now(timezone.utc)):
            SHOWN.write_text(json.dumps(book, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write("new=1\n")
        return
    if args[0] == "look":
        n = look(args[1], practice="practice" in args)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"n={n}\n")
        return
    qs, answers = (json.load(open(p, encoding="utf-8")) for p in args[1:3])
    book, bad = json.loads(SHOWN.read_text(encoding="utf-8")) if SHOWN.exists() else {"done": []}, 0
    for q in qs:
        a = answers.get(str(q["id"]))
        try:
            if not a:
                raise ValueError("no answer")
            send(q, a)
            book["done"].append({"id": q["id"], "post": q["post"], "title": q["title"], "type": q["type"], "place": q["place"], "at": now(), "closes": q["closes"]})
            print("handed in", q["post"])
        except (RuntimeError, ValueError, KeyError, OSError) as e:
            bad += 1
            print(f"::warning::Question {q['post']} wasn't answered: {type(e).__name__} {str(e)[:200]}")
    book |= {"at": now(), "done": book["done"][-600:]}
    SHOWN.parent.mkdir(exist_ok=True)
    SHOWN.write_text(json.dumps(book, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if bad and bad == len(qs):
        raise SystemExit("::error::Not one question could be answered")


if __name__ == "__main__":
    main(sys.argv[1:])
