
import pandas as pd, numpy as np, re
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
names=a.groupby('rid').pre_race_name.first()
odd=[n for n in names.unique() if not re.match(r'^[ＡＢＣ]\d', str(n))]
print(len(odd)); print(sorted(map(str,odd)))
R=pd.read_csv('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv')
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
# names for baseline period? b doesn't have race name. use run_times?
