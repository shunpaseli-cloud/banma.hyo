import pandas as pd
D=pd.read_pickle('/workspace/banma-v2-rebuild/data/base_runs_v1.pkl'); R=D['races']
import importlib.util,sys
sys.argv=['x']
src=open('/workspace/banma-v2-rebuild/experiments/rebuild_features_r1.py').read().split('D=pd.read_pickle')[0]
exec(src)
r=R[(R.date>='2026-01-01')&(R.date<='2026-12-21')].copy(); r['g']=r.race_name.map(is_graded)
for _,x in r[r.g==1].iterrows(): print(x.date, x.race_no, x.race_name)
