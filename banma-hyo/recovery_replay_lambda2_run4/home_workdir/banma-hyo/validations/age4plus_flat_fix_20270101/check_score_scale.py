import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC
races=BC.load_races()
BH=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
base=[np.array([key[(rc['rid'],int(u))] for u in rc['u']],float) for rc in races]
bs=BC.base_scores(races)
print('BH equals base_scores', all(np.allclose(a,b) for a,b in zip(base,bs)))
def z(s):
    sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
E0=BC.evaluate(races,bs); Ez=BC.evaluate(races,[z(s) for s in bs])
print('raw hits',E0.hit.sum(),'z hits',Ez.hit.sum(),'box diffs',(E0.box!=Ez.box).sum(), 'by layer', E0[E0.box!=Ez.box].layer.value_counts().to_dict())
