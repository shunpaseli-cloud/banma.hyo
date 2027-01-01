cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
for f in 00176 00199 00311 00312 00228; do echo "== $f"; grep -o "RD[A-Za-z_]*\(\.[a-z_]\+\|\[[^]]*\]\)" ${f}_TS.txt | sort | uniq -c | head -20; grep -o "race_dataset.csv[^\n]\{0,200\}" ${f}_TS.txt | head -3; done
