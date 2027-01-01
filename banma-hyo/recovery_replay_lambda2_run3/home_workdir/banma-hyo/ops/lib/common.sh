#!/usr/bin/env bash
# ばん馬表 ops 共通設定（水分ルーチン用）。各 run_*.sh から source する。
set -uo pipefail
export TZ=Asia/Tokyo
OPS=/home/workdir/banma-hyo/ops
MSCRIPTS=${BANMA_MOISTURE_SCRIPTS:-/workspace/banma-moisture-v2-runtime/frontend/scripts}
MLOG=${BANMA_MOISTURE_LOG:-/workspace/banma-moisture-state/moisture_prediction_log.json}
# BANMA_PUBLISH: 1=gh-pages へ通常push（本番） / test=一時クローンでコミットまで作りpushしない / 0=公開処理なし
PUBLISH=${BANMA_PUBLISH:-1}
FETCH_RESULTS=${BANMA_FETCH_RESULTS:-/workspace/banma_scripts/fetch_banei_results.py}
PY=${BANMA_PYTHON:-python3}
now_iso() { date '+%Y-%m-%dT%H:%M:%S%z'; }
today() { date '+%Y-%m-%d'; }
log() { echo "[$(date '+%F %T JST')] $*" | tee -a "$RUN/run.log" >&2; }
summary() { # 最後の1行に機械可読のJSONを出す（ルーチンはこれを読む）
  echo "$1" > "$RUN/summary.json"; mkdir -p "$OPS/runs/moisture"; cp "$RUN/summary.json" "$OPS/runs/moisture/latest_$PHASE.json"; echo "$1"; }
init_run() { # $1=phase $2=date
  PHASE=$1; D=$2; DN=${D//-/}
  RUN="$OPS/runs/moisture/$DN/${PHASE}_$(date +%H%M%S)_$$"; mkdir -p "$RUN"
  mkdir -p "$OPS/locks"; exec 9>"$OPS/locks/moisture.lock"
  if ! flock -w 600 9; then echo '{"status":"lock_timeout"}'; exit 11; fi
  log "start phase=$PHASE date=$D log=$MLOG publish=$PUBLISH"
}
backup_log() { cp -p "$MLOG" "$RUN/log_before.json"; sha256sum "$MLOG" | awk '{print $1}' > "$RUN/log_before.sha256"; }
