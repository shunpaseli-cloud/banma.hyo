#!/usr/bin/env python3
"""Published saved finish_score vs actual finish (Nov 6 onward), and saved-score rank of flown/surging horses. Read-only."""
import json,re,pandas as pd,numpy as np
from scipy import stats
B='/home/workdir/banma-hyo/validations/slump_29feat_20261221/'
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
P=json.load(open(D+'public/confidence-results.json'))['races']
for d in ['2026-11-14','2026-12-12','2026-12-19']:
    P+=json.load(open(D+'public/posthoc/posthoc_'+d+'.json'))['races']
S={}
for r in P:
    for p in r['predictions']:
        S[(r['race_id'],int(p['horse_id'].split('-')[-1]))]=p['finish_score']
rl=pd.read_csv(B+'work/race_level_env.csv')
def P_(d):
    if d<='2026-10-31': return 'P0'
    if d<='2026-11-15': return 'P1'
    if d<='2026-12-19': return 'P2'
    return 'P3'
h=pd.read_csv(B+'work/horse_full_with_finish.csv')
h['saved']=[S.get((r,int(n)),np.nan) for r,n in zip(h.rid,h.no)]
rows=[]
for rid,g in h.groupby('rid'):
    gg=g.dropna(subset=['saved'])
    if len(gg)<3: continue
    rows.append((rid, stats.spearmanr(gg.saved,-gg.finish)[0]))
c=pd.DataFrame(rows,columns=['rid','rho_saved']).merge(rl[['rid','date','layer','hit_act','box_pub','official']],on='rid')
c['per']=c.date.map(P_)
print('saved score coverage races', len(c))
print(c.pivot_table(index='per',columns='layer',values='rho_saved',aggfunc='mean').round(3))
print(c.groupby('per').rho_saved.mean().round(3))
print(c.groupby('date').rho_saved.mean().round(3).to_dict())
# flown vs surging by saved-score rank
out=[]
for _,r in c.iterrows():
    g=h[(h.rid==r.rid)].dropna(subset=['saved']).copy()
    g['rk']=g.saved.rank(ascending=False,method='min')
    box=set(int(x) for x in r.box_pub.split('-'))
    fl=g[g.no.isin(box)&(g.finish>3)]; su=g[~g.no.isin(box)&(g.finish<=3)]
    out.append(dict(rid=r.rid,per=r.per,layer=r.layer,hit=r.hit_act,fl_rank=fl.rk.mean() if len(fl) else np.nan,su_rank=su.rk.mean() if len(su) else np.nan,
        su_rank_le5=(su.rk<=5).mean() if len(su) else np.nan, su_n=len(su)))
o=pd.DataFrame(out)
m=o[o.hit==0]
print(m.groupby('per')[['fl_rank','su_rank','su_rank_le5']].mean().round(3))
print(m.groupby(['per','layer'])[['fl_rank','su_rank']].mean().round(2))
c.to_csv(B+'work/saved_score_rank_corr.csv',index=False); o.to_csv(B+'work/saved_score_flown_surging.csv',index=False)
# moisture relation
rl['per']=rl.date.map(P_)
for col in ['hit_act','hit_repro']:
    print(col, 'spearman official moisture vs hit (all races):', stats.spearmanr(rl.official, rl[col])[:2])
    x=rl[rl.date>='2026-11-01']
    print(col, 'Nov1-Dec21:', stats.spearmanr(x.official, x[col])[:2])
