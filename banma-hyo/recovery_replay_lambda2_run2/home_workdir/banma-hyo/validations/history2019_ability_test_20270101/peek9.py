
import pandas as pd, numpy as np, sys, time
V='/home/workdir/banma-hyo/validations'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
t=time.time(); races=BC.load_races(); print('load', time.time()-t)
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
t=time.time()
for rc in races:
    s=np.array([key[(rc['rid'],int(u))] for u in rc['u']])
    BC.outcome(rc, BC.box_idx(rc, s+np.random.normal(0,0.01,len(s))))
print('eval', time.time()-t)
print(pd.Series([len(r['u']) for r in races]).value_counts().sort_index())
