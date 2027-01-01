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
            p=hist[h['key']][-1] if hist[h['key']] else None
            out[(r['rid'],int(h['no']))]=(r.get('cval'),r.get('ctype'),p['cval'] if p else None,p['ctype'] if p else None)
            fin=h.get('finish'); stt=h.get('status')
            pend.append((h['key'],dict(cval=r.get('cval'),ctype=r.get('ctype'))))
    for k,v in pend: hist[k].append(v)
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
G=pd.DataFrame([out[(r,int(u))] for r,u in zip(F.rid,F.umaban)],columns=['cv','ct','pv','pt'])
cv=G.cv.astype(float); pv=G.pv.astype(float)
cands={
 'up_prev>cur':(pv>cv+1e-9),
 'up_cur<prev':None,
}
same=G.ct==G.pt
for nm,c in [('prev>cur',pv>cv+1e-9),('prev<cur',pv<cv-1e-9)]:
  for s in (False,True):
    cc=c & (same if s else True)
    print('class_up',nm,'same' if s else '', np.mean(cc.astype(float)==F.class_up), 'class_down', np.mean(cc.astype(float)==F.class_down))
print(F.class_up.value_counts(dropna=False).head(), F.class_down.value_counts(dropna=False).head())
m=F[['class_up','class_down']].assign(cv=cv,pv=pv,ct=G.ct,pt=G.pt)
print(m[(m.ct!=m.pt)].head(10))
up=np.where(pv.isna()|cv.isna()|(G.ct!=G.pt),np.nan,(pv>cv+1e-9).astype(float))
dn=np.where(pv.isna()|cv.isna()|(G.ct!=G.pt),np.nan,(pv<cv-1e-9).astype(float))
eq=lambda a,b: np.mean(np.nan_to_num(a,nan=-1)==np.nan_to_num(b,nan=-1))
print('up',eq(up,F.class_up.values),'dn',eq(dn,F.class_down.values))
bad=np.where(np.nan_to_num(up,nan=-1)!=np.nan_to_num(F.class_up.values,nan=-1))[0]
print(m.iloc[bad[:10]])
