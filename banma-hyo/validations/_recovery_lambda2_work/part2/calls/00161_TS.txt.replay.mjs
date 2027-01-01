"use strict";
(async () => {
    const { writeFile, shell } = globalThis.__stub;
    const s = `import numpy as np,pandas as pd
OUT='${O}'; V='/home/workdir/banma-hyo/validations'
F=pd.read_pickle(f'{OUT}/B_feat_v4.pkl'); R=pd.read_pickle(f'{OUT}/A_races.pkl').set_index('rid'); RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')
key={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
ok=P2['model_of_row']>=0; ii=np.where(ok)[0]
fi=np.array([key.get((r,int(u)),-1) for r,u in zip(IDX.rid.values[ii],IDX.u.values[ii])]); m=fi>=0; ii=ii[m]; fi=fi[m]
a=P2['design'][ii,32].astype(float); b=F.class_up.values[fi]
rid=F.rid.values[fi]
for lab,mask in [('既存NaN・再現あり',np.isnan(a)&~np.isnan(b)),('既存あり・再現NaN',~np.isnan(a)&np.isnan(b)),('両方あり・値違い',~np.isnan(a)&~np.isnan(b)&(a!=b))]:
    print(lab,int(mask.sum()))
    t=pd.Series(rid[mask]).value_counts().index[:6]
    for r in t: print('  ',r,R.name.get(r),RR.ctype.get(r),RR.cval.get(r))
`;
    await writeFile({ path: O + "/v3/_tmp_classup_diag.py", contents: s });
    const r = await shell({ command: `cd ${O} && python3 v3/_tmp_classup_diag.py; grep -rln "class_up" /workspace/banma_age_models/*.py /workspace/banma_age_models/scripts 2>/dev/null | head; grep -n "def klass" -A25 stageB_features_v3.py | head -40`, block_until_ms: 300000 });
    console.log(r.stdout.slice(-6000), r.stderr.slice(-1000));
})().catch(e => { console.error("CELLERR", e && e.message); });
