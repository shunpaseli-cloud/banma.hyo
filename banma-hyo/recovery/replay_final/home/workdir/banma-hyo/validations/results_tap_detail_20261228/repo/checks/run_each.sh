#!/bin/bash
# run each test command of npm test separately
cd "$(dirname "$0")/../repo/frontend"
node scripts/sync_comment_style.mjs >/dev/null 2>&1
cmds=$(node -e 'console.log(require("./package.json").scripts.test)')
IFS='&' read -ra parts <<< "$cmds"
i=0
for c in "${parts[@]}"; do c=$(echo "$c" | sed 's/^ *//;s/ *$//'); [ -z "$c" ] && continue; out=$(eval "$c" 2>&1); code=$?; echo "[$code] $c :: $(echo "$out" | grep -E 'AssertionError|Error|PASS|OK|ok' | head -1 | cut -c1-160)"; i=$((i+1)); done
