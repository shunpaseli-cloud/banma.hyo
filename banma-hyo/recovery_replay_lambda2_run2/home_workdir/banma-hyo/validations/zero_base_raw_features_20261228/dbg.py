import time, numpy as np
import pillar3 as P
print('loaded', flush=True)
cfg=dict(name='x',kind='logit',set='raw+rel',p=0.1)
t=time.time()
X,Z=P.design(P.SETS['raw+rel'], P.tr2324)
print('design', Z.shape, time.time()-t, np.isfinite(Z).all(), flush=True)
from sklearn.linear_model import LogisticRegression
t=time.time()
m=LogisticRegression(C=0.1,max_iter=3000).fit(Z[P.tr2324],P.H.y.values[P.tr2324])
print('fit', time.time()-t, m.n_iter_, flush=True)
