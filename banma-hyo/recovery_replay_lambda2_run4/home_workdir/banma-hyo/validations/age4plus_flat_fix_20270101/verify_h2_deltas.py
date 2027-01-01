import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC
V='/home/workdir/banma-hyo/validations'
races=BC.load_races(); ri={rc['rid']:k for k,rc in enumerate(races)}
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
def z(s):
    sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
ZB={rc['rid']:dict(zip(rc['u'].astype(int), z(np.array([key[(rc['rid'],int(u))] for u in rc['u']],float)))) for rc in races}
D=pd.read_csv('h2_deltas_by_window.csv.gz')
S=pd.read_csv(f'{V}/history2019_ability_test_20270101/race_level_forward.csv.gz')
S=S[(S.cand=='H2_2019_2021走歴|fixed')&(S.scope=='all')]
for (scheme,lam,scale),g in S.groupby(['scheme','lam','scale']):
    dd=D[(D.scheme==scheme)&(D.lam==lam)]
    dm={(r,int(u)):v for r,u,v in zip(dd.rid,dd.umaban,dd.delta_unit)}
    mism=0
    for rid,box in zip(g.rid,g.box):
        rc=races[ri[rid]]
        s=np.array([ZB[rid][int(u)]+scale*dm[(rid,int(u))] for u in rc['u']])
        b=BC.box_idx(rc,s); bb='-'.join(map(str,sorted(int(rc['u'][k]) for k in b)))
        mism+= bb!=box
    print(scheme,lam,scale,'races',len(g),'mismatch',mism)
