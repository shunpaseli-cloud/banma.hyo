"use strict";
(async () => {
    const { read, writeFile, shell } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const patch = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作業2-3: B_feat_v3 に既存設計との定義差3点を直した B_feat_v4.pkl を作る（v3 は残す）。
(1) jockey_count: 既存は「出走表キャッシュの先頭（2022年1月）からの騎乗数、同日の前のレースも含む」。
    → 2023年以降のレースは 2022年1月1日からの数、2022年以前のレースは手元データの先頭（2019年1月1日）からの数。同日の前のレースも数える（出走取消も出走表にあれば数える）。
(2) sex_gelding: 月次ZIPの表記が「セン」だったため 0 になっていた → セン を 1。
(3) is_grade: 既存は「重賞のある開催日なら、その日の全レース 1」＋レース名の重賞キーワード。grade_races.json の日付（2022年5月〜）と、手元の競走種類「重賞」がある日の和集合で作る。
発走前に分かる情報だけ（出走表と過去の開催）。"""
import os,json,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/home/workdir/banma-hyo/validations'
F=pd.read_pickle(f'{OUT}/B_feat_v3.pkl'); A=pd.read_pickle(f'{OUT}/A_horses.pkl'); R=pd.read_pickle(f'{OUT}/A_races.pkl').set_index('rid')
G=json.load(open(f'{V}/jockey_penalty_prod_20261227/repo/frontend/src/data/grade_races.json'))
A=A[A.jockey.fillna('').astype(str).str.len()>0].copy(); A['date']=A.rid.map(R.date)
A=A.sort_values(['rid','umaban']).reset_index(drop=True)
A['c19']=A.groupby('jockey').cumcount()
m22=(A.date>='2022-01-01').values; A['c22']=0; A.loc[m22,'c22']=A[m22].groupby('jockey').cumcount().values
jc={(r,int(u)):(a,b) for r,u,a,b in zip(A.rid,A.umaban,A.c19,A.c22)}
d=F.rid.map(R.date).values
c=np.array([jc.get((r,int(u)),(np.nan,np.nan))[1 if dd>='2023-01-01' else 0] for r,u,dd in zip(F.rid,F.umaban,d)],float)
F4=F.copy(); print('jockey_count 差し替え: 欠け',int(np.isnan(c).sum())); F4['jockey_count']=np.where(np.isnan(c),F.jockey_count.values,c)
sx=A.set_index(['rid','umaban']).sex
F4['sex_gelding']=[1.0 if sx.get((r,int(u)),'')=='セン' else 0.0 for r,u in zip(F.rid,F.umaban)]
gd=set(str(x) for x in G['dates'])|set(R[R.kind=='重賞'].date.str.replace('-','').tolist())
kw=G['name_keywords']
nm=F.rid.map(R.name).fillna('').values
F4['is_grade']=[1.0 if (str(dd).replace('-','') in gd or any(k in n for k in kw)) else 0.0 for dd,n in zip(d,nm)]
print('is_grade 平均 2023年以降',round(F4.is_grade.values[d>='2023-01-01'].mean(),3),'sex_gelding 平均',round(F4.sex_gelding.mean(),3))
F4.to_pickle(f'{OUT}/B_feat_v4.pkl')
`;
    const p1 = (await read({ path: O + "/v3_ablation_part1_v2.py", limit: 2000 })).content.split("\n").map(l => l.replace(/^\s*\d+\|/, "")).join("\n");
    console.log(p1.slice(0, 200));
})().catch(e => { console.error("CELLERR", e && e.message); });
