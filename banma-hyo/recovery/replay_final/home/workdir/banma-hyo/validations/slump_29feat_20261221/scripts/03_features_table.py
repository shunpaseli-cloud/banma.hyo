#!/usr/bin/env python3
"""Horse-level 29-feature table. Two variants:
  full   : current production history (results through 12/20) -> point-in-time full history
  aspred : history as it stood when 11/06-12/19 predictions were saved (results through 11/01 R10, past cards 1770-1774)
est_moist is replaced by the saved feature_estimate_pct (published rows); derived moist_x_* recomputed.
"""
import json, pandas as pd, numpy as np
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
P=json.load(open(D+'public/confidence-results.json'))['races']
for d in ['2026-11-14','2026-12-12','2026-12-19']:
    P+=json.load(open(D+'public/posthoc/posthoc_'+d+'.json'))['races']
fe={}; mw={}
for r in P:
    fe[r['race_id']]=(r.get('moisture') or {}).get('feature_estimate_pct')
    mw[r['race_id']]=(r.get('model') or {}).get('which')
# Nov 2: no snapshot; estimate from training weather (histfc) if bundled missing
T=json.load(open(D+'analysis/moisture_v2/training_weather_daily.json'))['days']
def est(date):
    from datetime import date as dt, timedelta
    dd=lambda d,k:(dt.fromisoformat(d)+timedelta(days=k)).isoformat()
    a=T.get(date)
    if not a or a.get('precipitation_sum') is None: return None
    b=T.get(dd(date,-1),{}); c=T.get(dd(date,-2),{})
    et3=(a.get('et0_fao_evapotranspiration') or 0)+(b.get('et0_fao_evapotranspiration') or 0)+(c.get('et0_fao_evapotranspiration') or 0)
    v=2.330+0.036*a['precipitation_sum']+0.038*(b.get('precipitation_sum') or 0)+0.002*(a.get('relative_humidity_2m_mean') or 70)-0.132*et3
    return round(min(8,max(0.5,v))*10)/10
print('est 11/02', est('2026-11-02'), 'est 10/31', est('2026-10-31'))
def load(fn, variant):
    F=json.load(open(fn)); feat=F.pop('__features')
    rows=[]
    for rid,v in F.items():
        e=fe.get(rid)
        if e is None and v['date']=='2026-11-02': e=est('2026-11-02')
        for h in v['horses']:
            x=list(h['x29'])
            if e is not None and v['date']>='2026-11-02':
                x[0]=e
                x[13]=e*x[2] if x[2] is not None else None
                x[14]=e*x[1] if x[1] is not None else None
            row=dict(rid=rid,date=v['date'],no=h['u'],name=h['name'],age=h['age'],sex=h['sex'],variant=variant,
                     prod_score_dump=h['prod_score'],score_model=h['score_model'],src=v['src'],model_which=mw.get(rid))
            row.update({f:x[j] for j,f in enumerate(feat)})
            rows.append(row)
    return pd.DataFrame(rows), feat
full,feat=load('work/features29.json','full')
asp,_=load('work/features29_aspred.json','aspred')
full.to_csv('work/horse_features29_full.csv',index=False)
asp.to_csv('work/horse_features29_aspred.csv',index=False)
# validate base learned score vs saved raw_finish_score
MN=json.load(open(D+'src/data/learned_model.json')); MR=json.load(open(D+'src/data/learned_model_rain.json'))
def apply(m,x):
    s=m['b'][0]
    for j,v in enumerate(x):
        sd=max(m['sd'][j] or 0,1e-9); v=m['mu'][j] if v is None or (isinstance(v,float) and np.isnan(v)) else v
        s+=m['b'][j+1]*(v-m['mu'][j])/sd
    return s
saved={}
for r in P:
    for p in r['predictions']:
        saved[(r['race_id'],int(p['horse_id'].split('-')[-1]))]=(p.get('raw_finish_score'), r['race_date'], (r.get('model') or {}).get('which'))
for nm,df in [('full',full),('aspred',asp)]:
    ok={}; n={}
    for _,h in df.iterrows():
        k=(h.rid,h.no)
        if k not in saved: continue
        raw,date,which=saved[k]
        M=MR if which=='rain' else MN
        m=(M['snapshots'].get(date) or M['final'])['finish']
        b=apply(m,[h[f] for f in feat])
        n[date]=n.get(date,0)+1
        if raw is not None and abs(b-raw)<0.0015: ok[date]=ok.get(date,0)+1
    print(nm, {d:(ok.get(d,0),n[d]) for d in sorted(n)})
