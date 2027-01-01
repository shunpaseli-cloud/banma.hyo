#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""テーマ3-B: 前走1〜5着なのにBOX外だったのに3着内へ来た馬について、≤3歳 modeled レースの
線形寄与（29特徴＋追加7信号）を同一レースのBOX3頭平均と比較し、何がスコアを押し下げたかを分解する。"""
import sys, numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, '/home/workdir/banma-hyo/validations/continuous_moisture_feature_20261228')
import engine as EN
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
eng=EN.Engine()
FE=EN.FEATS29+EN.EX7
H=pd.read_pickle(f'{OUT}/_horses.pkl')
I=pd.read_pickle(f'{OUT}/_intruders.pkl')
Hk=H.set_index(['rid','umaban'])
rows=[]
for r in eng.R:
    rid=r['rid']; u=r['u']
    C=r['C']
    info=H[H.rid==rid]
    boxu=set(info[info.in_box].umaban.astype(int))
    bidx=[i for i,x in enumerate(u) if int(x) in boxu]
    if len(bidx)!=3: continue
    boxC=C[bidx].mean(axis=0); boxraw=r['raw'][bidx].mean()
    for i,x in enumerate(u):
        x=int(x)
        if x in boxu: continue
        h=Hk.loc[(rid,x)]
        d=dict(rid=rid, date=r['date'], umaban=x, placed=int(h.placed), raw_gap=float(r['raw'][i]-boxraw),
               pen=float(r['pen'][i]), prev_bad=h.prev_bad, has_prev=h.has_prev, prev_finish=h.prev_finish,
               career_starts=h.career_starts, days_since=h.days_since, rank=int(h['rank']))
        for j,f in enumerate(FE): d['c_'+f]=float(C[i,j]-boxC[j])
        rows.append(d)
D=pd.DataFrame(rows)
D['year']=D.date.str[:4].astype(int)
D['debut']=D.has_prev!=1
D['type']=np.where(D.prev_bad==1,'A', np.where(D.debut | (D.career_starts<=3) | (D.days_since>=60),'C','B'))
D.to_pickle(f'{OUT}/_contrib_boxout_le3.pkl')
print(len(D), D.groupby(['type','placed']).size())

B=D[D.type=='B']
cols=['c_'+f for f in FE]
res=[]
for split, m in [('train', B.year<=2025), ('test2026', B.year==2026)]:
    bp=B[m & (B.placed==1)]; bn=B[m & (B.placed==0)]
    for f in FE:
        c='c_'+f
        x=bp[c].dropna(); 
        t,p=stats.ttest_1samp(x,0) if len(x)>5 else (np.nan,np.nan)
        u,pu=stats.mannwhitneyu(bp[c].dropna(), bn[c].dropna()) if len(bn)>5 else (np.nan,np.nan)
        res.append(dict(split=split, feature=f, n_B_placed=len(x), mean_gap_B_placed=x.mean(), median_gap_B_placed=x.median(),
                        share_negative=float((x<0).mean()), t_p=p,
                        mean_gap_B_unplaced=bn[c].mean(), n_B_unplaced=len(bn),
                        auc_placed_vs_unplaced=(u/(len(bp[c].dropna())*len(bn[c].dropna()))) if len(bn)>5 else np.nan, mw_p=pu,
                        share_of_total_deficit=np.nan))
S=pd.DataFrame(res)
# share of total negative gap
for split in ['train','test2026']:
    m=S.split==split
    tot=S[m].mean_gap_B_placed.sum()
    S.loc[m,'share_of_total_deficit']=S[m].mean_gap_B_placed/tot
S.to_csv(f'{OUT}/t3b_contrib_decomposition.csv', index=False, encoding='utf-8-sig')
pv=S.pivot(index='feature', columns='split', values=['mean_gap_B_placed','t_p','mean_gap_B_unplaced','auc_placed_vs_unplaced','mw_p','share_of_total_deficit'])
pv.columns=[f'{a}_{b}' for a,b in pv.columns]
pv=pv.reset_index()
pv['consistent_drag']= (pv.mean_gap_B_placed_train<0)&(pv.mean_gap_B_placed_test2026<0)&(pv.t_p_train<0.05)&(pv.t_p_test2026<0.05)
pv=pv.sort_values('mean_gap_B_placed_train')
pv.to_csv(f'{OUT}/t3b_contrib_pivot.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',100)
print(pv.round(4).to_string())
for split,m in [('train',B.year<=2025),('test2026',B.year==2026)]:
    bp=B[m&(B.placed==1)]
    print(split, 'B placed n', len(bp), 'mean raw gap', bp.raw_gap.mean(), 'sum contrib gap', bp[cols].sum(axis=1).mean())
