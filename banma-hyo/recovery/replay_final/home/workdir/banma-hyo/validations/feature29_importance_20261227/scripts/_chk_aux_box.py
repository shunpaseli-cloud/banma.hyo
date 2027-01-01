import sys; sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
S=pd.read_csv(V+'/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4e.csv',encoding='utf-8-sig')
S=S[(S.layer=='≥4歳平場')&(S.date<'2023-01-01')]
ok=raw=zz=n=0
for rid,g in S.groupby('race_id'):
    s=g.score.values.astype(float)
    if len(g)<3 or not np.isfinite(s).all(): continue
    mem=(g.name.values=='メムロボブサップ'); mi=int(np.where(mem)[0][0]) if mem.any() else None
    ib=set(np.where(g.in_box.values)[0]); n+=1
    raw+= set(BC.plbox(s,mi))==ib
    z=(s-s.mean())/s.std(); zz+= set(BC.plbox(z,mi))==ib
print(n,raw,zz)
