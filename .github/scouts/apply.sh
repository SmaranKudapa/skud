#!/bin/bash
# Puts a round's patch on top of the newest main and refuses it if it touches anything a round may not touch.
set -euo pipefail
# Pages are never a round's business, so whatever it says about them is left out.
if [ ! -s /tmp/round/round.patch ]; then echo "Nothing to push today"; echo "changed=no" >> "${GITHUB_OUTPUT:-/dev/null}"; exit 0; fi
git apply --index --3way --exclude='site/*' /tmp/round/round.patch || { echo "::error::Somebody else changed the same lines in the meantime. The round is kept as an artifact for a week."; exit 1; }
python3 .github/scouts/allowed.py || { echo "::error::The round changed files it may not change. Nothing is pushed."; exit 1; }
echo "changed=yes" >> "${GITHUB_OUTPUT:-/dev/null}"
