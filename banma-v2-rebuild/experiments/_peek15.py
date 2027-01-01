import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',120); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
H=pd.read_pickle(B+'miss_deep_dive_20261228/_horses.pkl')
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
k=set(zip(Z.rid,Z.umaban))
miss=H[[ (a,b) not in k for a,b in zip(H.rid,H.umaban)]]
print(miss.T.to_string())
for rid in miss.rid.unique():
    print(H[H.rid==rid][['umaban','horse','status','finish','score']].to_string())
# compare common columns H vs Z
common=[c for c in H.columns if c in Z.columns and c not in ('rid','umaban')]
M=H.merge(Z,on=['rid','umaban'],suffixes=('_h','_z'))
for c in common:
    a=M[c+'_h']; b=M[c+'_z']
    if a.dtype.kind in 'fiu' and b.dtype.kind in 'fiu':
        eq=(np.isclose(a.astype(float),b.astype(float),equal_nan=True)).mean()
    else:
        eq=((a.astype(str)==b.astype(str))|(a.isna()&b.isna())).mean()
    if eq<1: print('diff',c,round(eq,5))
print('n_runners vs field', (Z.n_runners==Z.field).mean(), Z.groupby('rid').size().eq(Z.groupby('rid').field.first()).mean())
print(Z.band.value_counts(dropna=False))
