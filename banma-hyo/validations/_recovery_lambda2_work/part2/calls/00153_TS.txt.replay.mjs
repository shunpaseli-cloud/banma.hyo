"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const { checkSubscriptionUsage } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const u = await checkSubscriptionUsage({});
    console.log(JSON.stringify(u).match(/\d+(\.\d+)?% used/)?.[0]);
    const s = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作業2-2: 特徴量ごとの再現版と既存設計行列の一致（≤3歳 modeled 行）。読むだけ。"""
import os,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/home/workdir/banma-hyo/validations'
F=pd.read_pickle(f'{OUT}/B_feat_v3.pkl'); key={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); PP=np.load(f'{V}/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz')
IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
XD=P2['design'][:,:36].astype(float); XP=PP['design'][:,:36].astype(float); XH=XD.copy()
for j in [2,13,15]: XH[:,j]=XP[:,j]
ok=P2['model_of_row']>=0
C36=["est_moist","sled_weight","body_weight","age","sex_male","sex_gelding","field","race_no","gate","umaban","jockey_count","horse_starts","horse_prev_fin_mean","moist_x_body","moist_x_sled","body_x_sled","last5_fin_std","last5_fin_mean","same_jockey_n","same_jockey_fin_mean","same_moist_bucket_n","same_moist_bucket_fin_mean","sled_change_prev","sled_change_vs_last3mean","horse_win_streak","horse_win_rate_10","jockey_win_streak","jockey_win_rate_100","is_grade","form_last1","form_slope","top3_streak","class_up","class_down","wet_x_class_up","sled_rel_band"]
ii=np.where(ok)[0]; fi=np.array([key.get((r,int(u)),-1) for r,u in zip(IDX.rid.values[ii],IDX.u.values[ii])]); m=fi>=0; ii=ii[m]; fi=fi[m]
out=[]
for j,c in enumerate(C36):
    a=XH[ii,j]; b=F[c].values[fi].astype(float); both=np.isfinite(a)&np.isfinite(b)
    out.append(dict(feature=c,exist_nan=round(np.isnan(a).mean(),3),mine_nan=round(np.isnan(b).mean(),3),corr=round(np.corrcoef(a[both],b[both])[0,1],3) if both.sum()>2 and a[both].std()>0 and b[both].std()>0 else None,
        equal_rate=round(np.mean(np.isclose(a[both],b[both],atol=1e-6)),3),exist_mean=round(np.nanmean(a),3),mine_mean=round(np.nanmean(b),3)))
D=pd.DataFrame(out); D.to_csv(f'{OUT}/v3/feature_compare_le3.csv',index=False,encoding='utf-8-sig'); print(D.to_string(index=False))
d=IDX.date.values[ii]
for c in ['jockey_count','horse_starts','same_jockey_n']:
    j=C36.index(c); print(c,'既存 2023年1月平均',round(np.nanmean(XH[ii[d<'2023-02-01'],j]),2),'2026年平均',round(np.nanmean(XH[ii[d>='2026-01-01'],j]),2),'| 再現 2023年1月',round(np.nanmean(F[c].values[fi[d<'2023-02-01']]),2),'2026年',round(np.nanmean(F[c].values[fi[d>='2026-01-01']]),2))
`;
    await writeFile({ path: O + "/v3_feature_compare.py", contents: s });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 v3_feature_compare.py 2>&1 | tail -45`, block_until_ms: 300000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
