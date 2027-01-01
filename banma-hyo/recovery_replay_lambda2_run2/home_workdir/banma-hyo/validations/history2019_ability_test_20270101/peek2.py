
import pandas as pd, numpy as np
SH='/home/workdir/banma-v2-rebuild/share_for_lambda/'
h=pd.read_csv(SH+'history_2019_2021.csv', low_memory=False)
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
a=a[a.date<'2022']
m=h.merge(a,on=['rid','umaban'])
print(m[['body_weight','body_weight_raw','post_body_weight','post_body_weight_diff']].head(10))
print(m.body_weight.describe(), m.post_body_weight.describe())
print('bw raw eq', (m.body_weight_raw==m.post_body_weight).mean())
print(h.status.value_counts(), h.finish.isna().sum())
# debut
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
b['birth_year']=b.birth_date.astype(str).str[:4].astype(int)
st=b[b.pre_career_starts==0]
print('starts==0 rows', len(st), 'races', st.rid.nunique())
f=b.sort_values('date').groupby('horse_key').head(1)
print('first in data career starts distribution'); print(f.pre_career_starts.describe())
print(f.groupby('birth_year').pre_career_starts.agg(['count','mean', lambda s:(s==0).mean()]).to_string())
# check career increment consistency
print(b.groupby(b.date.str[:4]).apply(lambda g:(g.pre_career_1st+g.pre_career_2nd+g.pre_career_3rd+g.pre_career_unplaced-g.pre_career_starts).abs().mean()))
ab=pd.read_csv(SH+'ability_test/ability_test_results_v3.csv')
print(ab.groupby('name').size().describe())
print(ab[ab.status=='取消'].passed.value_counts())
print(pd.crosstab(ab.status, ab.passed))
print(ab.sled.value_counts().head())
print(ab.recheck.value_counts())
