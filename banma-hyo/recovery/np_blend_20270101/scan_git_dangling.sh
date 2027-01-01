#!/bin/bash
out=/workspace/banma-hyo/recovery/np_blend_20270101/git_dangling_blobs.txt
: > "$out"
for g in $(find /workspace /cursor/stores /home/box -xdev -name .git -maxdepth 6 -not -path '*/node_modules/*' 2>/dev/null); do
  d=$(dirname "$g")
  git -C "$d" fsck --dangling --no-reflogs 2>/dev/null | awk '/dangling|unreachable/ {print $3}' | while read o; do
    t=$(git -C "$d" cat-file -t "$o" 2>/dev/null)
    if [ "$t" = blob ]; then
      s=$(git -C "$d" cat-file -s "$o")
      h=$(git -C "$d" cat-file -p "$o" 2>/dev/null | head -c 300 | tr '\n\0' '  ')
      printf '%s %s %s %s\n' "$d" "$o" "$s" "${h:0:160}" >> "$out"
    fi
  done
done
