"use strict";
(async () => {
    const cov = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pedigree.csv（公式現役馬DB由来）のカバー率と偏り。読むだけ。"""
import pandas as pd, numpy as np, json
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
T=pd.read_pickle(f'{OUT}/_pedigree_features_v2.pkl')
P=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/pedigree.csv')
E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','age','layer']].rename(columns={'finish':'fin_e','layer':'lay_e'})
E['umaban']=E.umaban.astype(int)
T=T.merge(E,on=['rid','umaban'],how='left')
T['in_ped']=T.horse.isin(set(P.horse)); T['year']=T.rid.str[:4]; T['t3']=pd.to_numeric(T.fin_e,errors='coerce')<=3
per=T.rid>='20240101'
# 最終出走日（引退の目安）
last=T.groupby('horse').rid.max().str[:8]
T['last_run']=T.horse.map(last)
res=dict(rows_all=len(T),cov_rows_all=round(float(T.in_ped.mean()),4),cov_rows_2024_2026=round(float(T.in_ped[per].mean()),4),
  cov_by_year=T.groupby('year').in_ped.mean().round(4).to_dict(),cov_by_layer=T.groupby('lay_e').in_ped.mean().round(4).to_dict(),
  horses=int(T.horse.nunique()),horses_in_ped=int(T[T.in_ped].horse.nunique()),
  top3_covered=round(float(T.t3[T.in_ped].mean()),4),top3_uncovered=round(float(T.t3[~T.in_ped].mean()),4),
  uncovered_last_run_median=str(T[~T.in_ped].last_run.median()) if (~T.in_ped).any() else None,
  covered_horses_last_run_2026H2=round(float((T[T.in_ped].drop_duplicates('horse').last_run>='20260701').mean()),4),
  uncovered_horses_last_run_2026H2=round(float((T[~T.in_ped].drop_duplicates('horse').last_run>='20260701').mean()),4))
Q=T[['horse','pre_sire','pre_dam','pre_damsire']].drop_duplicates('horse').merge(P[['horse','sire','dam','dams_sire']],on='horse')
n=lambda s:s.astype(str).str.replace(r'\\s','',regex=True)
res['agree_b_vs_pedcsv']=dict(horses=len(Q),sire=round(float((n(Q.pre_sire)==n(Q.sire)).mean()),4),dam=round(float((n(Q.pre_dam)==n(Q.dam)).mean()),4),damsire=round(float((n(Q.pre_damsire)==n(Q.dams_sire)).mean()),4))
json.dump(res,open(f'{OUT}/coverage_pedcsv_v2.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(res,ensure_ascii=False,indent=1))
`;
    await writeFile({ path: O + "/coverage_pedcsv.py", contents: cov });
    const r4 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 coverage_pedcsv.py 2>&1 | tail -50` });
    console.log(r4.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
