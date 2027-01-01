
#!/usr/bin/env python3
"""学習期間を2019年まで延ばす検証。層（≤3歳を含む枠 Y / 4歳以上枠 O）ごとの線形 Ridge。
比較: 学習開始 2022年（短期） vs 2019年（延長）。単独スコアと、本番スコアへのブレンドの両方。
"""
import sys, time
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=V+'/history2019_ability_test_20270101/'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

races=BC.load_races()
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
R=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
T=pd.read_pickle(OUT+'extension_rows.pkl')
T['half_year']=T.date.str[:4]
NR=len(races)
base_scores=[np.array([key[(rc['rid'],int(u))] for u in rc['u']], float) for rc in races]
def zrace(s):
    sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
ZB=[zrace(s) for s in base_scores]
race_half=np.array([R.loc[rc['rid'],'half'] for rc in races])
race_layer=np.array([rc['layer'] for rc in races])
def evaluate(scores):
    hit=np.zeros(NR,int); pay=np.zeros(NR); zero=np.zeros(NR,int); box=['']*NR
    for k,rc in enumerate(races):
        b,h,p,cat=BC.outcome(rc, BC.box_idx(rc, scores[k]))
        hit[k]=h; pay[k]=p; zero[k]=int(cat=='0頭絡み'); box[k]='-'.join(map(str,sorted(b)))
    return hit,pay,zero,box
bh,bp,bz,bbox=evaluate(base_scores)
assert bh.sum()==456

FE=['age','sex_male','sex_geld','sled','gate','field','race_no','life_starts','life_top3_rate','life_win_rate','jockey_top3_rate','prev_fin','days_since','last5_fin']
def fit_ridge(X,y,lam):
    mu=np.nanmean(X,0); Xf=np.where(np.isnan(X),mu,X); sd=Xf.std(0)+1e-9
    Xs=(Xf-mu)/sd
    Xa=np.column_stack([np.ones(len(Xs)),Xs])
    A=Xa.T@Xa; A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    b=np.linalg.solve(A, Xa.T@(y-y.mean()))
    return mu,sd,b
def apply(m,X):
    mu,sd,b=m; Xf=np.where(np.isnan(X),mu,X)
    return b[0]+((Xf-mu)/sd)@b[1:]

