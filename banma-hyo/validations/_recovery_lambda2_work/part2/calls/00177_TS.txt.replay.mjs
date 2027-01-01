"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const s = `import numpy as np,pandas as pd
OUT='${O}'; V='/home/workdir/banma-hyo/validations'
S=pd.read_pickle(f'{OUT}/C_horse_scores_v5.pkl'); S4=pd.read_pickle(f'{OUT}/C_horse_scores_v4.pkl')
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
mor=P2['model_of_row']; ok=mor>=0
ek=pd.Series(np.where(ok,P2['kind'][np.maximum(mor,0)],''),index=pd.MultiIndex.from_arrays([IDX.rid,IDX.u])).astype(str)
mk=S.set_index(['rid','umaban']).used_y.astype(str)
j=ek[ok].to_frame('e').join(mk.rename('m'),how='inner'); print('Y部分モデル種別の一致率',round((j.e==j.m).mean()*100,1)); print(pd.crosstab(j.e,j.m))
B=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv'); B['year']=B.date.str[:4]
def ag(x): return dict(races=len(x),hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(len(x)*600)*100,2),zero=int(x.zero.sum()))
m=(B.date>='2024-01-01')&(B.date<='2026-12-21')
print('既存 2024-2026 全体',ag(B[m]))
for L in ['≤3歳','≥4歳平場','重賞']: print('既存 2024-2026',L,ag(B[m&(B.layer==L)]))
D2=pd.read_csv(f'{OUT}/D2_summary.csv'); print(D2[D2.period.isin(['2019','2020','2021','2022','2024-2026(〜12/21)'])&D2.slice.isin(['全体','≤3歳','≥4歳平場','重賞'])][['period','slice','races','hits','hit_rate','roi','zero']].to_string(index=False))
A=pd.read_pickle(f'{OUT}/A_races.pkl'); A['y']=A.date.str[:4]; print(A.groupby('y').moist.max())
`;
    await writeFile({ path: O + "/v3/_tmp_diag2.py", contents: s });
    const r = await shell({ command: `cd ${O} && python3 v3/_tmp_diag2.py`, block_until_ms: 300000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
