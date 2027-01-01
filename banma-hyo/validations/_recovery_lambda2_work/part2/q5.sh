grep -o ".\{300\}_baseline_race.csv.\{300\}" /workspace/banma-hyo/recovery/transcripts/heiko_rebuild.jsonl | head -3
echo ======
grep -o ".\{200\}race_dataset.csv.\{300\}" /workspace/banma-hyo/t211_transcript.txt | head -4
echo ======
find /workspace -maxdepth 4 \( -name '*baseline_race*' -o -name 'baseline_race_outcomes*' -o -name '*race_dataset*' \) 2>/dev/null | head
ls /workspace/banma-hyo/
