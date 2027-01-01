
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/'
F=pd.read_pickle(OUT+'features_history_ability.pkl')
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
b['date']=b.date.astype(str)
# count listed starts in b strictly before date per horse
b=b.sort_values(['horse_key','date','race_no'])
b['n_prior_listed']=b.groupby('horse_key').cumcount()
first=b.groupby('horse_key').head(1).set_index('horse_key').pre_career_starts
b['expected']=b.n_prior_listed + b.horse_key.map(first)
b['diff']=b.pre_career_starts-b.expected
bb=b[b.date>='2023-01-02']
print('rows', len(bb), 'exact', (bb['diff']==0).mean(), 'diff value counts'); print(bb['diff'].value_counts().head(10))
print(bb.groupby(bb.date.str[:4])['diff'].apply(lambda s:(s==0).mean()))
# compare with history file counts
F2=F.merge(b[['rid','umaban','n_prior_listed']], on=['rid','umaban'], how='left')
print('obs_starts vs listed prior corr', F2.obs_starts_since2019.corr(F2.n_prior_listed), (F2.obs_starts_since2019==F2.n_prior_listed).mean())
print((F2.obs_starts_since2019-F2.n_prior_listed).value_counts().head(8))
# ability: tests dated on or after debut?
ab=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/ability_test/ability_test_results_v3.csv')
x=F[F.ab_pass_to_debut.notna()]
print('pass_to_debut<0 (passed after debut?)', (x.ab_pass_to_debut<0).mean(), len(x))
print(x.ab_pass_to_debut.describe())
# tests after first race
print(F.ab_pass_to_debut.describe())
bb[bb['diff']!=0][['rid','umaban','horse','date','pre_career_starts','expected','diff']].head(20).to_csv(OUT+'audit_career_mismatch_examples.csv', index=False)
pd.DataFrame(dict(metric=['rows_2023plus','career_equals_listed_prior_plus_initial'], value=[len(bb), float((bb['diff']==0).mean())])).to_csv(OUT+'audit_career_consistency.csv', index=False)
