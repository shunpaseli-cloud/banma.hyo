#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""事前登録どおり 2023年だけで L2・λ を選ぶ。出力 selection_2023.json（新規のみ）。2024年以降の結果は見ない。"""
import os, json, hashlib
import numpy as np
from lib3 import *
import lib3
P=OUT+'/preregistered.json'; assert sha(P)==open(OUT+'/preregistered.sha256').read().split()[0]
SO=OUT+'/selection_2023.json'
if os.path.exists(SO): raise SystemExit('exists')
h1=[k for k in range(NR) if A4[k] and '2023-01-01'<=dates[k]<'2023-07-01']
h2=[k for k in range(NR) if A4[k] and '2023-07-01'<=dates[k]<'2024-01-01']
D1z=pld(h1,lambda k:np.zeros((len(ZB[k]),0))); a0=L.pl_fit(D1z,1.0)[0]
V2=[(k,top3order(races[k]['finish'])) for k in h2]; V2=[(k,o) for k,o in V2 if o is not None]
out=dict(a0=float(a0), n_train=len(h1), n_valid=len(V2), ll_ZB_only=ll_util([(a0*ZB[k],o) for k,o in V2]))
# H1
th=L.pl_fit(pld(h1,lambda k:XO[k]),100)
h1ll={}
for lam in [1.0,1.5,2.0]:
    h1ll[lam]=ll_util([(a0*(ZB[k]+h2m_delta(k,'select2023')+delta_lin(XO[k],th,'minus',lam)),o) for k,o in V2])
out['H1']=dict(L2=100, ll_by_lambda=h1ll, lambda_sel=max(h1ll,key=h1ll.get), w_2023H1=dict(zip(['a']+OLD,map(float,th))),
  ll_H2M_only=ll_util([(a0*(ZB[k]+h2m_delta(k,'select2023')),o) for k,o in V2]))
for H,XX,names in [('H2',XS,S_FEATS),('H3',XP,P_FEATS)]:
    D1=pld(h1,lambda k:XX[k]); D2=pld([k for k,_ in V2],lambda k:XX[k])
    l2ll={l2:L.pl_ll(D2,L.pl_fit(D1,l2)) for l2 in [1,10,100]}; l2s=max(l2ll,key=l2ll.get)
    th=L.pl_fit(D1,l2s)
    lll={lam:ll_util([(a0*(ZB[k]+delta_lin(XX[k],th,'both',lam)),o) for k,o in V2]) for lam in [0.5,1.0]}
    out[H]=dict(ll_by_L2=l2ll, L2=l2s, ll_by_lambda=lll, lambda_sel=max(lll,key=lll.get), w_2023H1=dict(zip(['a']+names,map(float,th))))
s=json.dumps(out,ensure_ascii=False,indent=1,default=float)
open(SO,'x').write(s); open(OUT+'/selection_2023.sha256','x').write(hashlib.sha256(s.encode()).hexdigest()+'  selection_2023.json\n')
print(s)
