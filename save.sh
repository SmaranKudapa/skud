#!/bin/sh
# Saves one agent's work to the data branch, so the dashboard updates while the next one runs.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
for try in 1 2 3 4 5; do
  git fetch -q --depth 1 origin data
  # Experiments, paper bets and the computer's sign of life save themselves, maybe while this runs, so theirs are taken as they are on the branch.
  theirs='/(lab|labs|watch|questions|bets|live-bets|club|pc|record)[-.]'
  for f in $(ls -d data/* site/*.json | grep -E "$theirs"); do rm -f "$f"; done
  for f in $(git ls-tree --name-only FETCH_HEAD data/ site/ | grep -E "$theirs"); do git show "FETCH_HEAD:$f" > "$f"; done
  git add -f data site
  tree=$(git write-tree)
  [ "$tree" = "$(git rev-parse 'FETCH_HEAD^{tree}')" ] && exit 0
  git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "$1"):refs/heads/data" && exit 0
  sleep "$try"
done
exit 1
