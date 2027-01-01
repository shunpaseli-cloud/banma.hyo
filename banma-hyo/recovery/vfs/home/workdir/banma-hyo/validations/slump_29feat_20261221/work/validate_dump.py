import json, numpy as np, pandas as pd, sys
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
P=json.load(open(D+'public/confidence-results.json'))['races']
for d in ['2026-11-14','2026-12-12','2026-12-19']:
    P+=json.load(open(D+'public/posthoc/posthoc_'+d+'.json'))['races']
MR=json.load(open(D+'src/data/learned_model_rain.json')); MN=json.load(open(D+'src/data/learned_model.json'))
def apply(m,x):
    s=m['b'][0]
    for j,v in enumerate(x):
        sd=max(m['sd'][j] or 0,1e-9); v=m['mu'][j] if v is None else v
        s+=m['b'][j+1]*(v-m['mu'][j])/sd
    return s
saved={}
for r in P:
    for p in r['predictions']:
        saved[(r['race_id'],int(p['horse_id'].split('-')[-1]))]=(p.get('raw_finish_score'),p.get('finish_score'),r['moisture'].get('feature_estimate_pct'),(r.get('model') or {}).get('which'))
for fn in sys.argv[1:]:
    F=json.load(open(fn)); feat=F.pop('__features')
    rows=[]
    for rid,v in F.items():
        for h in v['horses']:
            k=(rid,h['u'])
            if k not in saved: continue
            raw,fs,e,which=saved[k]
            m=(MR if which=='rain' else MN)['final']['finish']
            x=list(h['x29'])
            b0=apply(m,x)
            x2=list(x)
            if e is not None:
                x2[0]=e
                if x[2] is not None: x2[13]=e*x[2]
                if x[1] is not None: x2[14]=e*x[1]
            rows.append(dict(date=v['date'],rid=rid,u=h['u'],raw=raw,fs=fs,b0=b0,b2=apply(m,x2),prod=h['prod_score'],e=e,est=x[0],which=which))
    df=pd.DataFrame(rows)
    g=df.groupby('date').apply(lambda q: pd.Series(dict(n=len(q), m_raw=(abs(q.b0-q.raw)<0.0015).sum(), m_raw_e=(abs(q.b2-q.raw)<0.0015).sum(), m_prod_fs=(abs(q['prod']-q.fs)<0.0015).sum(), m_prod_raw=(abs(q['prod']-q.raw)<0.0015).sum(), est=q.est.iloc[0], e=q.e.iloc[0], which=q.which.iloc[0])), include_groups=False)
    print(fn); print(g.to_string())
