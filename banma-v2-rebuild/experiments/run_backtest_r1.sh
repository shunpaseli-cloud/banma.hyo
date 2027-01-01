#!/bin/bash
cd /workspace/banma-v2-rebuild
cat experiments/backtest_r1_jobs.txt | xargs -P 3 -L 1 ./venv/bin/python experiments/train_np_models_r1.py > logs/backtest_r1.log 2>&1
echo ALLDONE >> logs/backtest_r1.log
