#!/usr/bin/env bash
# frontend の npm test（&& 連結で最初の失敗で止まる）を1本ずつ実行し、全件の合否を出す。
# 既知の失敗6件（readable-ui, shared-snapshot, short-comments, original-confidence-table, moisture-v2, age3-heavy-classup）以外に失敗があれば終了コード1。
set -u
FE="${1:-/workspace/banma-hyo/app/frontend}"
cd "$FE" || exit 2
node scripts/sync_comment_style.mjs >/dev/null 2>&1
KNOWN="readable-ui shared-snapshot short-comments original-confidence-table moisture-v2 age3-heavy-classup"
SCRIPT=$(node -e "console.log(require('./package.json').scripts.test)")
IFS=$'\n'; unexpected=0; pass=0; known=0
for cmd in $(echo "$SCRIPT" | sed 's/ && /\n/g'); do
  name=$(echo "$cmd" | sed -E 's#.*tests/([^ ]+)\.mjs.*#\1#; s#.*-p (test_[a-z0-9_]+)\.py.*#\1#')
  if bash -c "$cmd" >/tmp/lam_test_$$.log 2>&1; then echo "PASS $name"; pass=$((pass+1));
  else
    if echo " $KNOWN " | grep -q " $name "; then echo "FAIL(known) $name"; known=$((known+1)); else echo "FAIL(UNEXPECTED) $name"; tail -5 /tmp/lam_test_$$.log; unexpected=$((unexpected+1)); fi
  fi
done
rm -f /tmp/lam_test_$$.log
echo "pass=$pass known_fail=$known unexpected_fail=$unexpected"
[ $unexpected -eq 0 ]
