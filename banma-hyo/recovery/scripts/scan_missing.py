import os, re, sys
roots = ['/workspace/banma-hyo/recovery/transcripts', '/home/box/.cursor/projects/workspace/terminals', '/home/box/.cursor/projects/workspace/agent-tools', '/workspace/banma-hyo/validations/_recovery_lambda2_work']
names = ['retrain_and_rank', 'run_moisture_night', 'consensus_rain_apply', 'three_way_settle', 'graded_p4', 'consensus_rain_settle', 'prod_predict.py', 'comparison_before_after', 'feature29_retrained', 'メムロボブサップ', 'moisture_night', 'settle.py', 'graded']
files = []
for root in roots:
    for dp, dn, fn in os.walk(root):
        for f in fn:
            files.append(os.path.join(dp, f))
print('files', len(files))
hits = {n: [] for n in names}
for p in files:
    try:
        with open(p, 'r', errors='replace') as fh:
            txt = fh.read()
    except Exception as e:
        continue
    for n in names:
        c = txt.count(n)
        if c:
            hits[n].append((c, p, len(txt)))
for n in names:
    hs = sorted(hits[n], reverse=True)
    print(f'== {n}: {len(hs)} files')
    for c, p, sz in hs[:8]:
        print('   ', c, sz, p)
