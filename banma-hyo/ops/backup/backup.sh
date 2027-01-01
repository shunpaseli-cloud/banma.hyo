#!/usr/bin/env bash
# ばん馬表 wipe-prevention backup. Safe to rerun. Never touches main / gh-pages, never force-pushes.
# Usage: bash /workspace/banma-hyo/ops/backup/backup.sh
set -u
cd /workspace/banma-hyo/ops/backup || exit 2
exec python3 /workspace/banma-hyo/ops/backup/backup.py "$@"
