import pandas as pd, numpy as np
S=pd.read_pickle('/home/workdir/banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl')
S=S.sort_values(['horse_key','date','race_no']).copy()
S['t3']=(S.finish<=3).astype(float).where(S.finish.notna(),0.0)
def prior_bucket(g, col):
    out=np.full(len(g),np.nan); cnt=np.zeros(len(g)); hist={}
    b=g[col].values; t=g.t3.values
    for i in range(len(g)):
        h=hist.get(b[i])
        if h and h[1]>0: out[i]=h[0]/h[1]
        cnt[i]=h[1] if h else 0
        h=hist.setdefault(b[i],[0,0]); h[0]+=t[i]; h[1]+=1
    return pd.DataFrame({'calc':out,'cnt':cnt},index=g.index)
for col,n,r in [('abs_b','abs_n','abs_top3'),('rel_b','rel_n','rel_top3')]:
    res=S.groupby('horse_key',group_keys=False).apply(lambda g: prior_bucket(g,col))
    S2=S.join(res)
    print(col, 'n==prior count in bucket', (S2[n]==S2.cnt).mean(), ' rate corr', S2[r].corr(S2.calc), 'mad', (S2[r]-S2.calc).abs().mean())
    # inclusive?
print(S[['abs_top3','abs_top3_sh','h_top3_sh']].corr())
