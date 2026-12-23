#!/bin/sh
# Saves one agent's work to the data branch, so the dashboard updates while the next one runs.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
git fetch -q --depth 1 origin data
git add -f data site
tree=$(git write-tree)
[ "$tree" = "$(git rev-parse FETCH_HEAD^{tree})" ] && exit 0
git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "$1"):refs/heads/data"
