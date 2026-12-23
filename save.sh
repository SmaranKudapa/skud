#!/bin/sh
# Saves one agent's work, so the dashboard updates while the next one runs.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
git add data site/data.json
git diff --cached --quiet && exit 0
git commit -qm "$1"
git pull -q --rebase && git push -q
