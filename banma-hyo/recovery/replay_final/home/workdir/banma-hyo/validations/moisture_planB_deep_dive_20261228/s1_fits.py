from common import *
import itertools, os
from scipy.optimize import minimize
CACHE = 'fits_cache.pkl'
FITS = pickle.load(open(CACHE,'rb')) if os.path.exists(CACHE) else {}
def save(): pickle.dump(FITS, open(CACHE,'wb'))

def fit_bw(xs, lam):
    comps = [race_components(x,'base',0.0) for x in xs]
    def obj(v):
        mult = ONE.copy(); mult[2] = v[0]
        tot=0; g=0
        for x,(raw,C) in zip(xs,comps):
            ll, gg = pl_ll_grad(x, raw, C, mult)
            tot += ll; g += gg[FREE.index(2)]
        return -(tot - lam*(v[0]-1)**2), -(np.array([g]) - 2*lam*(v-1))
    res = minimize(obj, [1.0], jac=True, method='L-BFGS-B')
    m = ONE.copy(); m[2] = res.x[0]; return m

for per in ['inner_train_2023_2024','train_2023_2025']:
    xs = races_in(per)
    for lam in [0.3,1,3,10,30,100,300,1000,3000]:
        for mode,w in [('base',0.0)]+[('blend',w) for w in WGRID]:
            k=('glob',per,lam,mode,w)
            if k in FITS: continue
            m = fit_mult(xs, mode, w, lam)
            FITS[k] = dict(mode=mode,w=w,mult=m,ll=ll_of(xs,mode,w,m))
        k=('bwfit',per,lam)
        if k not in FITS: FITS[k]=fit_bw(xs,lam)
        save(); log('global done', per, lam)
    # band independent fits, pure (base mode), no anchor
    for lam in [1,3,10,30,100,300,1000]:
        for b in range(NB):
            xb = races_in(per, b)
            k=('band',per,lam,b)
            if k in FITS: continue
            FITS[k] = dict(mult=fit_mult(xb,'base',0.0,lam) if xb else ONE.copy(), n=len(xb))
        save(); log('band done', per, lam)
save(); log('all fits saved')
