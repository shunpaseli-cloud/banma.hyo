import json, glob
import numpy as np, pandas as pd
SRC='/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227/repo/frontend/src/data/'
MN=json.load(open(SRC+'learned_model.json')); MR=json.load(open(SRC+'learned_model_rain.json'))
rows=[json.loads(l) for l in open('/workspace/banma_confidence_backtest_2023_2026/horse_feature_audit.jsonl')]
A=pd.DataFrame(rows)
names=A.feature_names.iloc[0]; print(names)
def apply(m,x):
    s=m['b'][0]
    for j,v in enumerate(x):
        sd=max(m['sd'][j] or 0,1e-9)
        if v is None: v=m['mu'][j]
        s+=m['b'][j+1]*(v-m['mu'][j])/sd
    return s
def model_for(date, rain):
    d=f'{date[:4]}-{date[4:6]}-{date[6:]}'
    M = MR if rain else MN
    if d in M['snapshots']: return M['snapshots'][d]
    if d > M['last_result_date']: return M['final']
    return None
out=[]
for _,a in A.iterrows():
    rain = a.model=='rain'
    mf=model_for(a.race_id[:8], rain)
    fs = apply(mf['finish'], a.features) if mf else np.nan
    ff = apply((MR if rain else MN)['final']['finish'], a.features)
    x=a.features
    out.append(dict(race_id=a.race_id, umaban=a.horse_no, name=a.horse_key.split('|')[0], fs_dated=fs, fs_final=ff,
                    pf=(x[12] if a.history_starts>0 else np.nan), hws=x[names.index('horse_win_streak')], rain=rain, model_dated=mf is not None))
D=pd.DataFrame(out)
D.to_pickle('recon_scores.pkl')
print(D.model_dated.mean(), D.groupby(D.race_id.str[:4]).model_dated.mean())
