#!/usr/bin/env python3
"""Race-level table 10/03-12/21: reproduction series (current logic) + published saved series. Read-only."""
import json, pandas as pd, numpy as np
rt=pd.read_csv('../high_moisture_3pct_analysis_20261220/work/race_table.csv')
rt=rt[rt.date>='2026-10-01'].copy()
L=json.load(open('../k_top3mass_forward_20261220/work/layers_new.json'))
pub=pd.read_csv('work/published_races.csv')
C={r['race_id']:r for r in json.load(open('../k_top3mass_forward_20261220/work/canonical_races_ext.json'))}
V=json.load(open('../sel_pick_deploy_20261217/repo/frontend/public/verified-results.json'))['races']
M=json.load(open('/workspace/banma-moisture-state/moisture_prediction_log.json'))['races']
Mact={ (x['race_id'] if isinstance(x,dict) else k): (x.get('actual_moisture') if isinstance(x,dict) else None) for k,x in (M.items() if isinstance(M,dict) else enumerate(M))}
def payouts(rid):
    if rid in V and (V[rid].get('payouts') or {}).get('trifecta'):
        return [(tuple(t['combo']),t['yen']) for t in V[rid]['payouts']['trifecta']]
    c=C.get(rid,{})
    return [(tuple(t['combo']),t['yen']) for t in c.get('trifecta_payouts') or []]
def official(rid):
    v=V.get(rid,{})
    for k in ('official_track_moisture_pct','official_measured_moisture_pct'):
        if v.get(k) is not None: return float(v[k])
    if Mact.get(rid) is not None: return float(Mact[rid])
    if C.get(rid,{}).get('moisture') is not None: return float(C[rid]['moisture'])
    return np.nan
def top3set(rid):
    v=V.get(rid)
    if v:
        return frozenset(int(f['umaban']) for f in v['finishes'] if f.get('finish') in (1,2,3))
    return None
def score(rid, box):
    b=frozenset(int(x) for x in box.split('-'))
    ps=payouts(rid)
    if not ps: return None,None
    # dead heat: hit if any trifecta winning combo is fully inside box
    got=[y for c,y in ps if set(c)<=b]
    return int(bool(got)), sum(got)
rows=[]
for _,r in rt.iterrows():
    rows.append(dict(rid=r.rid,date=r.date,layer=r.layer,box_repro=r.box_prod,yhat=r.yhat,official_rt=r.official))
for _,p in pub[pub.date=='2026-12-21'].iterrows():
    rows.append(dict(rid=p.rid,date=p.date,layer=L[p.rid],box_repro=p.box_pub,yhat=np.nan,official_rt=np.nan))  # 12/21 repro = published (current logic applied 12:13)
df=pd.DataFrame(rows)
df=df.merge(pub[['rid','box_pub','timing','recommended','moist_used','model_which','version','field']],on='rid',how='left')
df['official']=[official(r) for r in df.rid]
chk=[]
for _,r in df.iterrows():
    h,p=score(r.rid,r.box_repro); df.loc[_,'hit_repro']=h; df.loc[_,'pay_repro']=p
    if isinstance(r.box_pub,str):
        h,p=score(r.rid,r.box_pub); df.loc[_,'hit_pub']=h; df.loc[_,'pay_pub']=p
    ps=payouts(r.rid); df.loc[_,'tri_yen']=ps[0][1] if ps else np.nan
    df.loc[_,'n_tri']=len(ps)
# compare with race_table hits
mm=df.merge(rt[['rid','hit_prod','pay_prod']],on='rid')
print('repro hit mismatch vs race_table:',int((mm.hit_repro!=mm.hit_prod).sum()), 'pay mismatch:', int(((mm.pay_repro!=mm.pay_prod)&mm.pay_prod.notna()).sum()))
print(mm[(mm.hit_repro!=mm.hit_prod)|(mm.pay_repro!=mm.pay_prod)&mm.pay_prod.notna()][['rid','hit_repro','hit_prod','pay_repro','pay_prod','n_tri']])
df.to_csv('work/race_level_oct_dec21.csv',index=False)
pd.set_option('display.width',250)
print(df.groupby('date').agg(n=('rid','count'),hr=('hit_repro','sum'),pr=('pay_repro','sum'),hp=('hit_pub','sum'),pp=('pay_pub','sum'),off=('official','mean'),offrt=('official_rt','mean'),yh=('yhat','mean')).to_string())
