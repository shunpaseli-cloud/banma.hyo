
import pandas as pd, numpy as np
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
print(a.pre_race_name.value_counts().head(15))
print(a.pre_race_cond.value_counts().head(30))
print(a.post_moisture_pct.isna().mean(), a.waku.isna().mean(), a.pre_sex.value_counts().to_dict())
print(a.post_finish.dtype, a.post_finish.dropna().unique()[:20])
# layer reproduction on baseline period
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
R=pd.read_csv('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv')
g=b[b.rid.isin(set(R.rid))].groupby('rid').pre_age.min()
L=R.set_index('rid').layer
df=pd.DataFrame({'minage':g, 'layer':L})
print(pd.crosstab(df.minage, df.layer))
