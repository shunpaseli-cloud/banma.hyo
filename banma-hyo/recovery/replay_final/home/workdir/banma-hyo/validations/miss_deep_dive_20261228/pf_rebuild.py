import json, numpy as np, pandas as pd
U=json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
rows=[]
for rc in U:
    hs=[h for h in rc['horses'] if h.get('starter', True)]
    n=len(hs)
    for h in hs:
        rows.append(dict(rid=rc['rid'], u=int(h['no']), key=h.get('key'), name=str(h.get('key','')).split('|')[0], fin=h.get('finish'), status=h.get('status'), field=n))
U2=pd.DataFrame(rows)
print(U2.rid.min(), U2.rid.max(), len(U2), U2.status.value_counts().to_dict())
L=pd.DataFrame(json.load(open('/workspace/anauma/chaos_lambda/horse_rows.json'))['rows'])
M=L.merge(U2, on=['rid','u'], how='left')
print('merged', M.key.notna().mean())
# compute pf per horse key: prior rid < current, finish>=1
M=M.sort_values(['key','rid']).reset_index(drop=True)
pf=np.full(len(M), np.nan)
for k, idx in M.groupby('key', sort=False).indices.items():
    vals=[]
    for i in idx:
        if vals: pf[i]=np.mean(vals)
        f=M.fin.values[i]; n=M.field.values[i]
        if f is not None and np.isfinite(f) and f>=1:
            vals.append(1-(f-1)/max(n-1,1))
M['pf_calc']=pf
ok=M.pf.notna()|M.pf_calc.notna()
print('pf diff', (M.pf.fillna(-9)-M.pf_calc.fillna(-9)).abs().describe())
print('hs vs count?')
M.to_pickle('_unified_pf.pkl')
