import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
S=pd.read_pickle('/home/workdir/banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl')
Z=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl')
print(S[['sled','h_sled_mean_prior','rel','race_mean_sled']].describe())
print('rel == sled - race_mean_sled', np.isclose(S.rel, S.sled-S.race_mean_sled).mean())
Ss=S.sort_values(['horse_key','date','race_no']).copy()
Ss['sled_prior_mean']=Ss.groupby('horse_key').sled.transform(lambda s: s.shift(1).expanding().mean())
print('h_sled_mean_prior == prior mean sled', np.isclose(Ss.h_sled_mean_prior.fillna(-1), Ss.sled_prior_mean.fillna(-1)).mean(), 'corr', Ss.h_sled_mean_prior.corr(Ss.sled_prior_mean))
# abs_n: prior starts in same abs bucket?
print(pd.crosstab(S.abs_b, pd.cut(S.sled, [0,600,650,700,1000])))
print(S.groupby('abs_b').sled.describe())
print(pd.crosstab(S.rel_b, pd.cut(S.rel, [-100,-5,0,5,100])))
for c in ['abs_n','abs_top3_sh','rel_n','rel_top3_sh','abs_dtop3','rel_dtop3','abs_other_top3_sh','p_dtop3_h','p_dtop3_j','p_other_top3_sh']:
    print(c, S[c].describe().round(3).to_dict(), 'na', round(S[c].isna().mean(),3))
print(Z[['sled_last3_mean','days_since']].describe())
print('days_since quantiles', Z.days_since.quantile([.05,.1,.25,.5,.75,.9,.95]).to_dict())
