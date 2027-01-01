import json,glob,collections
import pandas as pd
man=json.load(open('/workspace/banma-hyo/data_dig_lambda2/outputs/_sources_manifest_recovery.json'))
rows=[]
for m in man:
    for r in json.load(open(m['path']))['tables']['horselist']:
        if r['着順'].strip()=='' or not r['着順'].strip().isdigit():
            rows.append((r['競走年月日'],r['着順'],r['タイム'],r['着差'],r['人気'],r['馬体重'],r['馬体重増減'],r['負担重量']))
d=pd.DataFrame(rows,columns=['d','fin','time','diff','pop','bw','bwd','burden'])
print(len(d))
for c in ['fin','time','diff','pop','bw','bwd']: print(c, d[c].value_counts().head(8).to_dict())
print(collections.Counter((bool(t.strip()), bool(p.strip()), bool(b.strip())) for t,p,b in zip(d.time,d['pop'],d.bw)))
# burden parse
allb=collections.Counter()
for m in man[::12]:
    for r in json.load(open(m['path']))['tables']['horselist']: allb[r['負担重量'][:6]]+=1
print(list(allb.items())[:15])
