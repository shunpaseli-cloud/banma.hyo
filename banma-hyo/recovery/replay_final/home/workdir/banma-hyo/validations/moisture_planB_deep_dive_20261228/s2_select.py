from common import *
import itertools
FITS = pickle.load(open('fits_cache.pkl','rb'))
IN = 'inner_train_2023_2024'
ROWS = []; EVSTORE = {}

def const_params(mode, w, mult, active=None):
    out=[]
    for b in range(NB):
        if active is not None and b not in active: out.append(dict(mode='base', w=0.0, mult=ONE.copy()))
        else: out.append(dict(mode=mode, w=w, mult=mult.copy()))
    return out

def record(fam, desc, Ev, extra):
    a = summ(Ev,'inner_val_2025'); b = summ(Eb,'inner_val_2025')
    pm = period_mask(Ev,'inner_val_2025')
    ROWS.append(dict(family=fam, desc=desc, **extra, val_hits=a['hits'], val_roi=a['roi_pct'], val_zero=a['zero'],
                     d_hits=a['hits']-b['hits'], d_roi=round(a['roi_pct']-b['roi_pct'],3), d_zero=a['zero']-b['zero'],
                     changed=int((Ev.box[pm].values!=Eb.box[pm].values).sum())))
    EVSTORE[(fam, desc)] = Ev

# ---- (a) global all25
for pure in [True, False]:
    for lam in [0.3,1,3,10,30,100,300,1000,3000]:
        modes = [('base',0.0)] if pure else [('base',0.0)]+[('blend',w) for w in WGRID]
        best=None
        for mode,w in modes:
            f=FITS[('glob',IN,lam,mode,w)]
            if best is None or f['ll']>best[0]: best=(f['ll'],mode,w,f['mult'])
            Ev = evaluate(spec_from(const_params(mode,w,f['mult'])))
            record('a_global_pure' if pure else 'a_global_mixed_each', f'lam{lam}_{mode}{w}', Ev, dict(lam=lam, mode=mode, w=w))
        Ev = evaluate(spec_from(const_params(best[1],best[2],best[3])))
        record('a_global_pure' if pure else 'a_global_mixed_LLmode', f'lam{lam}_{best[1]}{best[2]}', Ev, dict(lam=lam, mode=best[1], w=best[2]))
    log('a done', pure)

# ---- (b) bw only
for bw in np.round(np.arange(0.8, 2.0001, 0.05), 2):
    m = ONE.copy(); m[2]=bw
    Ev = evaluate(spec_from(const_params('base',0.0,m)))
    record('b_bw_only', f'bw{bw}', Ev, dict(bw=bw))
for lam in [0.3,1,3,10,30,100,300,1000,3000]:
    m = FITS[('bwfit',IN,lam)]
    Ev = evaluate(spec_from(const_params('base',0.0,m)))
    record('b_bw_fit', f'lam{lam}_bw{m[2]:.3f}', Ev, dict(lam=lam, bw=float(m[2])))
log('b done')

# ---- (c) band diff only (global fixed 1.0), pure w
def band_params(per, lam, nmin, h, tb):
    raw=[]
    for b in range(NB):
        f=FITS[('band',per,lam,b)]
        if f['n'] < nmin: raw.append(dict(mode='base', w=np.nan, mult=ONE.copy(), n=f['n']))
        else: raw.append(dict(mode='base', w=np.nan, mult=f['mult'].copy(), n=f['n']))
    prm = raw if h==0 else smooth_bins(raw, h)
    prm = [dict(p, mode='base', w=0.0) for p in prm]
    if tb>0: prm=[dict(p, mult=(1-tb)*p['mult']+tb*ONE) for p in prm]
    return prm
for lam, nmin, h, tb in itertools.product([1,3,10,30,100,300,1000],[1,20,50,100],[0.0,0.5,1.0,2.0,3.0,5.0],[0.0,0.5]):
    prm = band_params(IN, lam, nmin, h, tb)
    Ev = evaluate(spec_from(prm))
    d=f'lam{lam}_nmin{nmin}_h{h}_tb{tb}'
    record('c_band_diff_only', d, Ev, dict(lam=lam,nmin=nmin,h=h,tb=tb))
log('c done')
pd.DataFrame(ROWS).to_csv('selection_inner_val2025_abc.csv', index=False, encoding='utf-8-sig')
pickle.dump(EVSTORE, open('evstore_abc.pkl','wb'))
S=pd.DataFrame(ROWS)
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
for fam,g in S.groupby('family'):
    print('=====',fam)
    print(g.sort_values(['val_hits','val_roi'],ascending=False).head(12)[['desc','val_hits','val_roi','val_zero','changed']].to_string(index=False))
