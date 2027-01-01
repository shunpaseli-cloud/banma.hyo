#!/usr/bin/env bash
# 開催日の夜: 保存済みの本番予想・B1シャドー・4頭目シャドー・並行ベース再建BOX（daily_<YYYYMMDD>/box.csv、読むだけ）を
# NAR公式の確定着順・三連単払戻と突き合わせ、層別の的中・回収率・0頭絡み、4頭目の追加投資あたり払戻を記録する。
# usage: run_shadow_settle.sh [YYYY-MM-DD]   （既定=今日）。未確定レースは集計外で、再実行すれば台帳に追記される。
set -uo pipefail
export TZ=Asia/Tokyo
OPS=/home/workdir/banma-hyo/ops
D=${1:-$(date +%F)}
python3 "$OPS/lib/nar_schedule.py" "$D" /tmp/banma_settle_sched_$$.json >/dev/null 2>&1; rc=$?; rm -f /tmp/banma_settle_sched_$$.json
if [ $rc -eq 3 ]; then echo "{\"status\":\"no_races\",\"date\":\"$D\"}"; exit 0; fi
mkdir -p "$OPS/locks"; exec 9>"$OPS/locks/settle.lock"; flock -w 600 9 || { echo '{"status":"lock_timeout"}'; exit 11; }
ADDED_SINCE=$(date +%s.%N)
python3 "$OPS/prod/settle.py" --date "$D" ${BANMA_SETTLE_EXTRA:-}
# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）を実際の賭け金で精算。
# ≥4歳平場の斤量差見送りも精算し、settle/ledger.csv と settle/age4_wtdiff30_skip_layer_ledger.csv に追記する。
# H2減点のみ（強さ0.5・0.25）も精算し、settle/ledger.csv と settle/h2_layer_ledger.csv に追記する。
SETTLE_RC=$?
# 2027年1月1日 21:40 追加: 精算が保存した競走成績ページ（/tmp/banma_raw_<日付>）から、公式月次ZIPと同じ形の日次JSONを作る
# （ops/h_daily/official_daily/。翌朝の静的H・≥4歳平場が前日の結果として読む。1月分の月次ZIPが出るまでの代わり）。失敗しても精算は止めない。
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/build_official_daily.py" --date "$D" --fetch || echo '{"status":"official_daily_failed"}'
# 2027年1月1日 19:37 追加: 雨帯合議の本番（新）と影 shadow_current_prod を精算し、ロールバック条件を判定（満たせば翌朝から今のやり方に戻す）。
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/consensus_rain_settle.py" --date "$D" || echo '{"status":"consensus_rain_settle_failed"}'
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/added_shadows_settle.py" --date "$D" --since "$ADDED_SINCE" --wrapper
ADDED_RC=$?
# 2027年1月2日から: 夜の精算後に本番・影 shadow_current_prod・再建の3系統比較表を作成する。
# 比較表は shadow_records/three_way/。再建側 share_from_lambda/ には着順・配当・再建自身の成績だけを共有する。
THREE_RC=0
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/three_way_settle.py" --date "$D" --wrapper || { echo '{"status":"three_way_settle_failed"}'; THREE_RC=10; }
if [ "$SETTLE_RC" -ne 0 ]; then exit "$SETTLE_RC"; fi
if [ "$ADDED_RC" -ne 0 ]; then exit "$ADDED_RC"; fi
exit "$THREE_RC"
