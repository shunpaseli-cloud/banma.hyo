#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≤3歳加点用の特徴量（読むだけ）。基準の出走馬 65,068行にそろえ、レース内z化。point-in-time の簡易監査つき。
F_dnf     : −(過去の競走中止数) / (過去出走数 + 5)   … 中止が少ないほど大きい（d_status_history_v4）
F_breeder : 生産牧場の過去3着内率（縮小推定、f_breeder_owner_prior_v4）
F_owner   : 馬主の過去3着内率（縮小推定、同上）
F_jockey  : 騎手の過去3着内率（縮小推定、g_jockey_runner_all_v4）
欠測はレース内平均（z=0）。"""
import numpy as np, pandas as pd, json
V='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations'; OUT=f'{V}/age3_prior_bonus_frozen_20270101_lambda2'; DD='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/data_dig_lambda2/outputs'
d=pd.read_csv(f'{DD}/d_status_history_v4.csv',usecols=['rid','date','umaban','pre_prior_dnf_n','pre_prior_starts'])
f=pd.read_csv(f'{DD}/f_breeder_owner_prior_v4.csv',usecols=['rid','date','umaban','pre_breeder','pre_owner','pre_breeder_starts','pre_owner_starts','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk'])
g=pd.read_csv(f'{DD}/g_jockey_runner_all_v4.csv',usecols=['rid','date','umaban','pre_jockey','pre_jockey_prior_rides','pre_jockey_prior_top3_rate_shrunk'])
audit={}
# 監査: 同じ (集計単位, 日付) の行は発走前の値が同じ（同日の結果が混ざっていない）こと、日付順に出走数が減らないこと
for name,df,key,col in [('breeder',f,'pre_breeder','pre_breeder_starts'),('owner',f,'pre_owner','pre_owner_starts'),('jockey',g,'pre_jockey','pre_jockey_prior_rides')]:
    x=df[[key,'date',col]].dropna(subset=[key])
    same=x.groupby([key,'date'])[col].nunique().max()
    y=x.groupby([key,'date'])[col].first().reset_index().sort_values([key,'date'])
    mono=bool((y.groupby(key)[col].diff().fillna(0)>=0).all())
    audit[name]=dict(max_distinct_within_same_day=int(same),monotone_over_dates=mono)
print('audit',audit)
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')[['rid','umaban']]; BH['umaban']=BH.umaban.astype(int)
for x in (d,f,g): x['umaban']=x.umaban.astype(int)
T=BH.merge(d.drop(columns='date'),on=['rid','umaban'],how='left').merge(f.drop(columns='date'),on=['rid','umaban'],how='left').merge(g.drop(columns='date'),on=['rid','umaban'],how='left')
assert len(T)==len(BH)
T['F_dnf']=-(T.pre_prior_dnf_n.fillna(0))/(T.pre_prior_starts.fillna(0)+5)
T['F_breeder']=T.pre_breeder_top3_rate_shrunk; T['F_owner']=T.pre_owner_top3_rate_shrunk; T['F_jockey']=T.pre_jockey_prior_top3_rate_shrunk
cov={}
for c in ['F_dnf','F_breeder','F_owner','F_jockey']:
    cov[c]=float(T[c].notna().mean())
    v=T[c].fillna(T.groupby('rid')[c].transform('mean')).fillna(0)
    gr=v.groupby(T.rid); mu=gr.transform('mean'); sd=gr.transform('std').fillna(0)
    T['z_'+c[2:]]=np.where(sd>1e-12,(v-mu)/sd.where(sd>1e-12,1),0.0)
T.to_pickle(f'{OUT}/_features.pkl'); T.to_csv(f'{OUT}/features.csv',index=False,encoding='utf-8-sig')
json.dump(dict(audit=audit,coverage=cov),open(f'{OUT}/feature_audit.json','w'),ensure_ascii=False,indent=1)
print('coverage',cov)
