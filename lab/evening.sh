#!/bin/sh
# One round of paper bets. Started in the afternoon, it also stays up for the evening rounds, because GitHub's timer often doesn't fire. Running a round twice changes nothing.
# What must be written down before midnight UTC comes first in the evening, and last at other times.
track() { python -m lab.track && pc/put.sh "Written down before it happens" data/track.jsonl data/track-answers.json data/track.md data/track.svg site/track.json; }
round() { r=0; ./load.sh || r=1; [ "$(date -u +%H)" -lt 22 ] || track || r=1; python -m lab.ask || r=1; { python -m lab.live && lab/save_bets.sh; } || r=1; { python -m lab.club && lab/save_bets.sh; } || r=1; [ "$(date -u +%H)" -ge 22 ] || track || r=1; return $r; }
START=$(date -u +%s); SECONDS_LEFT=19000; bad=0
round || bad=1
for t in 20:36 22:06 23:06; do
  h=$(date -u +%H); wait=$(( $(date -u -d "$t" +%s) - $(date -u +%s) ))
  if [ "$h" -ge 17 ] && [ $wait -gt 0 ] && [ $SECONDS_LEFT -gt $(( $(date -u +%s) - START + wait )) ]; then sleep $wait; bad=0; round || bad=1; fi
done
exit ${bad:-0}
