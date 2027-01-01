#!/usr/bin/env bash
# app クローンを origin/main に早送りする（ローカルの未コミット差分があれば中止）。node_modules は /workspace 側の実体を使う。
set -euo pipefail
APP=/workspace/banma-hyo/app; cd "$APP"
git remote set-url --push origin DISABLED_NO_PUSH
git update-index --skip-worktree frontend/node_modules 2>/dev/null || true
git checkout -q -- frontend/dist 2>/dev/null || true   # vite build が追跡済み dist を書き換えるので戻す（dist はコミットしない）
git fetch -q origin
git switch -q main
if ! git diff --quiet || ! git diff --cached --quiet; then echo "未コミットの差分あり（中止）"; git status --short | head; exit 3; fi
git merge -q --ff-only origin/main
[ -d frontend/node_modules/vite ] || (cd frontend && rm -f node_modules && npm ci --no-audit --no-fund >/dev/null)
echo "app at $(git rev-parse --short HEAD) (origin/main $(git rev-parse --short origin/main))"