# map baseline horses to T rows
tkey={(r,int(u)):i for i,(r,u) in enumerate(zip(T.rid,T.umaban))}
HALVES=['2023前半','2023後半','2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
TEST=HALVES[2:]
def half_start(hh):
    y=hh[:4]; return f'{y}-01-01' if hh.endswith('前半') else f'{y}-07-01'
def half_end(hh):
    y=hh[:4]; return f'{y}-06-30' if hh.endswith('前半') else f'{y}-12-31'
SCHEMES={
 'expanding': {th: ('2022-01-01', HALVES[:HALVES.index(th)]) for th in TEST},
 'rolling_1y': {th: (half_start(HALVES[HALVES.index(th)-2]), HALVES[HALVES.index(th)-2:HALVES.index(th)]) for th in TEST},
}
LAMS=[1.0,10.0,100.0]
BLEND=[0.0,0.1,0.25,0.5,1.0]

# scores of extension model for each baseline race
def model_scores(train_start, train_end, lam):
    tr=T[(T.date>=train_start)&(T.date<=train_end)&T.placed.notna()]
    models={}
    for fr in ['Y','O']:
        t=tr[tr.frame==fr]
        models[fr]=fit_ridge(t[FE].to_numpy(float), t.placed.to_numpy(float), lam)
    out=[]
    for rc in races:
        idx=[tkey.get((rc['rid'],int(u)),-1) for u in rc['u']]
        if min(idx)<0:
            out.append(None); continue
        fr=T.frame.values[idx[0]]
        s=apply(models[fr], T.iloc[idx][FE].to_numpy(float))
        out.append(zrace(s))
    return out, {fr: models[fr][2].tolist() for fr in models}

race_rows=[]; sel=[]; grid=[]; horse=[]
coef_rows=[]
for scheme, wins in SCHEMES.items():
    for th in TEST:
        start_short, train_halves = wins[th]
        end=half_end(train_halves[-1])
        prior_mask=np.isin(race_half, train_halves)
        te=race_half==th
        for variant, start in [('short', start_short), ('ext2019', '2019-01-01')]:
            best_st=None; best_bl=None
            for lam in LAMS:
                ms,coefs=model_scores(start, end, lam)
                for fr,c in coefs.items():
                    coef_rows.append(dict(scheme=scheme, test_half=th, variant=variant, lam=lam, frame=fr, coef=str([round(x,4) for x in c]), features='intercept+'+','.join(FE)))
                # standalone
                h,p,z,bx=evaluate([m if m is not None else base_scores[k] for k,m in enumerate(ms)])
                rec=(int(h[prior_mask].sum()), float(p[prior_mask].sum()), -int(z[prior_mask].sum()))
                grid.append(dict(scheme=scheme,test_half=th,variant=variant,mode='standalone',lam=lam,blend=np.nan,train_hits=rec[0],train_pay=rec[1],train_zero=-rec[2]))
                if best_st is None or rec>best_st[0]: best_st=(rec,lam)
                for k in np.where(te)[0]:
                    race_rows.append(dict(cand='EXT_'+variant+'_standalone', scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'], layer=race_layer[k],
                        hit=h[k], pay=p[k], zero=z[k], box=bx[k], base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=np.nan))
                for bl in BLEND:
                    if bl==0:
                        h2,p2,z2,bx2=bh,bp,bz,bbox
                    else:
                        sc=[ZB[k]+bl*ms[k] if ms[k] is not None else base_scores[k] for k in range(NR)]
                        h2,p2,z2,bx2=evaluate(sc)
                    rec=(int(h2[prior_mask].sum()), float(p2[prior_mask].sum()), -int(z2[prior_mask].sum()), -bl)
                    grid.append(dict(scheme=scheme,test_half=th,variant=variant,mode='blend',lam=lam,blend=bl,train_hits=rec[0],train_pay=rec[1],train_zero=-rec[2]))
                    if best_bl is None or rec>best_bl[0]: best_bl=(rec,lam,bl,ms)
                    for k in np.where(te)[0]:
                        race_rows.append(dict(cand='EXT_'+variant+'_blend_fixed', scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'], layer=race_layer[k],
                            hit=h2[k], pay=p2[k], zero=z2[k], box=bx2[k], base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=bl))
            # selected standalone
            lam=best_st[1]
            ms,_=model_scores(start, end, lam)
            h,p,z,bx=evaluate([m if m is not None else base_scores[k] for k,m in enumerate(ms)])
            sel.append(dict(scheme=scheme,test_half=th,variant=variant,mode='standalone',lam=lam,blend=np.nan,train='+'.join(train_halves),train_start=start))
            for k in np.where(te)[0]:
                race_rows.append(dict(cand='EXT_'+variant+'_standalone_sel', scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'], layer=race_layer[k],
                    hit=h[k], pay=p[k], zero=z[k], box=bx[k], base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=np.nan))
            _,lam,bl,ms=best_bl
            sc=[ZB[k]+bl*ms[k] if (ms[k] is not None and bl>0) else (base_scores[k] if bl==0 else base_scores[k]) for k in range(NR)]
            if bl==0:
                h,p,z,bx=bh,bp,bz,bbox
            else:
                h,p,z,bx=evaluate(sc)
            sel.append(dict(scheme=scheme,test_half=th,variant=variant,mode='blend',lam=lam,blend=bl,train='+'.join(train_halves),train_start=start))
            for k in np.where(te)[0]:
                race_rows.append(dict(cand='EXT_'+variant+'_blend_sel', scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'], layer=race_layer[k],
                    hit=h[k], pay=p[k], zero=z[k], box=bx[k], base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=bl))
                for j,u in enumerate(races[k]['u']):
                    horse.append(dict(scheme=scheme,test_half=th,variant=variant,rid=races[k]['rid'],umaban=int(u),base_score=base_scores[k][j],
                                      model_z=(ms[k][j] if ms[k] is not None else np.nan), blend=bl, new_score=sc[k][j]))
            log(scheme, th, variant, 'standalone lam', best_st[1], 'blend lam', lam, 'blend', bl)

pd.DataFrame(race_rows).to_csv(OUT+'extension_race_level_forward.csv.gz', index=False)
pd.DataFrame(sel).to_csv(OUT+'extension_selections.csv', index=False)
pd.DataFrame(grid).to_csv(OUT+'extension_train_grid.csv', index=False)
pd.DataFrame(horse).to_csv(OUT+'extension_horse_scores_forward.csv.gz', index=False)
pd.DataFrame(coef_rows).to_csv(OUT+'extension_coefficients.csv', index=False)
log('done')
