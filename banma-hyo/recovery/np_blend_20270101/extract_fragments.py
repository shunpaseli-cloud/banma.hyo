
import os, re, json, collections
roots=['/workspace/banma-hyo/recovery','/workspace/banma-hyo/t211_transcript.txt','/workspace/banma-v2-rebuild/_transcripts','/workspace/banma-v2-rebuild/_recover_work',]
files=[]
for root in roots:
    if os.path.isfile(root): files.append(root); continue
    for dp,dn,fn in os.walk(root):
        for f in fn:
            p=os.path.join(dp,f)
            if os.path.getsize(p) < 500_000_000: files.append(p)
headers = {
 'baseline_horse': 'rid,date,layer,modeled,umaban,score,finish,lowj,mem',
 'baseline_race': 'rid,date,layer,modeled,pays,top3set,deadheat,keys,hit,pay,zero,box',
}
rowpats = {
 'baseline_horse': re.compile(r'20\d{6}-R\d\d,20\d\d-\d\d-\d\d,(?:≤3歳|≥4歳平場|重賞),(?:True|False),\d+,-?\d[\d.e-]*(?:,[\d.]+|nan|),(?:True|False),(?:True|False|)'),
}
found=collections.defaultdict(set)
where=collections.defaultdict(set)
for p in files:
    try:
        t=open(p,encoding='utf-8',errors='replace').read()
    except Exception: continue
    if '\\n' in t:
        t=t.replace('\\n','\n').replace('\\"','"')
    for m in rowpats['baseline_horse'].finditer(t):
        found['baseline_horse'].add(m.group(0)); where['baseline_horse'].add(p)
    for k,h in headers.items():
        if h in t: where['hdr_'+k].add(p)
for k,v in found.items():
    print(k, 'unique rows', len(v))
for k,v in where.items():
    print(k, len(v)); 
    for p in sorted(v)[:15]: print('   ', p)
os.makedirs('/workspace/banma-hyo/recovery/np_blend_20270101/fragments', exist_ok=True)
with open('/workspace/banma-hyo/recovery/np_blend_20270101/fragments/baseline_horse_rows.txt','w') as f:
    for r in sorted(found['baseline_horse']): f.write(r+'\n')
