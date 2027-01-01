import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
Z=Z.merge(S[['rid','umaban','fin_score','finished','bucket3']],on=['rid','umaban'],how='left')
Z=Z.sort_values(['horse_key','date','race_no']).reset_index(drop=True)
print(Z.groupby('finish').fin_score.agg(['min','max','count']))
print(Z.groupby('status').fin_score.agg(['min','max','count']))
print(Z.fin_eff.describe(), Z.groupby('finish').fin_eff.mean())
g=Z.groupby('horse_key').fin_score
prior_last5 = g.transform(lambda s: s.shift(1).rolling(5,min_periods=1).mean())
incl_last5 = g.transform(lambda s: s.rolling(5,min_periods=1).mean())
prior_all = g.transform(lambda s: s.shift(1).expanding().mean())
incl_all = g.transform(lambda s: s.expanding().mean())
for nm,v in [('prior_last5',prior_last5),('incl_last5',incl_last5)]:
    print(nm, 'corr', Z.last5_fs_mean.corr(v), 'mad', (Z.last5_fs_mean-v).abs().mean())
for nm,v in [('prior_all',prior_all),('incl_all',incl_all)]:
    print(nm, 'corr career_fs', Z.career_fs_mean.corr(v), 'mad', (Z.career_fs_mean-v).abs().mean(), 'corr past_form', Z.past_form.corr(v))
# maybe fin_eff
g2=Z.groupby('horse_key').fin_eff
for nm,v in [('prior_all_fineff',g2.transform(lambda s: s.shift(1).expanding().mean())),('incl_all_fineff',g2.transform(lambda s: s.expanding().mean()))]:
    print(nm,'corr career_fs',Z.career_fs_mean.corr(v),'mad',(Z.career_fs_mean-v).abs().mean())
# debut with history: maybe history before 2023
d=Z[(Z.career_starts==0)&(Z.last5_n==5)]
print(d[['date','horse','age','last5_fs_mean','career_fs_mean']].head(10))
print('debut w/ hist by year', d.date.str[:4].value_counts().to_dict(), 'debut no hist by year', Z[(Z.career_starts==0)&(Z.last5_n==0)].date.str[:4].value_counts().to_dict())
print('debut w/ hist age', d.age.value_counts().sort_index().to_dict())
print('debut no hist age', Z[(Z.career_starts==0)&(Z.last5_n==0)].age.value_counts().sort_index().to_dict())
