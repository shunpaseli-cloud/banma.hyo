#!/bin/bash
cd /home/workdir/banma-hyo/validations/results_tap_detail_20261228/repo/frontend
node scripts/sync_comment_style.mjs >/dev/null 2>&1
cmds=$(node -e 'console.log(require("./package.json").scripts.test)')
IFS='&' read -ra parts <<< "$cmds"
for c in "${parts[@]}"; do c=$(echo "$c" | sed 's/^ *//;s/ *$//'); [ -z "$c" ] && continue; out=$(eval "$c" 2>&1); code=$?; echo "[$code] $c :: $(echo "$out" | grep -E 'AssertionError|Error|PASS|OK' | head -1 | cut -c1-140)"; done
