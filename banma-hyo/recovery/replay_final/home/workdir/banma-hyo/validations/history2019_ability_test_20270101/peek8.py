
import pandas as pd, numpy as np, re
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
names=a.groupby(['rid']).agg(name=('pre_race_name','first'), date=('date','first'), minage=('pre_age','min')).reset_index()
g=names[names.name.astype(str).str.contains('第') & ~names.name.astype(str).str.contains('まであと')]
print(len(g)); print(g.name.value_counts().to_string())
