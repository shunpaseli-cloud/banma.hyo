import json, pandas as pd, numpy as np, unicodedata, datetime
from collections import defaultdict
N=lambda s: unicodedata.normalize('NFKC',str(s or '')).replace(' ','').replace('　','')
uni=json.load(open('/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/races_unified_20261214.json'))
hist=defaultdict(list); out={}
bydate=defaultdict(list)
for r in uni: bydate[r['date']].append(r)
for d in sorted(bydate):
    pend=[]
    for r in bydate[d]:
        st=[h for h in r['horses'] if h.get('starter')]
        n=len(st)
        for h in st:
            Hs=hist[h['key']]
            prev=Hs[::-1]
            nfs=[p['nf'] for p in prev]
            f=dict()
            f['form_last1']=nfs[0] if nfs else np.nan
            # slope?
            out[(r['rid'],int(h['no']))]=f
            fin=h.get('finish'); stt=h.get('status')
            rk = n+1 if (stt in ('did_not_finish','disqualified') or fin is None) else int(fin)
            nf = 0.0 if rk==n+1 else (n-rk)/(n-1) if n>1 else np.nan
            pend.append((h['key'],dict(nf=nf,date=d,rid=r['rid'],rk=rk,n=n,fin=fin,status=stt,cval=r.get('cval'),ctype=r.get('ctype'))))
    for k,v in pend: hist[k].append(v)
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
fl=np.array([out[(r,int(u))]['form_last1'] for r,u in zip(F.rid,F.umaban)])
ok=np.isfinite(fl)&F.form_last1.notna()
print('form_last1 match',np.isclose(fl[ok],F.form_last1[ok]).mean(), (np.isnan(fl)==F.form_last1.isna()).mean())
# inspect mismatches
bad=np.where(ok & ~np.isclose(fl,F.form_last1))[0][:5]
print(F.iloc[bad][['rid','umaban','name','form_last1','form_slope','top3_streak']])
