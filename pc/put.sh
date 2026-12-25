#!/bin/sh
# put.sh <message> <file...>: puts these files on the data branch and touches nothing else there.
set -e
say=$1; shift
for try in 1 2 3 4 5 6 7 8; do
  git fetch -q --depth 1 origin data
  export GIT_INDEX_FILE=.git/pc-index
  git read-tree FETCH_HEAD
  git add -f "$@"
  tree=$(git write-tree)
  unset GIT_INDEX_FILE
  [ "$tree" = "$(git rev-parse 'FETCH_HEAD^{tree}')" ] && exit 0
  git push -q origin "$(git -c user.name=skud -c user.email=SmaranKudapa@users.noreply.github.com commit-tree "$tree" -p FETCH_HEAD -m "$say"):refs/heads/data" && exit 0
  sleep "$try"
done
exit 1
