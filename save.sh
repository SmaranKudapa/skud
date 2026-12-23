#!/bin/sh
# Saves one agent's work to the data branch, so the dashboard updates while the next one runs.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
for try in 1 2 3 4 5; do
  git fetch -q --depth 1 origin data
  # Experiments save their own results, maybe while this runs, so theirs are taken as they are on the branch.
  rm -f data/lab-*.json site/lab.json data/watch.json site/watch.json
  for f in $(git ls-tree --name-only FETCH_HEAD data/ site/ | grep -E '/(lab|watch)[-.]'); do git show "FETCH_HEAD:$f" > "$f"; done
  git add -f data site
  tree=$(git write-tree)
  [ "$tree" = "$(git rev-parse 'FETCH_HEAD^{tree}')" ] && exit 0
  git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "$1"):refs/heads/data" && exit 0
  sleep "$try"
done
exit 1
