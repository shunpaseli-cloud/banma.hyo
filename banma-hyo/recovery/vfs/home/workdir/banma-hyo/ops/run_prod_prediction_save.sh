#!/usr/bin/env bash
# 開催日の朝: 発走前の情報だけで本番予想（本番 calculateRows）を作って保存し、同じ処理で B1シャドー・4頭目シャドーも保存する。
# 保存先: /home/workdir/banma-hyo/shadow_records/{prod,b1,add4_heavy_graded}/<YYYYMMDD>/（書き込み一回きり、既存は上書きしない）
# 並行ベース再建への読み取り用コピー: /home/workdir/banma-v2-rebuild/data_ro/prod_scores_<YYYYMMDD>/（既存なら触らない）
# gh-pages への公開はしない（手順は ops/PUBLISH_PREDICTIONS.md）。水分の朝の回（run_moisture_morning.sh）の後に回すこと。
# usage: run_prod_prediction_save.sh [YYYY-MM-DD]
set -uo pipefail
export TZ=Asia/Tokyo
OPS=/home/workdir/banma-hyo/ops
D=${1:-$(date +%F)}
if [ "$D" != "$(date +%F)" ] && [ -z "${BANMA_ALLOW_OTHER_DATE:-}" ]; then echo '{"status":"refused_other_date","hint":"過去日の空運転は prod/prod_predict.py --mode dryrun"}'; exit 12; fi
mkdir -p "$OPS/locks" "$OPS/runs/prod"
exec 9>"$OPS/locks/prod.lock"; flock -w 900 9 || { echo '{"status":"lock_timeout"}'; exit 11; }
LOG="$OPS/runs/prod/${D//-/}_$(date +%H%M%S).log"
OUT=$(python3 "$OPS/prod/prod_predict.py" --date "$D" --mode live --copy-data-ro ${BANMA_PROD_EXTRA:-} 2>>"$LOG"); RC=$?
echo "$OUT" | tee -a "$LOG"
exit $RC
