#!/usr/bin/env bash
# gh-pages へ 2027-01-02 雨帯合議版を通常pushで反映（force push なし）。deploy_ghpages.sh（prod_publish_20270102）と同じ形。
set -uo pipefail
W=/home/workdir/banma-hyo/validations/consensus_rain_prod_20270101/publish; B=$W/site_build; G=$W/ghp; V=pred-20270101T194536JST-65f585763a18; OLDV=pred-20270101T185529JST-7c23736c6416; MAIN=$(git -C $W/repo rev-parse --short HEAD)
cd $G; git config user.name shunpaseli-cloud; git config user.email shunpaseli-cloud@users.noreply.github.com
for attempt in 1 2 3; do
  git fetch -q --depth 1 origin gh-pages || { echo fetch_failed; exit 21; }
  git reset -q --hard origin/gh-pages; BASE=$(git rev-parse HEAD)
  for f in .nojekyll 404.html moisture_prediction_log.json; do [ -e "$f" ] && sha256sum "$f"; done > $W/ghp_keep_before.txt
  cp $B/index.html index.html
  for f in $B/assets/*; do n=assets/$(basename $f); if [ -e "$n" ]; then cmp -s "$f" "$n" || { echo "asset name clash $n"; exit 24; }; else cp "$f" "$n"; fi; done
  for f in prediction-snapshot.json prediction-version.json recommendations.json confidence-results.json; do cp $B/$f $f; done
  H=prediction-history/$OLDV
  [ -e "$H" ] || cp -r $B/$H $H
  git add -A
  BAD=$(git diff --cached --name-status | awk '{print $1" "$2}' | grep -vE "^(M|A) (index\.html|assets/[^/]+|prediction-snapshot\.json|prediction-version\.json|recommendations\.json|confidence-results\.json|prediction-history/$OLDV/[^/]+)$")
  [ -z "$BAD" ] || { echo "unexpected diff: $BAD"; exit 22; }
  for f in .nojekyll 404.html moisture_prediction_log.json; do [ -e "$f" ] && sha256sum "$f"; done > $W/ghp_keep_after.txt
  cmp -s $W/ghp_keep_before.txt $W/ghp_keep_after.txt || { echo keep_files_changed; exit 25; }
  git diff --cached --name-status > $W/ghp_diff_names.txt
  git commit -q -m "Deploy 2027-01-02 rain-band consensus BOX version ($V, main $MAIN): build artifacts and prediction JSONs only; moisture_prediction_log.json, .nojekyll, 404.html unchanged"
  NEW=$(git rev-parse HEAD)
  if git push -q origin HEAD:gh-pages 2>$W/ghp_push_err_$attempt.txt; then echo "pushed base=$BASE commit=$NEW attempt=$attempt"; exit 0; fi
  sleep $((attempt*5))
done
echo push_rejected_3x; exit 23
