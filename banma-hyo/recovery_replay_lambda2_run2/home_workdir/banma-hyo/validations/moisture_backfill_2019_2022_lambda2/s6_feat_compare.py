#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6(a): 既存の学習記録の特徴量（/workspace/banma_age_models/outputs/horse_arrays.npz の X29+Xex = B_cur の設計行列の元。
_wf_models.npz の design 先頭36列と一致するか確認）と v4c の特徴量（B_feat_v5mb.pkl）を (レース,馬番) で突き合わせる。読むだけ。
出力: s6_feat_compare.csv（列ごと）, s6_feat_compare_by_year.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'; AM='/workspace/banma_age_models/outputs'
F29=["est_moist","sled_weight","body_weight","age","sex_male","sex_gelding","field","race_no","gate","umaban","jockey_count","horse_starts","horse_prev_fin_mean","moist_x_body","moist_x_sled","body_x_sled","last5_fin_std","last5_fin_mean","same_jockey_n","same_jockey_fin_mean","same_moist_bucket_n","same_moist_bucket_fin_mean","sled_change_prev","sled_change_vs_last3mean","horse_win_streak","horse_win_rate_10","jockey_win_streak","jockey_win_rate_100","is_grade"]
EX7=["form_last1","form_slope","top3_streak","class_up","class_down","wet_x_class_up","sled_rel_band"]
COLS=F29+EX7
A=np.load(f'{AM}/horse_arrays.npz'); IDX=pd.read_csv(f'{AM}/horse_index.csv')
XE=np.hstack([A['X29'],A['Xex']]); print('existing',XE.shape, 'keys',A.files)
W=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz',allow_pickle=True)
m=W['model_of_row']>=0; d=W['design'][m,:36]; e=XE[m]
print('design先頭36列 vs horse_arrays: 一致', np.array_equal(np.nan_to_num(d,nan=-9e9),np.nan_to_num(e,nan=-9e9)), '行',m.sum())
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
pos={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
j=np.array([pos.get((r,int(u)),-1) for r,u in zip(IDX.rid,IDX.u)]); ok=j>=0
print('既存行',len(IDX),'対応あり',ok.sum())
XM=F[COLS].values.astype(float)[j[ok]]; XE=XE[ok]; I=IDX[ok].reset_index(drop=True)
isy=I.subtype.isin(['pure_2','pure_3','mixed_3_4plus']).values
yr=I.date.str[:4].values
def stats(a,b,mask):
    a=a[mask]; b=b[mask]; fa=np.isfinite(a); fb=np.isfinite(b); both=fa&fb
    eq=both&(np.abs(a-b)<=1e-6*np.maximum(1,np.abs(a)))
    nanmis=(fa!=fb).sum()
    c=np.corrcoef(a[both],b[both])[0,1] if both.sum()>2 and np.std(a[both])>0 and np.std(b[both])>0 else np.nan
    return dict(rows=int(mask.sum()),exact_rate=round(100*(eq.sum()+(~fa&~fb).sum())/mask.sum(),2),
        mae=float(np.mean(np.abs(a[both]-b[both]))) if both.any() else np.nan,corr=round(c,5) if c==c else np.nan,
        nan_existing_only=int((~fa&fb).sum()),nan_mine_only=int((fa&~fb).sum()),
        mean_existing=float(np.nanmean(a)),mean_mine=float(np.nanmean(b)))
rows=[];ry=[]
for k,cn in enumerate(COLS):
    s=stats(XE[:,k],XM[:,k],isy); s['col']=cn; rows.append(s)
    for y in sorted(set(yr)):
        t=stats(XE[:,k],XM[:,k],isy&(yr==y)); ry.append(dict(col=cn,year=y,exact_rate=t['exact_rate'],mae=t['mae'],corr=t['corr']))
R=pd.DataFrame(rows)[['col','rows','exact_rate','mae','corr','nan_existing_only','nan_mine_only','mean_existing','mean_mine']]
R.to_csv(f'{OUT}/s6_feat_compare.csv',index=False,encoding='utf-8-sig')
pd.DataFrame(ry).pivot(index='col',columns='year',values='exact_rate').reindex(COLS).to_csv(f'{OUT}/s6_feat_compare_by_year.csv',encoding='utf-8-sig')
pd.set_option('display.width',250); print(R.to_string(index=False))
print(pd.DataFrame(ry).pivot(index='col',columns='year',values='exact_rate').reindex(COLS).to_string())
# 目的変数 y
ym=np.array([1-(f-1)/max(m-1,1) if f==f else np.nan for f,m in zip(F.finish.values,F.field.values)])[j[ok]]
print('y', stats(A['y'][ok],ym,isy))
np.savez(f'{OUT}/s6_aligned.npz',XE=XE,XM=XM,j=j)
