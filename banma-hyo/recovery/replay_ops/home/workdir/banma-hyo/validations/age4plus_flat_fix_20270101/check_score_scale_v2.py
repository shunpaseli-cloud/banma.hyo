import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC
races=BC.load_races()
BH=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
base=[np.array([key[(rc['rid'],int(u))] for u in rc['u']],float) for rc in races]
E=BC.evaluate(races,base); print('BH hits',E.hit.sum(),'zero',(E.cat=='0頭絡み').sum())
B=pd.read_csv('/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
print('saved base hits',B.hit.sum(), (E.box.values==B.box.values).mean())
