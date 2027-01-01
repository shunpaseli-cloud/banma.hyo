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
# 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」、16:12 本番の重賞は P4_basebag+P3rank: 本番保存の後、重賞だけ再建 box_p4_graded.csv の対象モデル行の3頭BOXへ差し替えた記録
# （prod/<YYYYMMDD>/graded_p4_boxes.csv、元の races.csv は変更しない）を書き、data_ro/prod_scores_<YYYYMMDD>/ にも差し替え後のファイルを追加する。再建ファイルが無い日は本番のまま記録し skip ログだけ残す。
GRADED_PROD="/home/workdir/banma-hyo/shadow_records/prod/${D//-/}"
if [ -f "$GRADED_PROD/races.csv" ]; then
  GP4=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/graded_p4_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" --copy-data-ro-after 2>>"$LOG"); GP4_RC=$?
  echo "$GP4" | tee -a "$LOG"
fi
# 2027年1月1日 19:37 ユーザー承認「本番に反映して」: 重賞以外で朝の水分が雨帯（1.8以上3.0未満）のレースは合議BOX R1 を本番の最終BOXにする
# （prod/<YYYYMMDD>/consensus_rain_boxes.csv の box 列。重賞は graded_p4_boxes.csv のまま）。今のやり方のBOXは影 shadow_records/shadow_current_prod/<YYYYMMDD>/ に保存。
# 再建 share が無いときは最大 BANMA_CONSENSUS_WAIT_SEC 秒（既定1500）待つ。本番保存そのものは止めない。設定は ops/prod/consensus_rain_prod.json（enabled / disabled_layers）。
if [ -f "$GRADED_PROD/races.csv" ]; then
  CRS=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/consensus_rain_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" --copy-data-ro-after 2>>"$LOG"); CRS_RC=$?
  echo "$CRS" | tee -a "$LOG"
  if [ "$RC" -eq 0 ] && [ "$CRS_RC" -ne 0 ]; then RC=$CRS_RC; fi
fi
# 2027年1月1日 21:10 追加（ユーザー指示 20:51〜20:58）: 静的H（H_prev_all3、11月7日凍結・特徴量延長）を毎朝作り（ops/h_daily/run_h_daily.py）、
# その上に B（乾F1＋雨帯合議R1＋重H）と C（乾F1＋それ以外H）の両案のBOXを prod/<YYYYMMDD>/h_static_boxes.csv に書く（ops/prod/h_static_apply.py）。
# 設定 ops/prod/h_static_prod.json の enabled=false の間は記録だけ（最終BOXは consensus_rain_boxes.csv のまま）。enabled=true で variant の box が本番の最終BOX。
if [ -f "$GRADED_PROD/races.csv" ]; then
  # 21:40 変更: run_h_static_morning.py が 前日結果の日次JSON→≤3歳 静的H→≥4歳平場（ラムダ2 age4flat_daily.py）→影(a) ≥4歳平場H2M減点 を順に実行する。
  HDO=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/run_h_static_morning.py" --date "$D" --prod-dir "$GRADED_PROD" 2>>"$LOG"); HD_RC=$?
  echo "$HDO" | tee -a "$LOG"
  HSA=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/h_static_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" 2>>"$LOG"); HS_RC=$?
  echo "$HSA" | tee -a "$LOG"
  HS_EN=$(python3 -c 'import json;print(int(bool(json.load(open("/home/workdir/banma-hyo/ops/prod/h_static_prod.json")).get("enabled"))))' 2>/dev/null || echo 0)
  if [ "$HS_EN" = "1" ] && [ "$RC" -eq 0 ] && { [ "$HD_RC" -ne 0 ] || [ "$HS_RC" -ne 0 ]; }; then RC=13; fi
fi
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
