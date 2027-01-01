
import os, re, collections
roots=['/workspace/banma-hyo/recovery','/workspace/banma-hyo/t211_transcript.txt','/workspace/banma-v2-rebuild/_transcripts','/workspace/banma-v2-rebuild/_recover_work','/workspace/banma-hyo/validations/_recovery_lambda2_work']
files=[]
for root in roots:
    if os.path.isfile(root): files.append(root); continue
    for dp,dn,fn in os.walk(root):
        if 'np_blend_20270101' in dp: continue
        for f in fn: files.append(os.path.join(dp,f))
names=['_baseline_race.csv','_baseline_horse_scores.csv','_race_features.pkl','_horses.pkl','_starts_features.pkl','_zb_horses.pkl']
res=collections.defaultdict(set)
for p in files:
    try: t=open(p,encoding='utf-8',errors='replace').read()
    except: continue
    t=t.replace('\\n','\n').replace('\\"','"')
    for line in t.split('\n'):
        for n in names:
            if n in line:
                # wc -l style or ls -l style or sha
                if re.search(r'(^|\s)\d{4,}\s+\S*'+re.escape(n), line) or re.search(re.escape(n)+r'\s+\d{4,}', line) or re.search(r'\b[0-9a-f]{40,64}\b', line) or re.search(r'-\w{9}\s+\d+\s+\w+\s+\w+\s+\d{4,}', line):
                    res[n].add(line.strip()[:260])
for n in names:
    print('=====', n, len(res[n]))
    for l in sorted(res[n])[:25]: print('   ', l)
