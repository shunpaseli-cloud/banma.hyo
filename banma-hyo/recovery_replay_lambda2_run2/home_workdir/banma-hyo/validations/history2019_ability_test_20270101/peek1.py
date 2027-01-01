
import pandas as pd, numpy as np
I=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
a=np.load('/workspace/banma_age_models/outputs/horse_arrays.npz')
X=a['X29']
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
b=b.drop_duplicates(['rid','umaban']).set_index(['rid','umaban'])
key=list(zip(I.rid,I.u.astype(int)))
cs=np.array([b.pre_career_starts.get(k,np.nan) for k in key])
d=pd.DataFrame(dict(date=I.date, hs=X[:,11], cs=cs, age=X[:,3]))
d['y']=d.date.str[:4]
print(d.groupby('y')[['hs','cs']].mean())
print(d.groupby('y').apply(lambda g: pd.Series(dict(corr=np.corrcoef(g.hs.fillna(0), g.cs.fillna(0))[0,1], eq=(g.hs==g.cs).mean(), hs_lt_cs=(g.hs<g.cs).mean(), hs0=(g.hs==0).mean()))))
print(d[(d.y=='2023')].head(10))
print('hs nan', np.isnan(X[:,11]).mean())
