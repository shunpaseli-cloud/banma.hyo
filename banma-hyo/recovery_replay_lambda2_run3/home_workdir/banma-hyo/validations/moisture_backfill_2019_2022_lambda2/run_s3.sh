set -e
export PYTHONDONTWRITEBYTECODE=1
python3 stageB_features_v3mb.py > log_B.txt 2>&1
python3 stageB_patch_v4mb.py >> log_B.txt 2>&1
python3 stageB_patch_v5mb.py >> log_B.txt 2>&1
python3 stageC_scores_v5mb.py > log_C.txt 2>&1
python3 stageD_evaluate_v4mb.py > log_D.txt 2>&1
python3 ablation_mb.py > log_ablation.txt 2>&1
echo ALLDONE >> log_D.txt
