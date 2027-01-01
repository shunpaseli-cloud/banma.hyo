#!/usr/bin/env bash
# ばん馬表 夜の精算（復旧版 2027-01-01）。既定 dry-run（書き込みは ops/work/settle_<日付>_<時刻>/ の下だけ）。
# 使い方: run_shadow_settle.sh [--date YYYY-MM-DD（既定: 今日）] [--real] [--current-prod-snapshot JSON] [--boxes label=csv ...]
#  --real: 結果 raw を shadow_records/results_raw/ に、ロールバック台帳を shadow_records/settle/ に、
#          再建への結果を /workspace/banma-v2-rebuild/share_from_lambda/daily_<日付>/results.csv に書く（既存は上書きしない）
set -euo pipefail
OPS=/workspace/banma-hyo/ops; APP=/workspace/banma-hyo/app
DATE=$(date +%F); REAL=0; EXTRA=()
while [ $# -gt 0 ]; do case "$1" in --date) DATE=$2; shift 2;; --real) REAL=1; shift;;
  --current-prod-snapshot) EXTRA+=(--current-prod-snapshot "$2"); shift 2;; --boxes) EXTRA+=(--boxes "$2"); shift 2;; *) echo "unknown $1"; exit 2;; esac; done
D8=${DATE//-/}; TS=$(date +%Y%m%d_%H%M%S); OUT=$OPS/work/settle_${D8}_$TS; mkdir -p "$OUT"
git -C "$APP" fetch -q origin && git -C "$APP" show origin/main:frontend/src/data/prediction_snapshot.json > "$OUT/snapshot_origin_main.json"
# 層の判定用に出走表（NAR）を取る
python3 /workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/fetch_racecard_kit.py --date "$DATE" --out "$OUT/nar" >/dev/null || { echo "出馬表なし（開催なし?）"; exit 3; }
python3 $OPS/prod/racecard_to_app.py --nar-dir "$OUT/nar" --date "$DATE" --out "$OUT/races.json" >/dev/null
if [ $REAL = 1 ]; then RAW=/workspace/banma-hyo/shadow_records/results_raw/$D8; DRY=(); else RAW=$OUT/raw; DRY=(--dry-run); fi
python3 $OPS/prod/settle.py --date "$DATE" --snapshot "$OUT/snapshot_origin_main.json" --races-json "$OUT/races.json" --raw-dir "$RAW" --out "$OUT" "${DRY[@]}" "${EXTRA[@]}"
echo "出力: $OUT"
