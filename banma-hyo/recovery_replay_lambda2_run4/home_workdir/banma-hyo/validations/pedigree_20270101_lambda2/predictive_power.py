#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予測力（回収率とは別）: 血統特徴量のレース内zと3着内の関係。全馬・モデル4〜7位の馬でAUC、三分位別3着内率。"""
import numpy as np, pandas as pd
V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
T=pd.read_pickle(f'{OUT}/_pedigree_features_v2.pkl')
E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','layer']].rename(columns={'finish':'fin_e','layer':'lay_e'}); E['umaban']=E.umaban.astype(int)
T=T.merge(E,on=['rid','umaban'],how='left')
TH=pd.read_pickle(f'{V}/adjusted_time_salvage_20270101_lambda2/_time_features_hist2019.pkl')[['rid','umaban','z_time_w3']]
T=T.merge(TH,on=['rid','umaban'],how='left')
T['t3']=(pd.to_numeric(T.fin_e,errors='coerce')<=3).astype(int)
T['rank']=T.groupby('rid').score.rank(ascending=False,method='first')
T['low']=T.own_n<=2
def auc(y,s):
    y=np.asarray(y); s=np.asarray(s); r=pd.Series(s).rank().values; n1=y.sum(); n0=len(y)-n1
    return round(float((r[y==1].sum()-n1*(n1+1)/2)/(n1*n0)),4) if n1 and n0 else None
F=['z_sire_t3','z_sire_win','z_damsire_t3','z_sib_t3','z_sire_band','z_combo','z_time_w3','score']
rows=[]
for per,pm in [('2023〜2026',np.ones(len(T),bool)),('2024〜2026',(T.rid>='20240101').values)]:
    for grp,gm in [('全馬',np.ones(len(T),bool)),('モデル4〜7位',((T['rank']>=4)&(T['rank']<=7)).values)]:
        for seg,sm in [('全層',np.ones(len(T),bool)),('≤3歳',(T.lay_e=='≤3歳').values),('≥4歳平場',(T.lay_e=='≥4歳平場').values),('重賞',(T.lay_e=='重賞').values),('走歴0〜2走',T.low.values),('≤3歳×走歴0〜2走',(T.low&(T.lay_e=='≤3歳')).values)]:
            m=pm&gm&sm
            row=dict(period=per,group=grp,segment=seg,n=int(m.sum()),top3_rate=round(float(T.t3[m].mean()),4) if m.sum() else None)
            for f in F: row['auc_'+f]=auc(T.t3[m],T[f][m].fillna(0)) if m.sum()>50 else None
            # 三分位
            if m.sum()>150:
                for f in ['z_sire_t3','z_sib_t3','z_combo']:
                    q=pd.qcut(T[f][m].rank(method='first'),3,labels=['下','中','上'])
                    row.update({f'{f}_t3_{k}':round(float(T.t3[m][q==k].mean()),4) for k in ['下','中','上']})
            rows.append(row)
R=pd.DataFrame(rows); R.to_csv(f'{OUT}/predictive_power.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',300)
print(R[R.period=='2024〜2026'][['group','segment','n','top3_rate']+['auc_'+f for f in F]].to_string(index=False))
print(R[(R.period=='2024〜2026')&(R.group=='モデル4〜7位')][['segment']+[c for c in R.columns if '_t3_' in c]].to_string(index=False))
