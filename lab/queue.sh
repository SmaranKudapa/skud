#!/bin/sh
# queue.sh <list>: tests every idea in it that has no result yet, one after the other. Safe to run as often as you like.
bad=0
for id in $(grep -v '^#' "$1"); do
  test -f "data/lab-$id.json" && continue
  echo "== $id"
  if python -m "lab.$id" && lab/save.sh "$id"; then git fetch -q --depth 1 origin data && git restore --source FETCH_HEAD -- site/questions.json site/lab.json; else echo "::warning::$id broke and stays in line"; bad=1; fi
done
exit $bad
