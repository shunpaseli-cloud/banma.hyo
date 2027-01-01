#!/usr/bin/env bash
# package.json の test を1本ずつ回して成否を記録する（&& で途中終了しないように）
cd "$1" || exit 2
node scripts/sync_comment_style.mjs >/dev/null 2>&1
node -e 'const s=require("./package.json").scripts.test;console.log(s.split(" && ").join("\n"))' | while read -r cmd; do
  out=$(timeout 300 bash -c "$cmd" 2>&1); rc=$?
  name=$(echo "$cmd" | grep -oE "tests/[^ ]+|-p [^ ]+" | head -1)
  echo "$rc	$name"
done
