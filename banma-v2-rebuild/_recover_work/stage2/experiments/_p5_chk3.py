import pandas as pd
a=pd.read_csv('/home/workdir/banma-v2-rebuild/data_scraped/body_weight_20261228_20261230.csv')
print(a.columns.tolist(), len(a))
b=pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/fwd_bw_20261228_30.csv')
wc=[c for c in a.columns if 'weight' in c or 'bw' in c]; print(wc)
m=a.merge(b,on=['rid','umaban'])
print(len(m), 'equal', int((m[wc[0]]==m.bw_official).sum()), 'both na', int((m[wc[0]].isna()&m.bw_official.isna()).sum()))
print(m[(m[wc[0]]!=m.bw_official)][['rid','umaban',wc[0],'bw_official']].head())
