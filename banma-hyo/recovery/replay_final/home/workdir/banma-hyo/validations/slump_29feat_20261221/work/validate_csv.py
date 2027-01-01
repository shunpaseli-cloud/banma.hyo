import json, numpy as np, pandas as pd
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/'
P=json.load(open(D+'public/confidence-results.json'))['races']
for d in ['2026-11-14','2026-12-12','2026-12-19']:
    P+=json.load(open(D+'public/posthoc/posthoc_'+d+'.json'))['races']
MR=json.load(open(D+'src/data/learned_model_rain.json')); MN=json.load(open(D+'src/data/learned_model.json'))
feat=MR['features']
def apply(m,x):
    s=m['b'][0]
    for j,v in enumerate(x):
        sd=max(m['sd'][j] or 0,1e-9); v=m['mu'][j] if v is None or (isinstance(v,float) and np.isnan(v)) else v
        s+=m['b'][j+1]*(v-m['mu'][j])/sd
    return s
saved={}
for r in P:
    for p in r['predictions']:
        saved[(r['race_id'],int(p['horse_id'].split('-')[-1]))]=(p.get('raw_finish_score'),(r.get('model') or {}).get('which'), r['snapshot_timing'])
for fn in ['work/horse_features29_full.csv','work/horse_features29_aspred.csv']:
    h=pd.read_csv(fn)
    out=[]
    for _,x in h.iterrows():
        k=(x.rid,int(x.no))
        if k not in saved: continue
        raw,which,t=saved[k]
        m=(MR if which=='rain' else MN)['final']['finish']
        b=apply(m,[x[f] for f in feat])
        out.append((x.date, abs(b-raw)<0.0015, b-raw))
    o=pd.DataFrame(out,columns=['date','ok','diff'])
    print(fn); print(o.groupby('date').agg(n=('ok','size'),ok=('ok','sum'),med_absdiff=('diff',lambda s: round(s.abs().median(),4))).T.to_string())
