import pandas as pd
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
print('ZB',Z.shape); print(list(Z.columns))
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl'); print('S',S.shape); print(list(S.columns))
R=pd.read_pickle(B+'miss_deep_dive_20261228/_race_features.pkl'); print('R',R.shape); print(list(R.columns))
H=pd.read_pickle(B+'miss_deep_dive_20261228/_horses.pkl'); print('H',H.shape); print(list(H.columns))
print(Z[['rid','umaban','horse','horse_key','jockey','sled','finish','date','race_no']].head(3).to_string())
for f in ['racecards_20261228_20270102.csv','results_20261228_20261230.csv']:
  d=pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/'+f); print(f); print(d.head(3).to_string())
print(Z.jockey.head(10).tolist())
