
import os, re, collections
roots=['/workspace/banma-hyo/recovery','/workspace/banma-hyo/t211_transcript.txt','/workspace/banma-v2-rebuild/_transcripts','/workspace/banma-v2-rebuild/_recover_work','/workspace/banma-hyo/validations/_recovery_lambda2_work']
files=[]
for root in roots:
    if os.path.isfile(root): files.append(root); continue
    for dp,dn,fn in os.walk(root):
        if 'np_blend_20270101' in dp: continue
        for f in fn:
            files.append(os.path.join(dp,f))
names=['_baseline_race.csv','_baseline_horse_scores.csv','_race_features.pkl','miss_deep_dive_20261228/_horses.pkl','_starts_features.pkl','_zb_horses.pkl','horse_rides_dataset.csv','replay_horse_scores.csv','_race_boxes_by_condition.csv','_wf_prev_jkhist.npz','_starts.pkl','_starts_comeback_features.pkl']
cnt=collections.Counter(); ex=collections.defaultdict(list)
for p in files:
    try: t=open(p,encoding='utf-8',errors='replace').read()
    except: continue
    t2=t.replace('\\n','\n')
    for n in names:
        for m in re.finditer(re.escape(n), t2):
            cnt[n]+=1
    # look for sha lines
    for line in t2.split('\n'):
        if re.search(r'\b[0-9a-f]{64}\b', line) and any(n.split('/')[-1] in line for n in names):
            ex['sha'].append((p, line.strip()[:300]))
        if re.search(r'(bytes|バイト)', line) and any(n.split('/')[-1] in line for n in names) and re.search(r'\d{5,}', line):
            ex['size'].append((p, line.strip()[:300]))
for n in names: print(n, cnt[n])
for k in ex:
    print('==',k,len(ex[k]))
    seen=set()
    for p,l in ex[k]:
        if l in seen: continue
        seen.add(l); print('  ', os.path.basename(p), '|', l)
        if len(seen)>40: break
