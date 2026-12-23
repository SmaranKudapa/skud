#!/bin/sh
# Results live on the data branch, code on main. This brings the latest results in next to the code.
set -e
git fetch -q --depth 1 origin data
git restore --source FETCH_HEAD -- data
git restore --source FETCH_HEAD -- 'site/*.json'
git restore -- data/proof.json site/vercel.json
