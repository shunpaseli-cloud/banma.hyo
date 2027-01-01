import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
H=pd.read_pickle(B+'miss_deep_dive_20261228/_horses.pkl')
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
RF=pd.read_pickle(B+'miss_deep_dive_20261228/_race_features.pkl')
for n,d in [('H',H),('S',S),('Z',Z)]:
    print(n, d.shape, d.rid.nunique(), d.date.min(), d.date.max(), 'dup rid-umaban', d.duplicated(['rid','umaban']).sum())
kH=set(zip(H.rid,H.umaban)); kS=set(zip(S.rid,S.umaban)); kZ=set(zip(Z.rid,Z.umaban))
print('H-S',len(kH-kS),'S-H',len(kS-kH),'H-Z',len(kH-kZ),'Z-H',len(kZ-kH))
print('H not S', sorted(kH-kS)[:10]); print('H not Z', sorted(kH-kZ)[:10])
cols=['rid','umaban','horse','age','status','finish','sled','jockey','moisture','band','prev_bw','bw_today','bw_today_ref','prev_bw_calc','bw_before_prev','prev_bw_change','has_prev','prev_date','prev_rid','prev_finish','days_since','career_starts','h_n','score','model_rank','rank','past_form']
print(H[H.rid=='20230102-R01'][cols].to_string())
print(H.status.value_counts(dropna=False))
print('bw_today==bw_today_ref', (H.bw_today==H.bw_today_ref).mean(), 'prev_bw==prev_bw_calc', (H.prev_bw.fillna(-1)==H.prev_bw_calc.fillna(-1)).mean())
print(S.src.value_counts(), S.moist_src.value_counts(), S.split.value_counts(), S.bucket3.value_counts())
print(Z.sex.value_counts(dropna=False))
print(RF[['moisture','moist_absdiff_race','moist_prev_race_same_day','moist_jump_intraday','moist_prevday_mean','moist_jump_prevday']].describe())
print(RF[['rid','moisture','moist_prev_race_same_day','moist_jump_intraday','moist_prevday_mean','moist_jump_prevday']].head(15))
