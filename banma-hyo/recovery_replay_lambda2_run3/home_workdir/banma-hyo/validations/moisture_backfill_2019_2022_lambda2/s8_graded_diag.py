#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階8(a) 診断: graded ロジットの7特徴とロジット値を、既存（banma_age4_graded_analysis/graded_walkforward_predictions.csv、読むだけ）と私の v4e 版・a22 版で突き合わせる。出力 s8_graded_logit_compare.csv"""
import os, sys, unicodedata, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s8_graded.py',encoding='utf-8').read().split('# ---- 変種 ----')[0]
G={'__file__':f'{OUT}/s8_graded.py','__name__':'s8diag'}; exec(compile(src,'s8_graded_defs','exec'),G)
GX=G['GX']; GX2=G['GX2']; WF=G['WF']; WF2=G['WF2']; grp=G['grp']; RR=G['RR']; FEAT=G['G']['FEAT'] if 'G' in G and 'FEAT' in G['G'] else None
FEAT=G['FEAT'] if 'FEAT' in G else ['last5_mean_norm_finish','last5_win_rate','career_win_rate_before','last_start_finish','days_since_last','prior_graded_count','n_prior_starts']
E=pd.read_csv('/workspace/banma_age4_graded_analysis/graded_walkforward_predictions.csv')
E['rid']=[c.split(':')[0].replace('-','')+'-R%02d'%int(c.split(':')[2]) for c in E.canonical_id]
nk=lambda s: unicodedata.normalize('NFKC',str(s)).replace(' ','').replace('\u3000','')
A=G['A']; nm={(r,int(u)):nk(n) for r,u,n in zip(A.rid,A.umaban,A.name)}
rows=[]
for rid in GX:
    g=grp[rid]; e=E[E.rid==rid]
    if not len(e): continue
    em={nk(n):r for n,r in zip(e.name,e.itertuples())}
    for j,u in enumerate(g.umaban.values):
        r=em.get(nm.get((rid,int(u))))
        if r is None: continue
        d=dict(rid=rid,u=int(u),fitted=bool(r.model_fitted),logit_exist=(np.log(r.p_top3_model/(1-r.p_top3_model)) if r.model_fitted else np.nan),
               logit_v4e=WF.get(rid,[np.nan]*99)[j] if rid in WF else np.nan, logit_a22=WF2[rid][j] if rid in WF2 else np.nan)
        for k,f in enumerate(FEAT):
            d[f+'_exist']=getattr(r,f); d[f+'_v4e']=GX[rid][j,k]; d[f+'_a22']=GX2[rid][j,k]
        rows.append(d)
X=pd.DataFrame(rows); X.to_csv(f'{OUT}/s8_graded_logit_compare.csv',index=False,encoding='utf-8-sig')
print('対応馬',len(X),'レース',X.rid.nunique())
for f in FEAT:
    e=X[f+'_exist'].astype(float); ok=e.notna()
    print(f, 'v4e一致', round(float(np.isclose(e[ok],X[f+'_v4e'][ok],atol=1e-6).mean()*100),1), 'a22一致', round(float(np.isclose(e[ok],X[f+'_a22'][ok],atol=1e-6).mean()*100),1), 'n',int(ok.sum()))
f=X.fitted
for c in ['logit_v4e','logit_a22']:
    s=X[f]; print(c,'相関(既存ロジットと、学習済みの行)', round(s.logit_exist.corr(s[c]),4), 'n',len(s))
