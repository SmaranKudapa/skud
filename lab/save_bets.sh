#!/bin/sh
# Puts the paper bets on the data branch and touches nothing else there.
set -e
git config user.name skud
git config user.email SmaranKudapa@users.noreply.github.com
for try in 1 2 3 4 5 6; do
  git fetch -q --depth 1 origin data
  export GIT_INDEX_FILE=.git/bets-index
  git read-tree FETCH_HEAD
  for f in data/live-bets.json site/bets.json site/club.json site/ask.json data/stakes.bin site/stakes.json site/climb.json; do test -f $f && git add -f $f; done
  tree=$(git write-tree)
  unset GIT_INDEX_FILE
  git push -q origin "$(git commit-tree "$tree" -p FETCH_HEAD -m "Paper bets"):refs/heads/data" && exit 0
  sleep $((try * 4))
done
exit 1
