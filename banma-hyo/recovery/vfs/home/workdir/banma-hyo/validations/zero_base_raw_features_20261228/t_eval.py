import time, numpy as np
t=time.time()
import pillar3 as P
print('import',time.time()-t, flush=True)
cfg=dict(name='x',kind='hgbclf',set='raw',p=(0.05,31,50))
t=time.time(); s,_=P.fit_predict(cfg,P.tr2324); print('hgb fit',time.time()-t, flush=True)
t=time.time(); E=P.evaluate(s); print('eval',time.time()-t, E.hit.sum(), flush=True)
