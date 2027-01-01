
import pandas as pd, numpy as np, sys
V='/home/workdir/banma-hyo/validations'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
races=BC.load_races()
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
sc=[np.array([key[(rc['rid'],int(u))] for u in rc['u']]) for rc in races]
B=BC.evaluate(races, sc)
mm=B.merge(BR,on='rid')
print(B.hit.sum(), round(B.pay.sum()/len(B)/6,2), (B.cat=='0頭絡み').sum(), (mm.box_x==mm.box_y).mean(), BR.zero.sum(), BR.hit.sum())
bad=mm[mm.box_x!=mm.box_y]; print(bad.layer_x.value_counts()); print(bad.head(5)[['rid','layer_x','box_x','box_y']].to_string())
# maybe lowj applied differently
print(BH.groupby('layer').modeled.mean())
