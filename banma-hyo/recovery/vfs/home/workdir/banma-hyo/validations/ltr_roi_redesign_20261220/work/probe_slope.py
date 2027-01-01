import json, pandas as pd, numpy as np
from collections import defaultdict
uni=json.load(open('/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/races_unified_20261214.json'))
hist=defaultdict(list); out={}; bydate=defaultdict(list)
for r in uni: bydate[r['date']].append(r)
for d in sorted(bydate):
    pend=[]
    for r in bydate[d]:
        st=[h for h in r['horses'] if h.get('starter')]
        n=len(st)
        for h in st:
            out[(r['rid'],int(h['no']))]=[p['nf'] for p in hist[h['key']][::-1][:8]]
            fin=h.get('finish'); stt=h.get('status')
            rk = n+1 if (stt in ('did_not_finish','disqualified') or fin is None) else int(fin)
            nf = 0.0 if rk==n+1 else (n-rk)/(n-1) if n>1 else np.nan
            pend.append((h['key'],dict(nf=nf)))
    for k,v in pend: hist[k].append(v)
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
H=[out[(r,int(u))] for r,u in zip(F.rid,F.umaban)]
b=F.form_slope.values
for K in (2,3,4,5,6):
  for mode in ('slope','diff_recent_minus_older_mean','last_minus_mean_prev'):
    a=[]
    for h in H:
        x=np.array(h[:K],float)
        if len(x)<2 or not np.isfinite(x).all(): a.append(np.nan); continue
        if mode=='slope':
            xc=x[::-1]; a.append(np.polyfit(np.arange(len(x)),xc,1)[0])
        elif mode=='diff_recent_minus_older_mean':
            a.append(x[0]-x[1:].mean())
        else:
            a.append(np.mean(x[:max(1,K//2)])-np.mean(x[max(1,K//2):]))
    a=np.array(a); ok=np.isfinite(a)&np.isfinite(b)
    print(K,mode,round(np.isclose(a[ok],b[ok],atol=1e-6).mean(),4), round(np.corrcoef(a[ok],b[ok])[0,1],4), round((np.isnan(a)==np.isnan(b)).mean(),4))
print('----')
for i in [0,1,8,31]:
    h=H[i]; print(b[i], [round(x,4) for x in h], 'd5', h[0]-np.mean(h[1:5]))
# maybe slope uses rank instead of nf, or includes current? check linear combos
a=np.array([0.8*(h[0]-np.mean(h[1:5])) if len(h)>=5 and np.isfinite(h[:5]).all() else np.nan for h in H])
ok=np.isfinite(a)&np.isfinite(b); print('slope*0.8', np.isclose(a[ok],b[ok]).mean(), (np.isnan(a)==np.isnan(b)).mean())
a=np.array([(h[0]-np.mean(h[1:5]))*len(h[:5])/(len(h[:5])-1)*0.8 if len(h)>=5 else np.nan for h in H])
bad=np.where(~(np.isclose(np.nan_to_num(a,nan=-9),np.nan_to_num(b,nan=-9))))[0]
print(len(bad))
for i in bad[:12]:
    print(F.iloc[i].rid, F.iloc[i].umaban, b[i], a[i], [round(x,4) for x in H[i]], F.iloc[i].horse_starts)
