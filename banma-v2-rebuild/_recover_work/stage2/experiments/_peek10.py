import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
Z=Z.sort_values(['horse_key','date','race_no']).reset_index(drop=True)
print(Z.last5_n.value_counts().sort_index())
print('debut rows', (Z.career_starts==0).sum(), 'last5_n on debut', Z[Z.career_starts==0].last5_n.value_counts().to_dict())
print(Z[Z.career_starts==0][['last5_fs_mean','career_fs_mean','past_form','win_rate_10','prev25_fs_mean']].describe())
# fin_score definition
print(Z.groupby('finish').fin_score.agg(['min','max','count']).head(12))
print(Z.groupby('status').fin_score.agg(['min','max','count']))
# check last5 mean excluding current: compute prior fin_score mean of last5
Z['fs']=Z.fin_score
g=Z.groupby('horse_key').fs
prior_last5 = g.transform(lambda s: s.shift(1).rolling(5,min_periods=1).mean())
incl_last5 = g.transform(lambda s: s.rolling(5,min_periods=1).mean())
prior_all = g.transform(lambda s: s.shift(1).expanding().mean())
incl_all = g.transform(lambda s: s.expanding().mean())
for nm,v in [('prior_last5',prior_last5),('incl_last5',incl_last5)]:
    print(nm, 'corr', Z.last5_fs_mean.corr(v), 'mad', (Z.last5_fs_mean-v).abs().mean())
for nm,v in [('prior_all',prior_all),('incl_all',incl_all)]:
    print(nm, 'corr career_fs', Z.career_fs_mean.corr(v), 'mad', (Z.career_fs_mean-v).abs().mean(), 'corr past_form', Z.past_form.corr(v), 'mad', (Z.past_form-v).abs().mean())
# debut last5_fs_mean equals?
d=Z[Z.career_starts==0]
print('debut last5 == incl', (d.last5_fs_mean-incl_last5[d.index]).abs().mean(), 'debut career_fs vs incl', (d.career_fs_mean-incl_all[d.index]).abs().mean())
print(Z[['career_n_hist','career_starts','pf_n','last5_n']].describe())
print('career_n_hist==career_starts', (Z.career_n_hist==Z.career_starts).mean())
