#!/usr/bin/env bash
# 1月2日の公開版を静的H（B または C）に差し替える一発コマンド。ops/PUBLISH_PREDICTIONS.md の手順どおり。
#   usage: bash ops/h_static_publish_20270102/publish.sh B|C [--dry-run] [--boxes FILE]
#   --dry-run: 取得・差し替え・build・テストまで行い、commit/push/gh-pages/設定切り替えはしない。
# 手順: 時刻ガード（1月2日12:30 JSTまで、1R発走12:45の15分前）→ 保護ファイルsha256 → 最新mainを新しく clone（期待HEAD 529d657 以外なら停止）
#   → apply_h_static_0102.py（前版を prediction-history へ、BOX差し替え、コラム差し替え）→ npm run build → テスト26本（既知6本以外の失敗で停止）
#   → main に commit・通常push → gh-pages に通常push（force push なし、moisture_prediction_log.json・.nojekyll・404.html 不変を確認）
#   → ops/prod/h_static_prod.json を enabled=true・variant=<V> に（1月3日朝の生成から静的H）→ 結果を runs/<V>_<時刻>/publish_result.json に保存。
set -uo pipefail
export TZ=Asia/Tokyo
V=${1:-}; shift || true
DRY=0; BOXES=""
while [ $# -gt 0 ]; do case "$1" in --dry-run) DRY=1;; --boxes) BOXES="$2"; shift;; *) echo "unknown arg $1"; exit 2;; esac; shift; done
[ "$V" = "B" ] || [ "$V" = "C" ] || { echo "usage: publish.sh B|C [--dry-run]"; exit 2; }
ROOT=/home/workdir/banma-hyo; HERE=$ROOT/ops/h_static_publish_20270102; EXT=$ROOT/validations/h_pipeline_extend_20270101
DEADLINE=$(date -d '2027-01-02 12:30:00' +%s); NOW=$(date +%s)
if [ "$DRY" = 0 ] && [ "$NOW" -ge "$DEADLINE" ]; then echo "12:30（JST）を過ぎたので公開しない（発走後は絶対に差し替えない）"; exit 3; fi
RUN=$HERE/runs/${V}_$(date +%Y%m%d_%H%M%S)$([ "$DRY" = 1 ] && echo _dry); mkdir -p "$RUN"; exec > >(tee -a "$RUN/publish.log") 2>&1
echo "[$(date '+%F %T')] 開始 variant=$V dry=$DRY"
( cd $ROOT && sha256sum -c $EXT/protected_before.sha256 --quiet ) || { echo "保護ファイルの sha256 が変わっている。停止"; exit 4; }
# BOX: 既定は前夜の試運転 v4（コラムはこのBOXで書いた）。朝の本番生成の h_static_boxes.csv があり、B/C のBOXが違う場合は止める（コラムが合わないため）
V4=$ROOT/shadow_records/_dryrun/h_static_0102_v4/h_static_prod/20270102/h_static_boxes.csv
[ -n "$BOXES" ] || BOXES=$V4
LIVE=$ROOT/shadow_records/prod/20270102/h_static_boxes.csv
if [ -f "$LIVE" ] && [ "$BOXES" = "$V4" ]; then
  python3 - "$LIVE" "$V4" "$V" <<'EOF' || { echo "朝の本番生成の box_$V が前夜の試運転と違う。コラムを書き直す必要があるので停止（--boxes で明示すれば続行可）"; exit 5; }
import csv, sys
a = {r['race_id']: r['box_' + sys.argv[3]] for r in csv.DictReader(open(sys.argv[1]))}; b = {r['race_id']: r['box_' + sys.argv[3]] for r in csv.DictReader(open(sys.argv[2]))}
d = [k for k in b if a.get(k) != b[k]]
print('live vs v4 差:', d); sys.exit(1 if d else 0)
EOF
fi
cp "$BOXES" "$RUN/h_static_boxes_used.csv"
git clone -q --depth 30 https://github.com/shunpaseli-cloud/banma.hyo.git "$RUN/repo" || { echo "clone 失敗"; exit 6; }
HEAD0=$(git -C "$RUN/repo" rev-parse --short HEAD); echo "main HEAD=$HEAD0"
[ "$HEAD0" = "529d657" ] || { echo "main が 529d657 から進んでいる（誰かが更新した）。停止して確認"; exit 7; }
F=$RUN/repo/frontend
ln -s $ROOT/validations/default_results_view_20261228/repo/frontend/node_modules "$F/node_modules"
python3 $HERE/apply_h_static_0102.py --variant "$V" --frontend "$F" --boxes "$RUN/h_static_boxes_used.csv" > "$RUN/apply.json" || { echo "apply 失敗"; exit 8; }
cat "$RUN/apply.json"
( cd "$F" && npm run build > "$RUN/build.log" 2>&1 ) || { echo "build 失敗（$RUN/build.log）"; exit 9; }
bash $EXT/run_frontend_tests.sh "$F" > "$RUN/tests.tsv" 2>&1
KNOWN='tests/readable-ui.mjs tests/shared-snapshot.mjs tests/short-comments.mjs tests/original-confidence-table.mjs tests/moisture-v2.mjs tests/age3-heavy-classup.mjs'
NEWFAIL=$(awk -F'\t' '$1!=0{print $2}' "$RUN/tests.tsv" | while read -r t; do case " $KNOWN " in *" $t "*) ;; *) echo "$t";; esac; done)
NT=$(wc -l < "$RUN/tests.tsv"); NF=$(awk -F'\t' '$1!=0' "$RUN/tests.tsv" | wc -l)
echo "テスト $NT 本、失敗 $NF 本（既知6本以外: ${NEWFAIL:-なし}）"
[ "$NT" -ge 26 ] || { echo "テストが26本そろっていない。停止"; exit 10; }
[ -z "$NEWFAIL" ] || { echo "既知以外のテスト失敗。停止"; exit 10; }
VER=$(python3 -c "import json;print(json.load(open('$RUN/apply.json'))['version'])"); OLDV=pred-20270101T194536JST-65f585763a18
cd "$RUN/repo"
git add frontend/public frontend/src/data
BAD=$(git diff --cached --name-only | grep -E 'node_modules|/dist/' || true); [ -z "$BAD" ] || { echo "node_modules/dist が入っている: $BAD"; exit 11; }
git diff --cached --name-only > "$RUN/main_diff_names.txt"
if [ "$DRY" = 1 ]; then echo "[dry-run] ここで終了（commit/push/gh-pages/設定切り替えはしていない）。版=$VER"; exit 0; fi
NOW=$(date +%s); [ "$NOW" -lt "$DEADLINE" ] || { echo "12:30を過ぎたので push しない"; exit 3; }
git config user.name shunpaseli-cloud; git config user.email shunpaseli-cloud@users.noreply.github.com
git commit -q -m "2027-01-02 predictions rebuilt with static H variant $V ($VER): ≤3歳 frozen 2026-11-07 ridge, ≥4歳平場 O_H50+class_up (Lambda2), $( [ "$V" = B ] && echo 'rain band consensus R1 (static H rank + rebuild NP_blend rank)' || echo 'rain band static H' ); 8R 帯広記念 rebuild P4 + fixed-horse guard unchanged; confidence/recommendation/scores unchanged; editorial comments rewritten for changed races; previous $OLDV archived in prediction-history; learned_model*.json and moisture log unchanged"
git push -q origin HEAD:main || { echo "main の push が拒否された（force はしない）。停止"; exit 12; }
MAIN=$(git rev-parse --short HEAD); echo "main pushed $MAIN"
# gh-pages（deploy_ghpages.sh と同じ形）
B=$F/dist; G=$RUN/ghp; git clone -q --depth 1 --branch gh-pages https://github.com/shunpaseli-cloud/banma.hyo.git "$G" || { echo "gh-pages clone 失敗"; exit 13; }
cd "$G"; git config user.name shunpaseli-cloud; git config user.email shunpaseli-cloud@users.noreply.github.com
GHP=""
for attempt in 1 2 3; do
  git fetch -q --depth 1 origin gh-pages || { echo fetch_failed; exit 21; }
  git reset -q --hard origin/gh-pages; BASE=$(git rev-parse HEAD)
  for f in .nojekyll 404.html moisture_prediction_log.json; do [ -e "$f" ] && sha256sum "$f"; done > $RUN/ghp_keep_before.txt
  cp $B/index.html index.html
  for f in $B/assets/*; do n=assets/$(basename $f); if [ -e "$n" ]; then cmp -s "$f" "$n" || { echo "asset name clash $n"; exit 24; }; else cp "$f" "$n"; fi; done
  for f in prediction-snapshot.json prediction-version.json recommendations.json confidence-results.json; do cp $B/$f $f; done
  H=prediction-history/$OLDV; [ -e "$H" ] || cp -r $B/$H $H
  git add -A
  BADG=$(git diff --cached --name-status | awk '{print $1" "$2}' | grep -vE "^(M|A) (index\.html|assets/[^/]+|prediction-snapshot\.json|prediction-version\.json|recommendations\.json|confidence-results\.json|prediction-history/$OLDV/[^/]+)$" || true)
  [ -z "$BADG" ] || { echo "unexpected diff: $BADG"; exit 22; }
  for f in .nojekyll 404.html moisture_prediction_log.json; do [ -e "$f" ] && sha256sum "$f"; done > $RUN/ghp_keep_after.txt
  cmp -s $RUN/ghp_keep_before.txt $RUN/ghp_keep_after.txt || { echo keep_files_changed; exit 25; }
  git diff --cached --name-status > $RUN/ghp_diff_names.txt
  git commit -q -m "Deploy 2027-01-02 static H variant $V version ($VER, main $MAIN): build artifacts and prediction JSONs only; moisture_prediction_log.json, .nojekyll, 404.html unchanged"
  if git push -q origin HEAD:gh-pages 2>$RUN/ghp_push_err_$attempt.txt; then GHP=$(git rev-parse --short HEAD); echo "gh-pages pushed base=$BASE commit=$GHP attempt=$attempt"; break; fi
  sleep $((attempt*5))
done
[ -n "$GHP" ] || { echo "gh-pages push が3回拒否された。main は $MAIN まで進んでいる。手で確認が必要"; exit 23; }
# 本番生成の切り替え（1月3日朝から）。編集前は ops/backup_h_static_20270102/ にある
python3 - "$V" "$VER" <<'EOF'
import json, sys, datetime, shutil
p = '/home/workdir/banma-hyo/ops/prod/h_static_prod.json'; c = json.load(open(p))
ts = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec='seconds')
shutil.copyfile(p, f'/home/workdir/banma-hyo/ops/backup_h_static_20270102/h_static_prod.json.before_enable_{ts[11:19].replace(":", "")}')
c['enabled'] = True; c['variant'] = sys.argv[1]
c.setdefault('history', []).append({'at': ts, 'event': 'enabled', 'variant': sys.argv[1], 'published_version': sys.argv[2], 'by': 'publish.sh（ユーザーの案選択）'})
json.dump(c, open(p, 'w'), ensure_ascii=False, indent=1); print('h_static_prod.json enabled=true variant=' + sys.argv[1])
EOF
sleep 60; curl -sS "https://shunpaseli-cloud.github.io/banma.hyo/prediction-version.json?t=$(date +%s)" -o $RUN/site_version.json || true
python3 - "$RUN" "$V" "$VER" "$MAIN" "$GHP" "$NT" "$NF" <<'EOF'
import json, sys, csv
run, V, ver, main, ghp, nt, nf = sys.argv[1:]
ap = json.load(open(run + '/apply.json')); rows = list(csv.DictReader(open(run + '/h_static_boxes_used.csv')))
try: site = json.load(open(run + '/site_version.json')).get('version')
except Exception: site = None
res = dict(variant=V, version=ver, previous=ap['previous'], main_commit=main, gh_pages_commit=ghp, site_version_after=site, tests=f'{nt}本中 失敗{nf}本（既知6本のみ）',
           box_table=[dict(race=r['race_id'][-3:], layer=r['layer'], old=r['cur_box'], new=r['box_' + V], changed=sorted(r['cur_box'].split('-')) != sorted(r['box_' + V].split('-'))) for r in rows])
json.dump(res, open(run + '/publish_result.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False))
EOF
echo "[$(date '+%F %T')] 完了"
