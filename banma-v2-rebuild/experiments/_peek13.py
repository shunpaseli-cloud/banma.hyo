import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',200)
B='/home/workdir/banma-hyo/validations/'
RF=pd.read_pickle(B+'miss_deep_dive_20261228/_race_features.pkl')
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
RF=RF.sort_values(['date','race_no']).reset_index(drop=True)
RF['prev_same_day_calc']=RF.groupby('date').moisture.shift(1)
m=RF.moist_prev_race_same_day.notna()
print('moist_prev_race_same_day == previous race moisture same day', (RF.loc[m,'moist_prev_race_same_day']==RF.loc[m,'prev_same_day_calc']).mean())
dm=RF.groupby('date').moisture.mean()
RF['prevday_calc']=RF.date.map(dm.shift(1))
m2=RF.moist_prevday_mean.notna()
print('moist_prevday_mean == previous meeting-day mean', np.isclose(RF.loc[m2,'moist_prevday_mean'],RF.loc[m2,'prevday_calc']).mean())
print('moisture missing by year', RF.groupby('year').moisture.apply(lambda s:s.isna().sum()).to_dict())
print('within-day moisture nunique mean', RF.groupby('date').moisture.nunique().mean())
# moisture source by date
ss=S.drop_duplicates('rid')[['rid','moist_src','src']]
RF=RF.merge(ss,on='rid',how='left')
RF['srcshort']=RF.moist_src.str.replace(r'HTML .*','HTML',regex=True)
print(pd.crosstab(RF.year, RF.srcshort))
# correlation of current moisture with previous race same day
print('corr moisture vs prev same day', RF.moisture.corr(RF.moist_prev_race_same_day))
# layer vs age
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
print(pd.crosstab(Z.layer, Z.age))
print(Z.groupby('layer').is_graded.mean(), Z.groupby('layer').is_le3.mean())
# check race-level layer consistency with max age
ra=Z.groupby('rid').agg(layer=('layer','first'),maxage=('age','max'),minage=('age','min'))
print(pd.crosstab(ra.layer, ra.maxage))
