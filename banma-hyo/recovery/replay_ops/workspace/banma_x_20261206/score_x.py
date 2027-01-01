import json
d=json.load(open('x_predictions_20261206.json'))
c=json.load(open('/workspace/banma_results_20261206_publish/compare.json'))
res={r['race_no']:r for r in c['races']}
banma={str(k):v['box'] for k,v in d['banma'].items()}; banma['4']=[10,4,5]
rows=[];out={}
def score(name,picks):
    s=dict(n=0,box=0,box_yen=0,h_win=0,h_top3=0,hn=0,races=[],skipped=[])
    for r in range(1,13):
        p=picks.get(str(r))
        if not p: continue
        um=p.get('umaban') if isinstance(p,dict) else p
        hon=p.get('honmei') if isinstance(p,dict) else um[0]
        top=res[r]['top3']
        if hon is not None:
            s['hn']+=1; s['h_win']+=hon==top[0]; s['h_top3']+=hon in top
        if um and len(um)>=3:
            if r==4 and 2 in um[:3] and name!='ばん馬表': s['skipped'].append(r); continue
            s['n']+=1
            if set(um[:3])==set(top):
                s['box']+=1; s['box_yen']+=res[r]['trifecta'][0]['yen']; s['races'].append(r)
    return s
out['ばん馬表']=score('ばん馬表',{k:{'umaban':v,'honmei':v[0]} for k,v in banma.items()})
for k,v in d['sources'].items(): out[k]=score(k,v['picks'])
json.dump(out,open('x_scored_20261206.json','w'),ensure_ascii=False,indent=1)
for k,s in out.items(): print(k,s)
# per race honmei
for r in range(1,13):
    print(r,res[r]['top3'],{k:(v['picks'].get(str(r),{}) or {}).get('honmei') for k,v in d['sources'].items()})
