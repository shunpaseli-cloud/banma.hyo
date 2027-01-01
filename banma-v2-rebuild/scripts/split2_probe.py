import pandas as pd
R=pd.read_pickle('/workspace/banma-v2-rebuild/data/base_runs_v1.pkl')['races']
r=R[(R.date<='2026-12-21')&(R.date>='2026-01-01')].sort_values('date')
ds=sorted(r.date.unique())
for d in ds:
    n=(r.date>=d).sum()
    if 880<=n<=910: print(d,n)
c=R[(R.date>='2025-01-01')&(R.date<='2026-11-07')]; print('con',len(c))
