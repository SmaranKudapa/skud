#!/bin/bash
# Pushes a checked round to main as one commit and starts the tests. A push made with GitHub's own token starts no workflows, so the queue is started by hand.
set -euo pipefail
git config user.name "Smaran Kudapa"
git config user.email "SmaranKudapa@users.noreply.github.com"
for try in 1 2 3; do
  .github/scouts/apply.sh
  git commit -qm "Research: $PART, $(date -u +%F)"
  if git push -q origin HEAD:main; then gh workflow run queue.yml --ref main; exit 0; fi
  git fetch -q --depth 50 origin main && git reset -q --hard origin/main && ./load.sh
  sleep $((try * 5))
done
exit 1
