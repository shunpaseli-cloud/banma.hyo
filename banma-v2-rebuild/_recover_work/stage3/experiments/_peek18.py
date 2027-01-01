import pandas as pd, numpy as np
B='/home/workdir/banma-hyo/validations/'
Z=pd.read_pickle(B+'zero_base_raw_features_20261228/_zb_horses.pkl')
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
print('moist_diff == moisture - prev_moisture', np.isclose((Z.moisture-Z.prev_moisture).fillna(-9), Z.moist_diff.fillna(-9)).mean())
print('band_changed vs', pd.crosstab(Z.band_changed, Z.band==Z.prev_band).to_dict())
# band_top3_cur: prior top3 rate in same band as current band?
Zs=Z.sort_values(['horse_key','date','race_no']).copy()
Zs['t3']=(Zs.finish<=3).astype(float).where(Zs.finish.notna(),0.0)
# compute prior rate in same band
def prior_band(g):
    out=np.full(len(g),np.nan); cnt=np.zeros(len(g))
    bands=g.band.values; t=g.t3.values
    hist={}
    for i in range(len(g)):
        b=bands[i]
        if b in hist and hist[b][1]>0: out[i]=hist[b][0]/hist[b][1]
        cnt[i]=hist.get(b,[0,0])[1]
        h=hist.setdefault(b,[0,0]); h[0]+=t[i]; h[1]+=1
    return pd.DataFrame({'calc':out,'cnt':cnt},index=g.index)
res=Zs.groupby('horse_key',group_keys=False).apply(prior_band)
Zs=Zs.join(res)
print('band_n_cur == prior count same band', (Zs.band_n_cur.fillna(-1)==Zs.cnt).mean())
print('band_top3_cur corr calc', Zs.band_top3_cur.corr(Zs.calc), 'mad', (Zs.band_top3_cur-Zs.calc).abs().mean())
print(Zs[['band_n_cur','cnt','band_top3_cur','calc']].dropna().head(10))
# prev_fs vs prev fin_score
S2=S[['rid','umaban','fin_score']]
Zs=Zs.merge(S2,on=['rid','umaban'],how='left').sort_values(['horse_key','date','race_no'])
Zs['fs_shift']=Zs.groupby('horse_key').fin_score.shift(1)
print('prev_fs == prev fin_score', np.isclose(Zs.prev_fs.fillna(-9),Zs.fs_shift.fillna(-9)).mean(), 'corr', Zs.prev_fs.corr(Zs.fs_shift))
# abs/rel stats in S: prior?
print(S[['abs_n','rel_n','p_n']].describe())
