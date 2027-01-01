#!/usr/bin/env python3
"""Published (saved snapshot / posthoc) race table 11/06-12/21, read-only."""
import json, re, pandas as pd
F='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/public/'
P=json.load(open(F+'confidence-results.json'))['races']
for d in ['2026-11-14','2026-12-12','2026-12-19']:
    P+=json.load(open(F+f'posthoc/posthoc_{d}.json'))['races']
V=json.load(open(F+'verified-results.json'))['races']
rows=[]
for r in P:
    rid=r['race_id']; sm=r['selection_meta']
    box=sorted(int(re.match(r'(\d+)',s).group(1)) for s in sm['box_horses'])
    res=V.get(rid) or r.get('result') or {}
    fin=[f for f in res.get('finishes',[]) if f.get('finish') in (1,2,3)]
    top3=sorted(int(f['umaban']) for f in fin)
    tri=(res.get('payouts') or {}).get('trifecta') or []
    # hit: box set equals set of horses finishing <=3 (dead heat handling: any trifecta combo within box)
    hit=None; pay=0
    if len(top3)>=3:
        combos=[tuple(t['combo']) for t in tri]
        hit=int(any(set(c)<=set(box) for c in combos)) if combos else int(set(top3)==set(box))
        pay=sum(t['yen'] for t in tri if set(t['combo'])<=set(box)) if hit else 0
    rows.append(dict(rid=rid,date=r['race_date'],race_no=r['race_no'],timing=r.get('snapshot_timing'),version=r.get('snapshot_version'),
        saved_at=r.get('snapshot_saved_at'),recommended=int(bool(r.get('recommended'))),box_pub='-'.join(map(str,box)),
        top3='-'.join(map(str,top3)),hit_pub=hit,pay_pub=pay,moist_used=sm.get('track_moisture'),
        official=res.get('official_measured_moisture_pct'),is_grade=int(bool(sm.get('is_grade'))),field=sm.get('field_size'),
        model_which=(r.get('model') or {}).get('which'),box_method=sm.get('box_method'),race_name=r['race_name'],
        tri_yen=(tri[0]['yen'] if tri else None), n_top3=len(top3)))
df=pd.DataFrame(rows).sort_values('rid')
df.to_csv('work/published_races.csv',index=False)
print(len(df)); print(df.groupby('date').agg(n=('rid','count'),hits=('hit_pub','sum'),pay=('pay_pub','sum'),t=('timing','first'),off=('official','mean'),mu=('moist_used','mean'),dh=('n_top3',lambda s:(s!=3).sum())))
print(df[df.n_top3!=3][['rid','top3','box_pub','hit_pub']])
