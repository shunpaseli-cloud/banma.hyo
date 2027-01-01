cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
for v in v3 v4 v4b v4c v4d v4e v4f; do echo "== $v: $(grep -lE "horse_scores_2019_2026_${v}\.csv" 0*_TS.txt 0*_Shell.txt | tr "\n" " ")"; done
