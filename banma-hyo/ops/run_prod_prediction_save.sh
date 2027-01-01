#!/usr/bin/env bash
# ばん馬表 朝の予想保存（復旧版 2027-01-01 再実装。元の run_prod_prediction_save.sh は消失）。
# 既定は dry-run（水分ログはコピーに書く・公開しない）。/home/workdir は使わない。
#
# 使い方:
#   run_prod_prediction_save.sh --date 2027-01-02 [--rule current|kakutei] [--h-base CSV] [--np CSV|none]
#        [--partner-label 名前] [--p4 CSV] [--f1 CSV] [--editorial JSON] [--real-moisture] [--no-stage]
#
# 手順:
#  0 保護3ファイルの sha256 確認
#  1 origin/main から作業用 worktree を作る（app の main は触らない）
#  2 出走表: 公式PDF（正式馬名・騎手・減量）＋ NAR出馬表（レース名・発走時刻・層）→ app 入力形式
#  3 水分v2 stage1（--real-moisture のときだけ本物のログ /workspace/banma-moisture-state に追記。既定はコピー）
#  4 気象取得 → 本番アプリ計算（prod_predict.mjs。参考記録。※履歴データは main の 12/20〜21 止まり）
#  5 BOX組み立て（build_day.py：重賞P4＋メムロボブサップ固定／雨帯合議R1／確定形は基準H土台・乾F1）
#     入力が無い部分はその部分だけ土台BOXにフォールバックし、boxes.csv・コメントに明記
#  6 公開データへの差し替え（apply_box_override.py。既に保存版に載っている日付のみ）
#  7 テスト（既知6件以外の失敗で中止）・再計算置き換えチェック・ビルド・ローカルコミット（stage_release.sh）
#     push はしない。公開コマンドは release_*/STAGE.txt に出す
set -euo pipefail
OPS=/workspace/banma-hyo/ops; APP=/workspace/banma-hyo/app
DATE=$(TZ=Asia/Tokyo date +%F); RULE=current; HBASE=""; NP=""; PLABEL="再建NP_blend"; P4=""; F1=""; EDIT=""; REALM=0; STAGE=1
while [ $# -gt 0 ]; do case "$1" in
  --date) DATE=$2; shift 2;; --rule) RULE=$2; shift 2;; --h-base) HBASE=$2; shift 2;; --np) NP=$2; shift 2;;
  --partner-label) PLABEL=$2; shift 2;; --p4) P4=$2; shift 2;; --f1) F1=$2; shift 2;; --editorial) EDIT=$2; shift 2;;
  --real-moisture) REALM=1; shift;; --no-stage) STAGE=0; shift;;
  [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) DATE=$1; shift;; *) echo "unknown arg $1"; exit 2;; esac; done
