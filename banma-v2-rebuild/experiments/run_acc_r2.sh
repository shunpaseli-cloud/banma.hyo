#!/bin/bash
cd /workspace/banma-v2-rebuild
cat experiments/acc_r2_jobs.txt | xargs -P 4 -L 1 ./venv/bin/python experiments/train_np_models_acc_r2.py > logs/acc_r2.log 2>&1
echo ALLDONE >> logs/acc_r2.log
