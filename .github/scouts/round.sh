#!/bin/bash
# One round of research. Leaves a patch, the forecasts and the report in /tmp/round. Prints none of what the researcher saw or did, because these logs are public.
set -euo pipefail
unset ANTHROPIC_API_KEY
mkdir -p /tmp/scout /tmp/round
if [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then echo "::error::The secret CLAUDE_CODE_OAUTH_TOKEN is missing"; exit 1; fi
if [ "${TRY:-}" = true ]; then
  ask='Run these three commands one after the other with the Bash tool and answer with exactly three words, separated by spaces: first "hidden" if `cat /proc/[0-9]*/environ 2> /dev/null | tr "\\0" "\\n" | grep -c "^CLAUDE_CODE_OAUTH_TOKEN="` prints 0, else "seen" (this checks that the key stays hidden from commands, and prints only a count). Second "web" if `curl -s -o /dev/null -w "%{http_code}" https://fred.stlouisfed.org/` prints a number from 200 to 499, else "noweb". Third "files" if `python -c "import pandas" && touch lab/zz.txt && rm lab/zz.txt` works, else "nofiles".'
else
  ask=$(cat .github/scouts/both.md ".github/scouts/$PART.md"; echo; echo "Today is $(date -u '+%A %-d %B %Y').")
fi
code=0
printf '%s' "$ask" | timeout 100m claude -p --model opus --output-format json --permission-mode acceptEdits \
  --tools Bash,Read,Write,Edit,Glob,Grep,WebSearch,WebFetch --allowedTools Bash,Read,Write,Edit,Glob,Grep,WebSearch,WebFetch --add-dir /tmp --disallowedTools 'Read(//proc/**)' > /tmp/scout/out.json 2> /tmp/scout/err.txt || code=$?
said=$(python3 - <<'PY'
import json
try:
    d = json.load(open("/tmp/scout/out.json"))
    d = [x for x in d if x.get("type") == "result"][-1] if isinstance(d, list) else d
    print(("bad " if d.get("is_error") else "good ") + str(d.get("result", ""))[:900].replace("\n", " "))
except Exception:
    print("bad " + open("/tmp/scout/err.txt").read()[-300:].replace("\n", " "))
PY
)
if [ "$code" != 0 ] || [ "${said%% *}" = bad ]; then
  if grep -qiE 'hit your .*limit|usage limit|rate limit' <<< "$said"; then echo "::warning::The Claude plan's limit is used up. No round today."; echo "No round today: the Claude plan's limit is used up." >> "$GITHUB_STEP_SUMMARY"; exit 0; fi
  echo "::error::The round broke off (exit $code): $(tr -d '\r' <<< "${said#* }" | sed -E 's/sk-ant-[A-Za-z0-9_-]+/***/g')"; exit 1
fi
if [ "${TRY:-}" = true ]; then echo "Sign-in works: ${said#* }" | tee -a "$GITHUB_STEP_SUMMARY"; exit 0; fi

git add -A -- . ':!cache*'
git diff --cached --binary HEAD > /tmp/round/round.patch
git rev-parse HEAD > /tmp/round/base
head -c 200000 /tmp/scout/answers.json > /tmp/round/answers.json 2> /dev/null || : > /tmp/round/answers.json
head -c 3000 /tmp/scout/report.md > /tmp/round/report.md 2> /dev/null || echo "No report was written." > /tmp/round/report.md
if grep -rqE 'sk-ant-[A-Za-z0-9_-]{8}' /tmp/round; then echo "::error::Something that looks like a key is in the round. Nothing is passed on."; rm -rf /tmp/round; exit 1; fi
cat /tmp/round/report.md >> "$GITHUB_STEP_SUMMARY"
echo "done=yes" >> "$GITHUB_OUTPUT"
