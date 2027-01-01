import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
Z=Z.sort_values(['horse_key','date','race_no']).reset_index(drop=True)
# pick a horse with many starts
hk=Z.horse_key.value_counts().index[3]
cols=['date','race_no','rid','umaban','finish','status','sled','jockey','moisture','h_n','h_top3','career_starts','career_top3','career_win','has_prev','prev_date','prev_rid','prev_finish','prev_bw','bw_today','bw_before_prev','prev_bw_change','days_since','last5_n','last5_fs_mean','career_fs_mean','win_streak','top3_streak','win_rate_10','j_n','j_top3_sh','p_n','band_n_cur','band_top3_cur','prev_fs','past_form','opp_strength','prev_opp_strength']
print(Z[Z.horse_key==hk][cols].head(25).to_string())
# check h_n == cumulative prior starts
Z['prior_cnt']=Z.groupby('horse_key').cumcount()
print('h_n == prior count', (Z.h_n==Z.prior_cnt).mean(), 'career_starts==prior', (Z.career_starts==Z.prior_cnt).mean())
# prev_bw vs previous start bw_today
Z['bw_prev_shift']=Z.groupby('horse_key').bw_today.shift(1)
Z['bw_prev2_shift']=Z.groupby('horse_key').bw_today.shift(2)
Z['rid_prev_shift']=Z.groupby('horse_key').rid.shift(1)
ok=Z[Z.has_prev==1]
print('prev_rid == shifted rid', (ok.prev_rid==ok.rid_prev_shift).mean())
print('prev_bw == previous bw_today', (ok.prev_bw.fillna(-1)==ok.bw_prev_shift.fillna(-1)).mean())
print('prev_bw == current bw_today', (ok.prev_bw.fillna(-1)==ok.bw_today.fillna(-1)).mean())
print('bw_before_prev == shift2 bw_today', (Z.bw_before_prev.fillna(-1)==Z.bw_prev2_shift.fillna(-1)).mean())
print('prev_bw_change == prev_bw - bw_before_prev', ((Z.prev_bw-Z.bw_before_prev).fillna(-999).round(1)==Z.prev_bw_change.fillna(-999).round(1)).mean())
print('prev_date < date', (pd.to_datetime(ok.prev_date)<pd.to_datetime(ok.date)).mean())
# missing 5 rows
print(Z[Z.status.isna()][['rid','umaban','horse','finish']])
