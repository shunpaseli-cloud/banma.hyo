import re, os, json
T = '/workspace/banma-hyo/recovery/transcripts/subagent_b31151c6_t211_transcript.txt'
lines = open(T, errors='replace').read().split('\n')
print('lines', len(lines))
keys = ['consensus_rain_apply', 'settle.py', 'three_way_settle', 'graded_p4_apply', 'consensus_rain_settle', 'prod_predict', 'run_moisture_night', 'retrain_and_rank', 'moisture_night']
for i, l in enumerate(lines, 1):
    if '"command"' in l or 'command:' in l or 'shell({' in l:
        for k in keys:
            if k in l and re.search(r'\b(cat|sed|head|tail|nl|awk)\b', l):
                m = re.search(r'command:`(.*?)`\}', l)
                cmd = m.group(1) if m else l[:300]
                print(i, k, '|', cmd[:400])
                break
