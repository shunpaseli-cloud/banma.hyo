import pandas as pd
H=pd.read_pickle('/workspace/banma-v2-rebuild/data/features_r1.pkl')
D=pd.read_pickle('/workspace/banma-v2-rebuild/data/base_runs_v1.pkl'); R=D['races']
r=R[(R.date>='2026-01-01')&(R.date<='2026-12-21')]
print(r.cond.value_counts().head(20).to_dict())
h=H[(H.date>='2026-01-01')&(H.date<='2026-12-21')]
a=h.groupby('rid').age.agg(['min','max','mean'])
for t in [3,4]:
    print('minage<=',t,(a['min']<=t).sum(),'maxage<=',t,(a['max']<=t).sum(), 'mean<=',t+0.5,(a['mean']<=t+0.5).sum())
# kit layers for dates in kit races.csv?
k=pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv')
print(k.layer.value_counts().to_dict(), k.date.min(), k.date.max())
k26=k[(k.date>='2026-01-01')&(k.date<='2026-12-21')]; print(k26.layer.value_counts().to_dict())
m=k26.merge(a.reset_index(),on='rid'); print(m.groupby('layer')[['min','max']].describe().round(1).to_string())
