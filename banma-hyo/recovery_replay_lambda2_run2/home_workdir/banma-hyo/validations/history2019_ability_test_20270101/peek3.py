
import pandas as pd, numpy as np, sys
V='/home/workdir/banma-hyo/validations'
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv'); print(BH.shape, BH.columns.tolist()); print(BH.head(3).to_string())
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv'); print(BR.shape, BR.columns.tolist()); print(BR.head(2).to_string())
sys.path.insert(0, f'{V}/continuous_moisture_feature_20261228')
import engine as EN
BC=EN.BC
races=BC.load_races()
rc=races[0]
print(len(races)); print({k:(type(v).__name__, (v if not hasattr(v,'__len__') or isinstance(v,str) else list(v)[:12])) for k,v in rc.items()})
print(pd.Series([r['layer'] for r in races]).value_counts())
print(min(r['date'] for r in races), max(r['date'] for r in races))
