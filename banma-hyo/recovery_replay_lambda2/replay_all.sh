#!/bin/bash
NODE=$(which node); cd /workspace/banma-hyo/recovery_replay_lambda2
for f in $(ls /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls/0*_TS.txt /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls/0*_Shell.txt 2>/dev/null | sort); do
  n=$(basename $f | cut -c1-5); [ $((10#$n)) -gt 430 ] && continue
  echo "== $n $(date +%T)" >> logs/replay.log
  timeout 15 $NODE runcell.mjs $f > logs/cell_$n.out 2>&1; echo "rc=$?" >> logs/replay.log
done
echo REPLAYDONE >> logs/replay.log
