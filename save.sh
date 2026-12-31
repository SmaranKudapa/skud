#!/bin/sh
# Saves one agent's work to the data branch, so the dashboard updates while the next one runs.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
for try in 1 2 3 4 5; do
  git fetch -q --depth 1 origin data
  # GitHub and a computer can both do the runs. If the other one saved a run since load.sh, this one is out of date and must not win.
  theirs_now=$(git rev-parse -q --verify FETCH_HEAD:data/state.json || :)
  if [ -f .git/skud-state ] && [ "$theirs_now" != "$(cat .git/skud-state)" ]; then echo "Another run has saved its results in the meantime. This one is dropped."; exit 3; fi
  # Everything that isn't written by the five agents saves itself, maybe while this runs, so it is taken as it is on the branch. Files kept with the code stay.
  ours='/(state|attempts|sealed|paper|teams|activity|lessons|errors|health|bills|data|crowd)[-.]'
  code=$(sed -n 's/^git restore -- //p' load.sh | tr ' ' '\n')      # the same short list as in load.sh
  for f in $(ls -d data/* site/*.json | grep -vE "$ours" | grep -vxF "$code"); do rm -f "$f"; done
  for f in $(git ls-tree --name-only FETCH_HEAD data/ site/ | grep -E '^data/|\.json$' | grep -vE "$ours" | grep -vxF "$code"); do git show "FETCH_HEAD:$f" > "$f"; done
  git add -f data site
  tree=$(git write-tree)
  [ "$tree" = "$(git rev-parse 'FETCH_HEAD^{tree}')" ] && exit 0
  git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "$1"):refs/heads/data" && { git rev-parse -q --verify "$tree:data/state.json" > .git/skud-state || :; exit 0; }
  sleep "$try"
done
exit 1
