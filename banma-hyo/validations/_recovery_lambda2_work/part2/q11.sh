cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
f=$(grep -l "prerace_moist  pred_prevday_moisture" 0*_result.txt | head -2); echo $f
for x in $f; do grep -o "prerace_moist  pred_prevday_moisture.\{0,3000\}" $x | head -c 3000; echo; done
grep -l "prerace_src" 0*_result.txt | head
