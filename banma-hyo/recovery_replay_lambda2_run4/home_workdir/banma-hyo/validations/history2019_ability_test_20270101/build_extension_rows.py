
#!/usr/bin/env python3
"""学習期間延長用の行データ（2019〜2026年）。発走前情報のみ。
2019〜2021年: 共有 history_2019_2021.csv ＋ 月次 b（発走前累積）。2022年〜: 月次 a/b ＋ 基準の着順。
当該レースの水分・当日馬体重・オッズ・人気は使わない。前走の着順・間隔は過去走として使う。
"""
import pandas as pd, numpy as np
OUT='/home/workdir/banma-hyo/validations/history2019_ability_test_20270101/'
SH='/home/workdir/banma-v2-rebuild/share_for_lambda/'
b=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/b_runner_prerace_attrs_2019_2026_v2.csv', low_memory=False)
a=pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv', low_memory=False)
h=pd.read_csv(SH+'history_2019_2021.csv', low_memory=False)
base=pd.read_pickle('/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl')
b['date']=b.date.astype(str)
canc=set(h.loc[h.race_status=='cancelled','rid'])
b=b[~b.rid.isin(canc)].copy()
# finish: 2019-2022 from a, 2023+ from base
fa=a[['rid','umaban','post_finish','waku']].drop_duplicates(['rid','umaban'])
b=b.merge(fa,on=['rid','umaban'],how='left')
fb=base[['rid','umaban','finish']].copy(); fb['date']=base.date.astype(str)
b=b.merge(fb[['rid','umaban','finish']],on=['rid','umaban'],how='left')
b['fin']=np.where(b.date<'2023', b.post_finish, b.finish)
b['listed']=1
b=b.sort_values(['horse_key','date','race_no'])
g=b.groupby('horse_key')
b['prev_fin']=g.fin.shift(1)
b['prev_date']=g.date.shift(1)
b['days_since']=(pd.to_datetime(b.date)-pd.to_datetime(b.prev_date)).dt.days
# last5 mean finish (past only)
b['last5_fin']=g.fin.transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
b['field']=b.groupby('rid').umaban.transform('count')
b['sex_male']=(b.pre_sex=='牡').astype(float); b['sex_geld']=(b.pre_sex=='セン').astype(float)
st=b.pre_career_starts.astype(float)
b['life_starts']=st
b['life_top3_rate']=np.where(st>0,(b.pre_career_1st+b.pre_career_2nd+b.pre_career_3rd)/st.where(st>0), np.nan)
b['life_win_rate']=np.where(st>0, b.pre_career_1st/st.where(st>0), np.nan)
jr=b.pre_jockey_record_rides.astype(float)
b['jockey_top3_rate']=np.where(jr>0,(b.pre_jockey_record_1st+b.pre_jockey_record_2nd+b.pre_jockey_record_3rd)/jr.where(jr>0), np.nan)
b['race_no']=b.race_no.astype(float)
minage=b.groupby('rid').pre_age.transform('min')
b['frame']=np.where(minage<=3,'Y','O')
b['placed']=np.where(b.fin.notna(), (b.fin<=3).astype(float), np.nan)
b['year']=b.date.str[:4]
keep=['rid','date','year','umaban','horse','horse_key','frame','pre_age','sex_male','sex_geld','pre_sled_kg','waku','field','race_no',
      'life_starts','life_top3_rate','life_win_rate','jockey_top3_rate','prev_fin','days_since','last5_fin','fin','placed']
T=b[keep].rename(columns={'pre_age':'age','pre_sled_kg':'sled','waku':'gate'})
T.to_pickle(OUT+'extension_rows.pkl')
print(T.groupby('year').agg(rows=('rid','size'), races=('rid','nunique'), placed_nan=('placed', lambda s: s.isna().mean()), prevfin_nan=('prev_fin', lambda s: s.isna().mean())))
print(T.groupby(['year','frame']).size().unstack())
# baseline races coverage
print('baseline races in T', T[T.rid.isin(set(base.rid))].rid.nunique(), base.rid.nunique())
