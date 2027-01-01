import pandas as pd, numpy as np
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
print(Z.groupby('year').p25_n.describe())
print(Z.groupby('year').before_prev_n.mean(), Z.groupby('year').career_starts.mean())
print('before_prev_n == career_starts-1', ((Z.before_prev_n)==(Z.career_starts-1)).mean())
print(Z.p25_n.value_counts().sort_index())
Zs=Z.sort_values(['horse_key','date','race_no'])
Zs['d']=pd.to_datetime(Zs.date)
# p25 maybe starts in previous 25? 
print(Zs[Zs.horse_key==Zs.horse_key.value_counts().index[3]][['date','career_starts','p25_n','p25_top3','before_prev_n','before_prev_top3','pf_n','career_n_hist']].head(40).to_string())
print('pf_n vs career', (Z.pf_n==Z.career_starts).mean(), (Z.pf_n==Z.career_n_hist).mean())
print(Z[['pf_n','career_n_hist','career_starts']].describe())
