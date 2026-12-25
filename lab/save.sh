#!/bin/sh
# Adds one experiment's result to the data branch and touches nothing else there, because normal runs may be saving at the same time.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
for try in 1 2 3 4 5 6 7 8 9 10; do
  git fetch -q --depth 1 origin data
  export GIT_INDEX_FILE=.git/lab-index
  git read-tree FETCH_HEAD
  git add -f "data/lab-$1.json"
  # The dashboard reads every result from one file, so it is put together from what is on the branch now.
  git ls-files 'data/lab-*.json' | while read -r f; do git show ":$f" > "/tmp/$(basename "$f")"; done
  # Prediction markets go in a file of their own.
  python3 - <<'PY'
import glob, json
every = [json.load(open(f)) for f in sorted(glob.glob('/tmp/lab-*.json'))]
for name, keep in (('lab', lambda x: x.get('kind') != 'bets'), ('questions', lambda x: x.get('kind') == 'bets')):
    open(f'site/{name}.json', 'w').write(json.dumps([x for x in every if keep(x)], separators=(',', ':')))
PY
  python3 -m lab.coach
  git add -f site/lab.json site/questions.json site/labs.json
  tree=$(git write-tree)
  unset GIT_INDEX_FILE
  git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "Lab: $1"):refs/heads/data" && exit 0
  sleep $((try * 3 + $(date +%N | cut -c1-1)))
done
exit 1
