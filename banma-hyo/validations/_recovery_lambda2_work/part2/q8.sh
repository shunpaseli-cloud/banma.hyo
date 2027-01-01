cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
grep -oh "a_history_2019_2022_v2.csv',usecols=[^]]*]" 0*_TS.txt | sort | uniq -c
grep -l "a_history_2019_2022_v2.csv',usecols" 0*_TS.txt | tr '\n' ' '
echo; grep -oh "race_dataset.csv',e[^\n]\{0,120\}" 0*_TS.txt | sort | uniq -c
grep -l "race_dataset.csv" 00{113..430}_TS.txt | tr '\n' ' '
echo; tail -2 /workspace/banma-hyo/recovery_replay_lambda2/logs/replay.log
