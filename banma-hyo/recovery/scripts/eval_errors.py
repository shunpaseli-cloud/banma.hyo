import json, glob, os, subprocess, collections
ML='/workspace/banma-hyo/recovery/transcripts/main_lambda'
errs=collections.Counter(); samples=collections.defaultdict(list)
for fn in sorted(glob.glob(ML+'/subagents/*.txt')):
    jobs=[]
    for i,l in enumerate(open(fn,errors='replace'),1):
        if not l.startswith('{'): continue
        try: m=json.loads(l)
        except Exception: continue
        cont=m.get('message',m).get('content')
        if not isinstance(cont,list): continue
        for x in cont:
            if x.get('type')=='tool_use' and isinstance(x.get('input'),dict) and isinstance(x['input'].get('code'),str):
                jobs.append(dict(id=i, code=x['input']['code']))
    if not jobs: continue
    p=subprocess.run(['node','/workspace/banma-hyo/recovery/scripts/cell_eval.mjs'], input='\n'.join(json.dumps(j) for j in jobs), capture_output=True, text=True, errors='replace')
    for line in p.stdout.split('\n'):
        if not line.startswith('{'): continue
        try: o=json.loads(line)
        except Exception: continue
        if o.get('err'):
            e=o['err'][:70]
            errs[e]+=1
            if len(samples[e])<3:
                code=next(j['code'] for j in jobs if j['id']==o['id'])
                samples[e].append((os.path.basename(fn), o['id'], code[:300].replace('\n',' | ')))
for e,c in errs.most_common(15):
    print(c, e)
    for s in samples[e][:2]: print('     ', s)
