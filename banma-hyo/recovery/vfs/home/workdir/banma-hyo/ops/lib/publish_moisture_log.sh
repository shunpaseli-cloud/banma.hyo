#!/usr/bin/env bash
# gh-pages へ moisture_prediction_log.json だけを通常pushで公開する。
# 公開直前に必ず origin/gh-pages の最新HEADを fetch し、その上にコミットを作り直す（non-fast-forward 対策）。
# 拒否されたら最大3回まで「fetch → 最新HEADに合わせ直す → 再コミット → 通常push」を繰り返す。force push はしない。
# usage: publish_moisture_log.sh LOGFILE "commit message" RUNDIR
set -uo pipefail
SRC=$1; MSG=$2; RUN=$3; MODE=${BANMA_PUBLISH:-1}
REPO=${BANMA_GHP_REPO:-https://github.com/shunpaseli-cloud/banma.hyo.git}  # テスト時のみローカルbareに差し替え
[ "$MODE" = "0" ] && { echo '{"publish":"skipped"}'; exit 0; }
W=$(mktemp -d /tmp/banma_ghp_XXXXXX)
git clone -q --depth 1 --branch gh-pages --single-branch "$REPO" "$W" || { echo '{"publish":"clone_failed"}'; exit 20; }
cd "$W"; git config user.name shunpaseli-cloud; git config user.email shunpaseli-cloud@users.noreply.github.com
for attempt in 1 2 3; do
  git fetch -q --depth 1 origin gh-pages || { echo '{"publish":"fetch_failed"}'; exit 21; }
  git reset -q --hard origin/gh-pages
  BASE=$(git rev-parse HEAD)
  if cmp -s "$SRC" moisture_prediction_log.json; then echo "{\"publish\":\"unchanged\",\"head\":\"$BASE\"}"; exit 0; fi
  cp "$SRC" moisture_prediction_log.json
  git add moisture_prediction_log.json
  CHANGED=$(git diff --cached --name-only)
  [ "$CHANGED" = "moisture_prediction_log.json" ] || { echo "{\"publish\":\"unexpected_diff\",\"files\":\"$CHANGED\"}"; exit 22; }
  git commit -q -m "$MSG"
  NEW=$(git rev-parse HEAD)
  if [ "$MODE" = "test" ]; then
    echo "{\"publish\":\"test_commit_only\",\"base\":\"$BASE\",\"commit\":\"$NEW\",\"files\":\"$CHANGED\",\"dir\":\"$W\"}"; exit 0
  fi
  if git push -q origin HEAD:gh-pages 2>"$RUN/push_err_$attempt.txt"; then
    echo "{\"publish\":\"pushed\",\"base\":\"$BASE\",\"commit\":\"$NEW\",\"attempt\":$attempt}"; rm -rf "$W"; exit 0
  fi
  sleep $((attempt*5))
done
echo '{"publish":"push_rejected_3x"}'; exit 23
