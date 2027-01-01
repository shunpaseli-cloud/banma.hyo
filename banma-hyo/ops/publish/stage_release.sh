#!/usr/bin/env bash
# ばん馬表 公開準備（復旧版 2027-01-01）。push はしない。
#  1) apply_box_override.py で app/frontend の予想JSONを差し替え済みであること（または差し替えなし）
#  2) テストを1本ずつ実行（既知6件以外の失敗で中止）
#  3) vite build（ヒープ 6GB。既定では OOM で落ちる）
#  4) main 用: 予想JSON・履歴・editorial_comments だけをローカルブランチにコミット（node_modules・dist は含めない）
#  5) gh-pages 用: origin/gh-pages の worktree に dist を重ねてローカルコミット。
#     moisture_prediction_log.json・.nojekyll・404.html は上書きしない。既存ファイルは消さない。
# 使い方: stage_release.sh "<コミットメッセージ>"   出力: ops/work/release_<時刻>/ に worktree とログ
# 公開（ユーザー承認後・手動）: STAGE.txt に書いた2行の git push を実行する。
set -euo pipefail
MSG="${1:?commit message}"
APP=${APP:-/workspace/banma-hyo/app}; FE=$APP/frontend; OUT_BASE=${OUT_BASE:-/workspace/banma-hyo/ops/work}
git -C "$APP" fetch -q origin && git -C "$APP" merge-base --is-ancestor origin/main HEAD || { echo "origin/main が HEAD に含まれていない。先に sync_app.sh（中止）"; exit 3; }
TS=$(date +%Y%m%d_%H%M%S); OUT=$OUT_BASE/release_$TS; mkdir -p "$OUT"
bash /workspace/banma-hyo/ops/publish/run_tests_each.sh "$FE" | tee "$OUT/tests.log"
python3 /workspace/banma-hyo/ops/publish/check_no_recompute.py "$FE" | tee "$OUT/no_recompute.log" || { echo "再計算で公開BOXが置き換わる恐れ（中止）"; exit 6; }
( cd "$FE" && NODE_OPTIONS=--max-old-space-size=6144 npm run build ) > "$OUT/build.log" 2>&1 || { echo "build failed: $OUT/build.log"; exit 4; }
cd "$APP"
git fetch -q origin || { echo "fetch failed: 最新の main/gh-pages を確認できないので中止"; exit 3; }
# 他の作業（表示修正など）の main を取り込んでいない状態で出すと巻き戻すので中止
git merge-base --is-ancestor origin/main HEAD || { echo "origin/main が HEAD に含まれていない。先に sync_app.sh を実行（中止）"; exit 3; }
# main 側
PATHS="frontend/src/data/prediction_snapshot.json frontend/src/data/prediction_version.json frontend/src/data/recommendations.json frontend/src/data/confidence-results.json frontend/src/data/editorial_comments.json frontend/public/prediction-snapshot.json frontend/public/prediction-version.json frontend/public/recommendations.json frontend/public/confidence-results.json frontend/public/prediction-history"
BR=release-main-$TS
git switch -q -c "$BR"
git add -- $PATHS
if git diff --cached --quiet; then echo "main: 変更なし"; MAIN_COMMIT=none; else git -c user.name=banma-ops -c user.email=ops@banma.local commit -q -m "$MSG"; MAIN_COMMIT=$(git rev-parse --short HEAD); fi
git diff --stat HEAD~1 2>/dev/null | tail -3 > "$OUT/main_stat.txt" || true
# gh-pages 側
WT=$OUT/ghp; git worktree add -q --detach "$WT" origin/gh-pages
( cd "$FE/dist" && find . -type f ! -name moisture_prediction_log.json ! -name .nojekyll ! -name 404.html -print0 | cpio -0pdm --quiet "$WT" 2>/dev/null || tar cf - --exclude=moisture_prediction_log.json --exclude=.nojekyll --exclude=404.html . | (cd "$WT" && tar xf -) )
cd "$WT"; git add -A .
git diff --cached --name-status | grep -E '^D' && { echo "gh-pages: 削除が発生（中止）"; exit 5; } || true
git diff --cached --quiet -- moisture_prediction_log.json .nojekyll 404.html || { echo "保護ファイルに差分（中止）"; exit 5; }
if git diff --cached --quiet; then echo "gh-pages: 変更なし"; GHP_COMMIT=none; else git -c user.name=banma-ops -c user.email=ops@banma.local commit -q -m "Deploy: $MSG (main $MAIN_COMMIT)"; GHP_COMMIT=$(git rev-parse --short HEAD); fi
git diff --stat HEAD~1 2>/dev/null | tail -3 > "$OUT/ghp_stat.txt" || true
cd "$APP"; git switch -q - 2>/dev/null || true
cat > "$OUT/STAGE.txt" <<EOF
main ブランチ: $BR ($MAIN_COMMIT)  gh-pages worktree: $WT ($GHP_COMMIT)
公開はユーザー承認後に手動で（この2行。push URL はクローンで無効化済みなので先に戻す）:
  git -C $APP remote set-url --push origin https://github.com/shunpaseli-cloud/banma.hyo.git
  git -C $APP push origin $BR:main && git -C $WT push origin HEAD:gh-pages
EOF
cat "$OUT/STAGE.txt"