[ -n "$DATE" ] || { echo "--date 必須"; exit 2; }
D8=${DATE//-/}; TS=$(date +%Y%m%d_%H%M%S); DAY=$OPS/work/day_${D8}_$TS; mkdir -p "$DAY"
exec > >(tee -a "$DAY/run.log") 2>&1
echo "== $(date '+%F %T %Z') run_prod_prediction_save date=$DATE rule=$RULE dir=$DAY"
[ -n "$P4" ] || P4=/workspace/banma-v2-rebuild/share_for_lambda/daily_$D8/box_p4_graded.csv
[ -n "$NP" ] || NP=/workspace/banma-v2-rebuild/share_for_lambda/daily_$D8/horse_scores.csv
# 0
python3 - <<'EOF'
import hashlib,sys
P={'learned_model.json':'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893','learned_model_y_signals_p9.json':'5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3','learned_model_rain.json':'470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
for n,h in P.items():
  g=hashlib.sha256(open('/workspace/banma-hyo/app/frontend/src/data/'+n,'rb').read()).hexdigest()
  if g!=h: sys.exit('保護ファイル不一致 '+n)
print('保護3ファイル OK')
EOF
# 1
git -C "$APP" fetch -q origin
WT=$DAY/wt; git -C "$APP" worktree add -q --detach "$WT" origin/main
rm -f "$WT/frontend/node_modules"; ln -s "$APP/frontend/node_modules" "$WT/frontend/node_modules"; git -C "$WT" update-index --skip-worktree frontend/node_modules
echo "worktree $WT at $(git -C "$WT" rev-parse --short HEAD)"
# 2 出走表
mkdir -p "$DAY/racecard"
python3 /workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/fetch_racecard_kit.py --date "$DATE" --out "$DAY/racecard/nar" || { c=$?; echo "NAR出馬表 取得失敗 code=$c（3=開催なし/未公開）"; exit $c; }
curl -s -A 'Mozilla/5.0 banma-hyo' https://banei-keiba.or.jp/race_starting_pdf.php > "$DAY/racecard/pdflist.html"
DID=$(python3 - "$DAY/racecard/pdflist.html" "$DATE" <<'EOF'
import re,sys
h=open(sys.argv[1],encoding='utf-8',errors='ignore').read(); y,m,d=map(int,sys.argv[2].split('-'))
# ページ内の日付見出しと PDF リンクを出現順に対応づける
toks=re.findall(r'(\d{4})年(\d{1,2})月(\d{1,2})日|data/shpdf/\d+/\d+/(\d+)/run1\.pdf',h)
cur=None
for t in toks:
  if t[0]: cur=(int(t[0]),int(t[1]),int(t[2]))
  elif cur==(y,m,d): print(t[3]); break
EOF
)
if [ -n "$DID" ]; then
  (cd "$WT/frontend" && python3 scripts/fetch_pdf_races.py --date-id "$DID" --out "$DAY/racecard/pdf.json") && PDFARG="--pdf $DAY/racecard/pdf.json" || { echo "WARN: PDF解析失敗。NARのみで作る"; PDFARG=""; }
else echo "WARN: 公式PDFの date-id が見つからない。NARのみで作る"; PDFARG=""; fi
python3 $OPS/prod/racecard_to_app.py $PDFARG --nar-dir "$DAY/racecard/nar" --date "$DATE" --out "$DAY/racecard/races_$D8.json"
# 3 水分v2
STATE=/workspace/banma-moisture-state/moisture_prediction_log.json
HAS=$(python3 -c "import json;d=json.load(open('$STATE'));print(sum(1 for k,v in d['races'].items() if k.startswith('$D8') and v.get('v2')))")
if [ "$HAS" -gt 0 ] && [ $REALM = 0 ]; then
  MLOG=$STATE; echo "水分v2: 本物のログに $DATE の v2 が $HAS R 分あるので読むだけ（朝の水分ルーチンの値）"
elif [ $REALM = 1 ]; then MLOG=$STATE; EXP=$DAY/moisture_public_log.json
  (cd "$WT/frontend" && python3 scripts/moisture_v2.py stage1 --date "$DATE" --log "$MLOG" --export-public "$EXP") | tail -1
else mkdir -p "$DAY/moisture"; cp "$STATE" "$DAY/moisture/log_copy.json"; MLOG=$DAY/moisture/log_copy.json; EXP=$DAY/moisture/public_log.json
  echo "水分v2: 本物のログに $DATE が無いので、コピーに stage1 を計算（本物のログは触らない）"
  (cd "$WT/frontend" && python3 scripts/moisture_v2.py stage1 --date "$DATE" --log "$MLOG" --export-public "$EXP") | tail -1; fi
node $OPS/prod/moisture_map.mjs --date "$DATE" --log "$MLOG" --out-v2 "$DAY/moisture_v2map.json" --out-pct "$DAY/moisture_pct.json"
# 4 本番アプリ計算（参考）
curl -s 'https://api.open-meteo.com/v1/forecast?latitude=42.92&longitude=143.20&daily=precipitation_sum,relative_humidity_2m_mean,et0_fao_evapotranspiration&past_days=4&forecast_days=3&timezone=Asia%2FTokyo' > "$DAY/weather_raw.json"
(cd "$APP/frontend" && node $OPS/prod/prod_predict.mjs --races "$DAY/racecard/races_$D8.json" --weather "$DAY/weather_raw.json" --moisture-v2-map "$DAY/moisture_v2map.json" --out "$DAY/prod_app") 2>&1 | grep -v 'WebSocket server error' | tail -1
# 5 BOX組み立て
INSNAP=$(python3 -c "import json,sys;s=json.load(open('$WT/frontend/src/data/prediction_snapshot.json'));print('yes' if any(r['race_date']=='$DATE' and r.get('snapshot_timing')=='prestart' for r in s['races']) else 'no')")
if [ "$INSNAP" = yes ]; then BASE="prod_snapshot:$WT/frontend/src/data/prediction_snapshot.json"; else BASE="prod_rows:$DAY/prod_app/prod_rows.json"; fi
EXTRA=(); [ -n "$HBASE" ] && EXTRA+=(--h-base "$HBASE"); [ -n "$F1" ] && EXTRA+=(--f1 "$F1")
python3 $OPS/prod/build_day.py --date "$DATE" --base "$BASE" --races "$DAY/racecard/races_$D8.json" --moisture-json "$DAY/moisture_pct.json" \
  --np "$NP" --partner-label "$PLABEL" --p4 "$P4" --rule "$RULE" --keep-published-consensus --meta-key "${RULE}_$D8" --out "$DAY/boxes" "${EXTRA[@]}"
if [ "$INSNAP" != yes ]; then
  echo "注意: $DATE は公開保存版に行が無い（新しい開催日の行追加は未実装）。boxes.csv と prod_app/ までで終了。"
  echo "{\"status\":\"boxes_only_new_date\",\"date\":\"$DATE\",\"dir\":\"$DAY\"}"; exit 0; fi
# 6 差し替え
if [ -n "$EDIT" ]; then python3 - "$DAY/boxes/overrides.json" "$EDIT" <<'EOF'
import json,sys
o=json.load(open(sys.argv[1])); e=json.load(open(sys.argv[2]))
for rid,t in e.items():
  if rid in o['races']: o['races'][rid]['editorial']=t
json.dump(o,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
EOF
fi
python3 - "$DAY/boxes/overrides.json" "$WT/frontend/src/data/prediction_snapshot.json" <<'EOF'
import json,sys
o=json.load(open(sys.argv[1])); s={r['race_id']:r for r in json.load(open(sys.argv[2]))['races']}
miss=[rid for rid,x in o['races'].items() if x.get('box') and x['box']!=[t['umaban'] for t in s[rid]['selection_meta']['top3']] and not x.get('editorial')]
print('コラム（editorial）未更新で BOX が変わるレース:', miss if miss else 'なし')
EOF
# 影の記録用 BOX（公開を決めたら shadow_records/boxes/<YYYYMMDD>/ にコピーする: cp -n $DAY/shadow_boxes/*.csv /workspace/banma-hyo/shadow_records/boxes/$D8/）
mkdir -p "$DAY/shadow_boxes"
python3 - "$DAY" "$WT/frontend/src/data/prediction_snapshot.json" "$DATE" <<'EOF'
import json,csv,sys
day,sp,date=sys.argv[1:]
s=[r for r in json.load(open(sp))['races'] if r['race_date']==date]
b=list(csv.DictReader(open(day+'/boxes/boxes.csv')))
def w(name,rows):
  with open(f'{day}/shadow_boxes/{name}.csv','w',newline='') as f:
    x=csv.writer(f); x.writerow(['race_id','layer','box']); [x.writerow(r) for r in rows]
L={r['race_id']:r['layer'] for r in b}
w('shadow_current_prod',[(r['race_id'],L.get(r['race_id'],''),'-'.join(map(str,r['tickets'][0]))) for r in s])
w('base',[(r['race_id'],r['layer'],r['base_box']) for r in b])
try:
  rows=json.load(open(day+'/prod_app/prod_rows.json'))['rows']
  w('prod_app_recalc',[(r['race_id'],L.get(r['race_id'],''),'-'.join(map(str,r['tickets'][0]))) for r in rows if r['tickets']])
except FileNotFoundError: pass
print('影の記録用BOX:', day+'/shadow_boxes')
EOF
python3 $OPS/publish/apply_box_override.py --repo "$WT/frontend" --overrides "$DAY/boxes/overrides.json" | tee "$DAY/apply.json"
# 7 テスト・ビルド・ローカルコミット
if [ $STAGE = 1 ]; then APP="$WT" OUT_BASE="$DAY" bash $OPS/publish/stage_release.sh "$DATE predictions: box pipeline rule=$RULE (dry-run staged $TS)"; fi
python3 - "$DAY" <<'EOF'
import json,sys,glob,csv
day=sys.argv[1]; b={r['race_id']:r['final_box'] for r in csv.DictReader(open(day+'/boxes/boxes.csv'))}
for p in glob.glob(day+'/wt/frontend/dist/prediction-snapshot.json'):
  s={r['race_id']:'-'.join(map(str,r['tickets'][0])) for r in json.load(open(p))['races']}
  bad=[k for k in b if s.get(k)!=b[k]]
  print('ビルド後の公開JSONとBOXの照合:', 'OK 全R一致' if not bad else f'不一致 {bad}')
EOF
echo "== done $(date '+%F %T %Z') dir=$DAY"
python3 -c "import json,csv;b=list(csv.DictReader(open('$DAY/boxes/boxes.csv')));print(json.dumps({'status':'staged_not_published','date':'$DATE','rule':'$RULE','dir':'$DAY','races':len(b),'changed_vs_base':sum(1 for r in b if r['final_box']!=r['base_box']),'fallbacks':[r['race_id'] for r in b if r['note']]},ensure_ascii=False))"
