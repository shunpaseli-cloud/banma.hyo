import json, pandas as pd, numpy as np, unicodedata, datetime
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
            prev=hist[h['key']][::-1]
            nfs=np.array([p['nf'] for p in prev],float)
            f={}
            # top3 streak
            s=0
            for p in prev:
                if p['rk']<=3: s+=1
                else: break
            f['top3_streak']=s
            # slope: linear slope of last k nf (chronological)
            for K in (3,5):
                x=nfs[:K][::-1]
                if len(x)>=2: f[f'slope{K}']=np.polyfit(np.arange(len(x)),x,1)[0]
                else: f[f'slope{K}']=np.nan
            f['prev_date']=prev[0]['date'] if prev else None
            f['prev_cval']=prev[0]['cval'] if prev else None
            f['prev_ctype']=prev[0]['ctype'] if prev else None
            f['cval']=r.get('cval'); f['ctype']=r.get('ctype')
            f['prev_rid']=prev[0]['rid'] if prev else None
            out[(r['rid'],int(h['no']))]=f
            fin=h.get('finish'); stt=h.get('status')
            rk = n+1 if (stt in ('did_not_finish','disqualified') or fin is None) else int(fin)
            nf = 0.0 if rk==n+1 else (n-rk)/(n-1) if n>1 else np.nan
            pend.append((h['key'],dict(nf=nf,date=d,rid=r['rid'],rk=rk,n=n,cval=r.get('cval'),ctype=r.get('ctype'))))
    for k,v in pend: hist[k].append(v)
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
G=pd.DataFrame([out[(r,int(u))] for r,u in zip(F.rid,F.umaban)])
for c in F.columns:
    if F[c].dtype==object: continue
ts=F.top3_streak.values
print('streak match', np.mean(G.top3_streak.values==ts), 'nan', F.top3_streak.isna().mean())
for K in (3,5):
    a=G[f'slope{K}'].values; b=F.form_slope.values; ok=np.isfinite(a)&np.isfinite(b)
    print('slope',K,np.isclose(a[ok],b[ok]).mean(), (np.isnan(a)==np.isnan(b)).mean())
dd=[(datetime.date.fromisoformat(d)-datetime.date.fromisoformat(p)).days if p else np.nan for d,p in zip(F.date,G.prev_date)]
dd=np.array(dd,float); b=F.days_since_last.values; ok=np.isfinite(dd)&np.isfinite(b)
print('days match', np.isclose(dd[ok],b[ok]).mean(), (np.isnan(dd)==np.isnan(b)).mean())
# class
cv=G.cval.values.astype(float); pv=G.prev_cval.values.astype(float)
same=(G.ctype.values==G.prev_ctype.values)
for name,cand in [('diff_prev_minus_cur',pv-cv),('diff_cur_minus_prev',cv-pv)]:
    print(name)
print(pd.DataFrame(dict(cu=F.class_up,cd=F.class_down,cv=cv,pv=pv,ct=G.ctype,pt=G.prev_ctype)).iloc[0:30].to_string())
