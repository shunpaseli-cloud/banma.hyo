#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階7(2)-2: ≥4歳平場を段階ごとに突き合わせる（読むだけ）。既存 = o_boxes.pkl の O_H50（base と class_up 補正後の score）。
私 = v4d（C_o_score_v5mb）/ a22（s7_cache/O_a22.npz）の base と、stageD と同じ class_up 補正（−0.605×w×z(class_up)、w は水分 2.5以上0.5・1.8以上0.25）。
出力 s7_o_stage.csv"""
import os, sys, pickle, itertools, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
sys.path.insert(0,'/workspace/banma_exp_age4_retrain/scripts')
from common import Kit
K=Kit(); bx=pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl','rb'))['O_H50']
Eb=bx['base']; Es=bx['score']
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
FA=pd.read_pickle(f'{OUT}/B_feat_v5mb_a22.pkl')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
def pre_moist(rid):
    d=RR.date[rid]; l=RR.lag_moist[rid]
    if d>='2024-01-01':
        v=RD.prerace_moist.get(rid,np.nan)
        if v==v: return float(v)
    return float(l) if l==l else np.nan
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); BHs={(r,int(u)):(s,m) for r,u,s,m in zip(BH.rid,BH.umaban,BH.score,BH.mem)}
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
sv4=np.load(f'{OUT}/C_o_score_v5mb.npz')['score']; sa=np.load(f'{OUT}/s7_cache/O_a22.npz')['score']
pos={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}; posA={(r,int(u)):i for i,(r,u) in enumerate(zip(FA.rid,FA.umaban))}
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,19)}; _P=list(itertools.permutations(range(3)))
def plbox(u,must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]; t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return tuple(sorted(best[1]))
def z(v):
    v=np.asarray(v,float); ok=np.isfinite(v)
    if ok.sum()<2: return np.zeros_like(v)
    sd=v[ok].std(); return np.where(ok,(v-v[ok].mean())/sd,0.0) if sd>0 else np.zeros_like(v)
rows=[]
for i,rid in enumerate(K.races.rid.values):
    if K.layer[i]!='O_normal' or rid not in BR.index or BR.layer[rid]!='≥4歳平場': continue
    s_,e_=K.start[i],K.end[i]; u=K.u[s_:e_].astype(int)
    ix=[pos.get((rid,int(x)),-1) for x in u]; ia=[posA.get((rid,int(x)),-1) for x in u]
    if min(ix)<0: continue
    mem=np.array([bool(BHs.get((rid,int(x)),(0,False))[1]) for x in u]); mi=int(np.where(mem)[0][0]) if mem.any() else None
    eb=Eb[s_:e_]; ed=Es[s_:e_]-eb; fin_base=np.array([BHs.get((rid,int(x)),(np.nan,0))[0] for x in u])
    m=pre_moist(rid); w=0.5 if m>=2.5 else (0.25 if m>=1.8 else 0.0)
    cu4=F.class_up.values[ix]; cua=FA.class_up.values[ia] if min(ia)>=0 else cu4
    b4=sv4[ix]; ba=sa[ix]
    d4=-0.605*w*z(cu4); da=-0.605*w*z(cua)
    if not (np.isfinite(eb).all() and np.isfinite(b4).all()): continue
    E_final=plbox(eb+ed,mi); 
    r=dict(rid=rid,year=rid[:4],w=w,moist=m,
        sanity_final_eq_baseline=bool(np.allclose(eb+ed,fin_base,atol=1e-6)),
        base_v4d=plbox(b4,mi)==plbox(eb,mi), base_a22=(plbox(ba,mi)==plbox(eb,mi)) if np.isfinite(ba).all() else np.nan,
        final_v4d=plbox(b4+d4,mi)==E_final, final_a22=(plbox(ba+da,mi)==E_final) if np.isfinite(ba).all() else np.nan,
        mybase_exdelta=plbox(b4+ed,mi)==E_final, exbase_mydelta=plbox(eb+d4,mi)==E_final, exbase_mydelta_a22=plbox(eb+da,mi)==E_final,
        a22base_exdelta=(plbox(ba+ed,mi)==E_final) if np.isfinite(ba).all() else np.nan,
        delta_eq_v4d=bool(np.allclose(ed,d4,atol=1e-6)), delta_eq_a22=bool(np.allclose(ed,da,atol=1e-6)),
        corr_base_v4d=pd.Series(b4).corr(pd.Series(eb)), corr_base_a22=pd.Series(ba).corr(pd.Series(eb)) if np.isfinite(ba).all() else np.nan,
        base_maxdiff_a22=float(np.max(np.abs(ba-eb))) if np.isfinite(ba).all() else np.nan)
    rows.append(r)
X=pd.DataFrame(rows); X.to_csv(f'{OUT}/s7_o_stage.csv',index=False,encoding='utf-8-sig')
cols=['sanity_final_eq_baseline','base_v4d','base_a22','final_v4d','final_a22','mybase_exdelta','exbase_mydelta','exbase_mydelta_a22','a22base_exdelta','delta_eq_v4d','delta_eq_a22','corr_base_v4d','corr_base_a22']
T=X.groupby('year')[cols].mean().round(3); T.loc['all']=X[cols].mean().round(3); T['races']=X.groupby('year').size().tolist()+[len(X)]
pd.set_option('display.width',300); print(T.T.to_string())
print('a22 base max diff median by year', X.groupby('year').base_maxdiff_a22.median().to_dict())
# delta がずれるレースの水分
x=X[(X.year=='2023')&~X.delta_eq_v4d]; print('2023 delta不一致',len(x),'w分布',x.w.value_counts().to_dict())
