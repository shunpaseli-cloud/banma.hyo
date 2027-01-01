import pandas as pd
f=pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_features.csv.gz')
Z=pd.read_pickle('/home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl')
m=f[(f.has_prev==1)&f.prev_bw.isna()]
print(m[['rid','horse','days_since']].head(30).to_string())
print(Z.groupby('date').bw_today.apply(lambda s: s.isna().mean()).tail(12))
