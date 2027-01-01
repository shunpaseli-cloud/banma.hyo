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
# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）。既存の保存処理の後に実行。
if [[ " ${BANMA_PROD_EXTRA:-} " != *" --no-shadows "* ]] && [ -f "/home/workdir/banma-hyo/shadow_records/prod/${D//-/}/races.csv" ]; then
  # H2減点のみ（強さ0.5・0.25）と≥4歳平場の斤量差見送りも同じ処理で保存する。入力は今回の本番保存が報告したフォルダ。
  PROD_SAVED="/home/workdir/banma-hyo/shadow_records/prod/${D//-/}"
  REPORTED=$(printf '%s\n' "$OUT" | PYTHONDONTWRITEBYTECODE=1 python3 -c '
import sys,json
for line in reversed(sys.stdin.read().splitlines()):
 try: d=json.loads(line)
 except ValueError: continue
 if isinstance(d,dict) and d.get("dir"):
  print(d["dir"]); break
')
  if [ -n "$REPORTED" ] && [ "$(readlink -f "$REPORTED")" != "$(readlink -f "$PROD_SAVED")" ]; then
    echo "本番保存が報告したパスが異なるため追加の影を保存しない: $REPORTED" | tee -a "$LOG" >&2
    if [ "$RC" -eq 0 ]; then RC=10; fi
    exit "$RC"
  fi
  ADDED=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_save.py" --date "$D" --mode live --prod-dir "${REPORTED:-$PROD_SAVED}" 2>>"$LOG"); ADDED_RC=$?
  echo "$ADDED" | tee -a "$LOG"
  if [ "$RC" -eq 0 ] && [ "$ADDED_RC" -ne 0 ]; then RC=$ADDED_RC; fi
fi
exit $RC
