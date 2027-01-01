import pandas as pd, numpy as np, itertools
V='/home/workdir/banma-hyo/validations'
S=pd.read_csv(V+'/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4c.csv').rename(columns={'race_id':'rid'})
C=pd.read_pickle(V+'/moisture_backfill_2019_2022_lambda2/C_horse_scores_v5c.pkl')
R=pd.read_csv(V+'/moisture_backfill_2019_2022_lambda2/d4c/D3_race_level.csv').set_index('rid')
S=S.merge(C[['rid','umaban','mem']],on=['rid','umaban'],how='left')
_C={n:list(itertools.combinations(range(n),3)) for n in range(3,19)}; _P=list(itertools.permutations(range(3)))
def plbox(u,must=None):
    u=np.asarray(u,float); p=np.exp(u-u.max()); p/=p.sum(); best=None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t=0.0
        for a,b,cc in _P:
            i,j,k=c[a],c[b],c[cc]; t+=p[i]*p[j]/max(1-p[i],1e-12)*p[k]/max(1-p[i]-p[j],1e-12)
        if best is None or t>best[0]: best=(t,c)
    return best[1]
def topbox(u,s,mi):
    order=sorted(range(len(u)),key=lambda k:(-s[k],u[k]))
    if mi is not None: order=[mi]+[k for k in order if k!=mi]
    return tuple(sorted(order[:3]))
ok={};bad={}
for rid,g in S.groupby('rid',sort=False):
    if rid not in R.index: continue
    g=g.reset_index(drop=True)
    if not np.isfinite(g.score.values).all(): continue
    u=g.umaban.values; s=g.score.values.astype(float); mem=g.mem.values.astype(bool)
    mi=int(np.where(mem)[0][0]) if mem.any() else None
    L=R.layer[rid]
    bi=tuple(sorted(plbox(s,mi))) if L=='≥4歳平場' else topbox(u,s,mi)
    bs='-'.join(map(str,sorted(int(u[k]) for k in bi)))
    d=ok if bs==R.box[rid] else bad
    d[L]=d.get(L,0)+1
print('ok',ok,'bad',bad)
