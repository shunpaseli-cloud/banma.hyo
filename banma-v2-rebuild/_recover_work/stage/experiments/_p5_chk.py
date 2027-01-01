import pandas as pd, numpy as np
Z=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl')
t=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/run_times_2022_2026.csv')
t['race_no']=t.rid.str[-2:].astype(int)
t['field_all']=t.groupby('rid').umaban.transform('size').astype(float)
t['field_st']=t.groupby('rid').status.transform(lambda s: (~s.eq('not_finished_or_unknown')).sum()).astype(float)
t=t.sort_values(['horse','date','race_no']).reset_index(drop=True)
okfin=t.status.eq('finished') & t.finish.notna()

def last5(s):
    vals=[]; out=[]
    for v in s:
        out.append(float(np.mean(vals[-5:])) if vals else np.nan)
        if pd.notna(v):
            vals.append(float(v))
    return pd.Series(out, index=s.index)

for fld in ['field_all','field_st']:
    t['_fs']=np.where(okfin,(t[fld]-t.finish)/(t[fld]-1),np.nan).astype(float)
    g=t.groupby('horse')
    csum=g._fs.transform(lambda s: s.fillna(0).shift(1).fillna(0).cumsum()).astype(float)
    cnt=g._fs.transform(lambda s: s.notna().astype(float).shift(1).fillna(0).cumsum()).astype(float)
    t['c_'+fld]=csum/cnt.replace(0,np.nan)
    t['l_'+fld]=g._fs.transform(last5).astype(float)
m=Z.merge(t[['rid','umaban','c_field_all','c_field_st','l_field_all','l_field_st']], on=['rid','umaban'], how='left')
n22=set(t.loc[t.date<'2023','horse'])
for flag,name in [(m.horse.isin(n22),'has2022'),(~m.horse.isin(n22),'no2022')]:
  for a,b in [('career_fs_mean','c_field_all'),('career_fs_mean','c_field_st'),('last5_fs_mean','l_field_all'),('last5_fs_mean','l_field_st'),('past_form','c_field_st')]:
    ok=flag & m[a].notna() & m[b].notna()
    print(name,a,b, round(float(np.isclose(m.loc[ok,a].astype(float), m.loc[ok,b].astype(float), atol=1e-5).mean()),5), int(ok.sum()))
