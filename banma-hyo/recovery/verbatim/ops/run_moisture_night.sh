#!/usr/bin/env bash
# ばん馬表 水分 夜の回: 当日＋実測が空欄の直近開催日について公式実測（NAR RaceMarkTable）を追記 → 検証 → 公開
# 予測は作らない・埋めない（実測は actual_* と actual_history にだけ入る）。
# usage: run_moisture_night.sh [YYYY-MM-DD ...]   （既定=今日＋未追記の直近10日）
source /home/workdir/banma-hyo/ops/lib/common.sh
D=$(today)
init_run night "$D"
DATES="$*"
[ -n "$DATES" ] || DATES=$(pending_actual_dates 1)
if [ -z "$DATES" ]; then
  $PY "$OPS/lib/nar_schedule.py" "$D" "$RUN/schedule_today.json" > "$RUN/schedule_result.json" 2>>"$RUN/run.log"; rc=$?
  if [ $rc -eq 3 ]; then summary "{\"status\":\"no_races\",\"phase\":\"night\",\"date\":\"$D\",\"note\":\"未開催・実測待ちなし。何もしていない\"}"; exit 0; fi
  summary "{\"status\":\"nothing_pending\",\"phase\":\"night\",\"date\":\"$D\"}"; exit 0
fi
backup_log
FAIL=0
for d in $DATES; do append_actuals_for "$d" || FAIL=1; done
VER=$($PY "$OPS/lib/verify_moisture_log.py" "$RUN/log_before.json" "$MLOG" --date "$D" --phase night); VRC=$?
echo "$VER" > "$RUN/verify.json"
if [ $VRC -ne 0 ]; then summary "{\"status\":\"verify_failed\",\"phase\":\"night\",\"dates\":\"$DATES\",\"verify\":$VER}"; exit 10; fi
FILLED=$($PY -c "import json;L=json.load(open('$MLOG'));ds='$DATES'.split();print(json.dumps({d:[sum(1 for r in L['races'].values() if r['date']==d and r.get('actual_moisture') is not None),sum(1 for r in L['races'].values() if r['date']==d),sorted({r.get('actual_moisture') for r in L['races'].values() if r['date']==d and r.get('actual_moisture') is not None})] for d in ds}))")
if cmp -s "$RUN/log_before.json" "$MLOG"; then summary "{\"status\":\"no_change\",\"phase\":\"night\",\"dates\":\"$DATES\",\"filled\":$FILLED,\"fetch_fail\":$FAIL}"; exit $([ $FAIL -eq 0 ] && echo 0 || echo 10); fi
PUB=$(bash "$OPS/lib/publish_moisture_log.sh" "$MLOG" "moisture log: actuals $DATES (ops/run_moisture_night.sh)" "$RUN"); PRC=$?
summary "{\"status\":\"$([ $PRC -eq 0 ] && [ $FAIL -eq 0 ] && echo ok || echo needs_attention)\",\"phase\":\"night\",\"dates\":\"$DATES\",\"filled\":$FILLED,\"verify\":$VER,\"publish\":$PUB,\"run\":\"$RUN\"}"
[ $PRC -eq 0 ] && [ $FAIL -eq 0 ] || exit 10
