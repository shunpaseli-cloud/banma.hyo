from common import *
import itertools
FITS = pickle.load(open('fits_cache.pkl','rb'))
INN='inner_train_2023_2024'; FIN='train_2023_2025'
pinB = params_from_csv('B_smooth', 'inner_fit_2023_2024'); pfinB = params_from_csv('B_smooth', 'final_fit_2023_2025')

def const_params(mode, w, mult, active=None):
    out=[]
    for b in range(NB):
        if active is not None and b not in active: out.append(dict(mode='base', w=0.0, mult=ONE.copy(), n=0))
        else: out.append(dict(mode=mode, w=w, mult=np.array(mult,float).copy(), n=0))
    return out

def active_bins(P): return [b for b in range(NB) if np.abs(P[b]['mult']-1).max()>1e-9]
def pure(P): return [dict(p, mode='base', w=0.0) for p in P]
def wonly(P): return [dict(p, mult=ONE.copy()) for p in P]
def clipP(P, lo, hi): return [dict(p, mult=np.clip(p['mult'], lo, hi)) for p in P]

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

C = {}   # name -> (params_inner, params_final, family, note)
def add(name, pi, pf, fam, note=''): C[name]=(pi,pf,fam,note)

add('baseline_H_prev_all3', const_params('base',0,ONE), const_params('base',0,ONE), 'baseline')
add('B_smooth_orig', pinB, pfinB, 'orig', '元の案B（混合あり）')
add('B_smooth_pure_wfix', pure(pinB), pure(pfinB), 'orig', '元の案Bの倍率のみ・w現行固定')
add('B_smooth_w_only', wonly(pinB), wonly(pfinB), 'orig', '元の案Bの混合のみ・倍率1.0')

# (a) global
for per_tag in ['pure','mixed']:
    pass
SELINFO={}
S = pd.read_csv('selection_inner_val2025_abc.csv')
def best_row(fam, require_change=False):
    g = S[S.family==fam].copy()
    if require_change: g = g[g.changed>0]
    g = g.sort_values(['val_hits','val_roi','val_zero'], ascending=[False,False,True])
    return g.iloc[0]
r = best_row('a_global_pure'); lam=r.lam
add('B_global_all25', const_params('base',0,FITS[('glob',INN,lam,'base',0.0)]['mult']), const_params('base',0,FITS[('glob',FIN,lam,'base',0.0)]['mult']), 'a', f'2025選択 {r.desc}')
SELINFO['B_global_all25']=r.desc
r = best_row('a_global_pure', True); lam=r.lam
add('B_global_all25_nontrivial', const_params('base',0,FITS[('glob',INN,lam,'base',0.0)]['mult']), const_params('base',0,FITS[('glob',FIN,lam,'base',0.0)]['mult']), 'a', f'2025選択(変更あり限定) {r.desc}')
SELINFO['B_global_all25_nontrivial']=r.desc
gm = pd.concat([S[S.family=='a_global_mixed_each'], S[S.family=='a_global_mixed_LLmode']])
gm = gm.sort_values(['val_hits','val_roi','val_zero'], ascending=[False,False,True]).iloc[0]
lam=gm.lam; mode=gm['mode']; w=float(gm.w)
add('B_global_all25_mixed', const_params(mode,w,FITS[('glob',INN,lam,mode,w)]['mult']), const_params(mode,w,FITS[('glob',FIN,lam,mode,w)]['mult']), 'a', f'2025選択 {gm.desc}')
SELINFO['B_global_all25_mixed']=gm.desc
# diagnostic: global lam=3 pure (same lam as original B)
for lam in [3,10,30]:
    add(f'diag_global_lam{lam}_pure', const_params('base',0,FITS[('glob',INN,lam,'base',0.0)]['mult']), const_params('base',0,FITS[('glob',FIN,lam,'base',0.0)]['mult']), 'diag', f'全体共通 lam={lam}')

# global applied only on original-B active bins (mask effect)
def masked(per, P_B, lam):
    m = FITS[('glob',per,lam,'base',0.0)]['mult']
    return const_params('base',0,m,active=active_bins(P_B))
lam = best_row('a_global_pure', True).lam
add('diag_global_nontrivial_on_activebins', masked(INN,pinB,lam), masked(FIN,pfinB,lam), 'diag', '全体倍率を元案Bの適用帯のみに適用')

# (b) bw only
rb = best_row('b_bw_only'); bw=float(rb.bw)
m=ONE.copy(); m[2]=bw
add('B_bw_only', const_params('base',0,m), const_params('base',0,m), 'b', f'2025選択 bw={bw}')
SELINFO['B_bw_only']=rb.desc
rb2 = best_row('b_bw_only', True); bw2=float(rb2.bw)
m=ONE.copy(); m[2]=bw2
add('B_bw_only_nontrivial', const_params('base',0,m), const_params('base',0,m), 'b', f'2025選択(変更あり限定) bw={bw2}')
SELINFO['B_bw_only_nontrivial']=rb2.desc
for bw in [1.2,1.4,1.58,1.66,1.8]:
    m=ONE.copy(); m[2]=bw
    add(f'diag_bw_{bw}', const_params('base',0,m), const_params('base',0,m), 'diag', f'前走馬体重倍率 {bw}')

# (c) band diff only
rc = best_row('c_band_diff_only')
cfg = (rc.lam, int(rc.nmin), rc.h, rc.tb)
add('B_band_diff_only', band_params(INN,*cfg), band_params(FIN,*cfg), 'c', f'2025選択 {rc.desc}')
SELINFO['B_band_diff_only']=rc.desc

# clipping of original B (pure and mixed)
for lo,hi in [(0.7,1.3),(0.8,1.2),(0.85,1.15)]:
    add(f'B_orig_clip_{lo}_{hi}_mixed', clipP(pinB,lo,hi), clipP(pfinB,lo,hi), 'clip', '元案B倍率クリップ・混合は元のまま')
    add(f'B_orig_clip_{lo}_{hi}_pure', pure(clipP(pinB,lo,hi)), pure(clipP(pfinB,lo,hi)), 'clip', '元案B倍率クリップ・w現行固定')
# shrink original B multipliers toward 1 (pure)
for a in [0.25,0.5,0.75]:
    f=lambda P: [dict(p, mode='base', w=0.0, mult=ONE+a*(p['mult']-ONE)) for p in P]
    add(f'B_orig_pure_shrink_{a}', f(pinB), f(pfinB), 'clip', f'元案B倍率の偏差を{a}倍・w現行固定')

EV = {}
for nm,(pi,pf,fam,note) in C.items():
    EV[nm] = eval_wf_params(pi, pf)
    log(nm, quick(EV[nm]))
pickle.dump(dict(C=C, EV=EV, SELINFO=SELINFO), open('stage1_candidates.pkl','wb'))
log('stage1 saved')
