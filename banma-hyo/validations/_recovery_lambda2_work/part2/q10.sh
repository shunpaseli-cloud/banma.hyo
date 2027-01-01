cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
grep -oh ".\{0,200\}prerace_src.\{0,300\}" 0*_result.txt 0*_TS.txt | grep -v "^rid,date" | head -12
echo; grep -oh ".\{0,300\}pred_prevday_moisture.\{0,300\}" 00199_TS.txt | head -3
