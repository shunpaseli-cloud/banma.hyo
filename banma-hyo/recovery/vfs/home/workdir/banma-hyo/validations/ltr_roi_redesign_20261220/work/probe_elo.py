import sys, json, pandas as pd, numpy as np
sys.path.insert(0,'/workspace/banma_exp_high_moisture/scripts')
import hm_feats as H
uni=json.load(open('/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/races_unified_20261214.json'))
print(len(uni), min(r['date'] for r in uni))
hf=H.build(uni,{})
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
e=np.array([hf.get((r,int(u)),{}).get('elo',np.nan) for r,u in zip(F.rid,F.umaban)])
ok=np.isfinite(e)&F.elo.notna(); print('elo match', np.isclose(e[ok],F.elo[ok]).mean(), np.nanmax(np.abs(e[ok]-F.elo[ok])), np.isnan(e).sum())
