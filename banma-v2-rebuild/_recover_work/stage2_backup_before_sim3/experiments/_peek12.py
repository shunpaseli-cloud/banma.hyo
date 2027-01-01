import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
Z=Z.merge(S[['rid','umaban','fin_score','top3','win']],on=['rid','umaban'],how='left',suffixes=('','_s'))
Z=Z.sort_values(['horse_key','date','race_no']).reset_index(drop=True)
Z['t3']=(Z.finish<=3).astype(float)
Z.loc[Z.finish.isna(),'t3']=0
print('top3 col vs finish<=3', (Z.top3==(Z.finish<=3)).mean())
g=Z.groupby('horse_key')
prior_t3=g.t3.transform(lambda s: s.shift(1).expanding().mean())
prior_cnt=g.cumcount()
print('h_top3 vs prior top3 rate corr', Z.h_top3.corr(prior_t3), 'mad', (Z.h_top3-prior_t3).abs().mean())
incl_t3=g.t3.transform(lambda s: s.expanding().mean())
print('h_top3 vs incl top3 rate corr', Z.h_top3.corr(incl_t3), 'mad', (Z.h_top3-incl_t3).abs().mean())
# career_top3 is rate? 
print(Z[['career_top3','h_top3','career_win']].describe())
# jockey prior
Z=Z.sort_values(['jockey','date','race_no'])
gj=Z.groupby('jockey')
print('j_n == jockey prior starts', (Z.j_n==gj.cumcount()).mean())
pj=gj.t3.transform(lambda s: s.shift(1).expanding().mean())
print('j_top3_sh corr prior', Z.j_top3_sh.corr(pj))
# same day earlier races included? check j_n vs prior starts strictly before date
Z['j_prior_before_day']=Z.groupby('jockey').date.transform(lambda s: pd.Series(np.arange(len(s)),index=s.index)) 
# count starts of jockey on earlier dates
tmp=Z.groupby(['jockey','date']).size().rename('n').reset_index()
tmp['cum_before']=tmp.groupby('jockey').n.cumsum()-tmp.n
Z=Z.merge(tmp[['jockey','date','cum_before']],on=['jockey','date'],how='left')
print('j_n == starts before same day', (Z.j_n==Z.cum_before).mean(), ' j_n == starts before incl earlier same day', (Z.j_n==gj.cumcount().values).mean() if False else '')
print(Z[['jockey','date','race_no','j_n','cum_before']].head(30).to_string())
