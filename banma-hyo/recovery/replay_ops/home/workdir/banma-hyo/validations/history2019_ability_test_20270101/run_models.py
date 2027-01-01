
#!/usr/bin/env python3
"""2019〜2021年走歴・能力検査の効果検証。本番 H_prev_all3 のスコアを基準に、層ごとの線形（Ridge）補正を前向きに当てる。
入力は読み取り専用。出力はこのフォルダのみ。
"""
import sys, json, time, itertools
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
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
R=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
F=pd.read_pickle(OUT+'features_history_ability.pkl')
fk={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}

# ---------- race arrays ----------
NR=len(races)
base_scores=[]
for rc in races:
    s=np.array([key[(rc['rid'],int(u))] for u in rc['u']], float)
    base_scores.append(s)
def zrace(s):
    sd=s.std()
    return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
ZB=[zrace(s) for s in base_scores]

rows=[]  # horse rows aligned
for k,rc in enumerate(races):
    for j,u in enumerate(rc['u']):
        rows.append((k,j,fk[(rc['rid'],int(u))]))
rows=np.array(rows)
FR=F.iloc[rows[:,2]].reset_index(drop=True)
FR['k']=rows[:,0]; FR['j']=rows[:,1]
FR['layer_race']=[races[k]['layer'] for k in rows[:,0]]
FR['half']=[R.loc[races[k]['rid'],'half'] for k in rows[:,0]]
FR['zb']=np.concatenate([ZB[k][ [j] for j in rows[rows[:,0]==k,1] ] for k in range(NR)]) if False else [ZB[k][j] for k,j in zip(rows[:,0],rows[:,1])]
FR['placed']=(FR.finish<=3).astype(float)
FR.loc[FR.finish.isna(),'placed']=0.0
FR['half']=FR.half.astype(str)
log('rows', len(FR), FR.half.value_counts().to_dict())

# ---------- feature transforms ----------
def rz(col):
    s=FR[col].astype(float)
    g=s.groupby(FR.rid)
    mu=g.transform('mean'); sd=g.transform('std')
    z=(s-mu)/sd
    z=z.where(sd>1e-12, 0.0)
    return z  # nan where missing

FEATSETS={
 'H1_生涯通算': ['life_starts','life_top3_rate','life_win_rate'],
 'H2_2019_2021走歴': ['h19_starts','h19_top3_rate','h19_best_time'],
 'H3_初出走': ['debut_age','days_since_debut','debut_month','debut_known'],
 'H4_年齢別過去成績': ['as_age2_top3_rate','as_age3_top3_rate','as_age4p_top3_rate','as_sameage_top3_rate','as_age2_starts','as_age3_starts'],
 'A_能力検査': ['ab_has','ab_attempts','ab_passes','ab_passed','ab_best_time','ab_best_adj','ab_best_pct','ab_first_pass_days','ab_first_attempt_days','ab_pass_to_debut','ab_stops'],
}
FEATSETS['H_全部']=FEATSETS['H1_生涯通算']+FEATSETS['H2_2019_2021走歴']+FEATSETS['H3_初出走']+FEATSETS['H4_年齢別過去成績']
FEATSETS['HA_走歴と能力検査']=FEATSETS['H_全部']+FEATSETS['A_能力検査']

Z={}
M={}
for name,cols in FEATSETS.items():
    for c in cols:
        if c not in Z:
            Z[c]=rz(c).to_numpy(float)
            M[c]=np.isnan(Z[c]).astype(float)
# design per set: race-z features (missing->0) + missing indicators (only if missing exists)
def design(cols):
    X=[]; names=[]
    for c in cols:
        X.append(np.nan_to_num(Z[c])); names.append(c)
        if M[c].sum()>0:
            X.append(M[c]); names.append(c+'_miss')
    return np.column_stack(X), names

# ---------- ridge ----------
def fit_ridge(X,y,lam):
    mu=X.mean(0); sd=X.std(0)+1e-9
    Xs=(X-mu)/sd
    Xa=np.column_stack([np.ones(len(Xs)),Xs])
    A=Xa.T@Xa; A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    b=np.linalg.solve(A, Xa.T@(y-y.mean()))
    return mu,sd,b
def pred(m,X):
    mu,sd,b=m
    return b[0]+((X-mu)/sd)@b[1:]

HALVES=['2023前半','2023後半','2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
TEST=HALVES[2:]
SCHEMES={
 'expanding': {th: HALVES[:HALVES.index(th)] for th in TEST},
 'rolling_1y': {th: HALVES[HALVES.index(th)-2:HALVES.index(th)] for th in TEST},
}
LAMS=[1.0,10.0,100.0]
SCALES=[0.0,0.1,0.25,0.5,1.0]
LAYERS=['≤3歳','≥4歳平場','重賞']

race_half=np.array([R.loc[rc['rid'],'half'] for rc in races])
race_layer=np.array([rc['layer'] for rc in races])

def evaluate(scores_by_race):
    hit=np.zeros(NR,int); pay=np.zeros(NR); zero=np.zeros(NR,int); box=['']*NR
    for k,rc in enumerate(races):
        bidx=BC.box_idx(rc, scores_by_race[k])
        b,h,p,cat=BC.outcome(rc,bidx)
        hit[k]=h; pay[k]=p; zero[k]=int(cat=='0頭絡み'); box[k]='-'.join(map(str,sorted(b)))
    return hit,pay,zero,box

bh,bp,bz,bbox=evaluate(base_scores)
log('baseline', bh.sum(), round(bp.sum()/NR/6,2), bz.sum())
assert bh.sum()==456 and bz.sum()==691

# row -> race mapping for assembling scores
row_k=FR.k.to_numpy(); row_j=FR.j.to_numpy()

def assemble(delta):
    out=[ZB[k].copy() for k in range(NR)]
    for i in range(len(delta)):
        out[row_k[i]][row_j[i]] += delta[i]
    return out

results_race=[]   # race-level outcomes for selected variants
sel_rows=[]
coef_rows=[]
grid_rows=[]
horse_scores_out=[]

layer_arr=FR.layer_race.to_numpy()
half_arr=FR.half.to_numpy()
placed=FR.placed.to_numpy()
zb=np.array(FR.zb, float)

CANDS=[]
for fs in FEATSETS:
    CANDS.append((fs, 'all'))
    if fs in ('A_能力検査','HA_走歴と能力検査','H_全部'):
        CANDS.append((fs, 'le3only'))

cache={}  # (fs, scheme, th, lam, layergroup) -> delta per row (raw correction, race-z units)
def fit_corrections(fs, train_halves, lam):
    cols=FEATSETS[fs]
    X,names=design(cols)
    deltas=np.zeros(len(FR))
    coefs={}
    for L in LAYERS:
        tr=(layer_arr==L)&np.isin(half_arr, train_halves)
        if L=='重賞' and tr.sum()<300:
            tr=np.isin(layer_arr,['≥4歳平場','重賞'])&np.isin(half_arr, train_halves)
        # include production score as control so correction is residual
        Xl=np.column_stack([zb, X])
        m=fit_ridge(Xl[tr], placed[tr], lam)
        tgt=layer_arr==L
        full=pred(m, Xl[tgt])
        only=pred(m, np.column_stack([zb[tgt], np.zeros((tgt.sum(), X.shape[1]))]))
        deltas[tgt]=full-only
        mu,sd,b=m
        coefs[L]=dict(zip(['zb']+names, (b[1:]/sd).tolist()))
    return deltas, coefs

for fs,scope in CANDS:
    for scheme, wins in SCHEMES.items():
        for th in TEST:
            train=wins[th]
            # selection: evaluate on training halves themselves (prior data only)
            best=None
            evals={}
            for lam in LAMS:
                ck=(fs, tuple(train), lam)
                if ck not in cache:
                    cache[ck]=fit_corrections(fs, train, lam)
                deltas,_=cache[ck]
                if scope=='le3only':
                    deltas=np.where(layer_arr=='≤3歳', deltas, 0.0)
                # normalize delta scale: sd of delta within training rows
                trm=np.isin(half_arr, train)
                sd=np.std(deltas[trm])+1e-12
                for sc in SCALES:
                    if sc==0 and lam!=LAMS[0]:
                        continue
                    d=deltas/sd*sc
                    h,p,z,bx=evaluate(assemble(d))
                    m=np.isin(race_half, train)
                    rec=(int(h[m].sum()), float(p[m].sum()), -int(z[m].sum()), -sc)
                    grid_rows.append(dict(cand=fs, scope=scope, scheme=scheme, test_half=th, lam=lam, scale=sc,
                                          train_races=int(m.sum()), train_hits=int(h[m].sum()), train_pay=float(p[m].sum()), train_zero=int(z[m].sum())))
                    evals[(lam,sc)]=(h,p,z,bx,d)
                    if best is None or rec>best[0]:
                        best=(rec, lam, sc)
            _, lam, sc = best
            h,p,z,bx,d=evals[(lam,sc)]
            sel_rows.append(dict(cand=fs, scope=scope, scheme=scheme, test_half=th, train='+'.join(train), lam=lam, scale=sc))
            _, coefs = cache[(fs, tuple(train), lam)] if sc>0 else (None, {L:{} for L in LAYERS})
            for L,cd in coefs.items():
                for f,v in cd.items():
                    coef_rows.append(dict(cand=fs, scope=scope, scheme=scheme, test_half=th, lam=lam, scale=sc, layer=L, feature=f, coef_per_sd=v))
            te=race_half==th
            for k in np.where(te)[0]:
                results_race.append(dict(cand=fs, scope=scope, scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'],
                                         layer=race_layer[k], hit=h[k], pay=p[k], zero=z[k], box=bx[k],
                                         base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=sc))
            # horse-level scores for test half
            sc_r=assemble(d)
            for i in np.where(np.isin(half_arr,[th]))[0]:
                k=row_k[i]
                horse_scores_out.append(dict(cand=fs, scope=scope, scheme=scheme, test_half=th, rid=races[k]['rid'], umaban=int(races[k]['u'][row_j[i]]),
                                             base_score=base_scores[k][row_j[i]], base_z=zb[i], delta=d[i], new_score=sc_r[k][row_j[i]]))
            # one-sided parts for the selected model (fixed selection, split delta into positive / negative parts)
            for part in ('plus','minus'):
                dd=np.where(d>0, d, 0.0) if part=='plus' else np.where(d<0, d, 0.0)
                h2,p2,z2,bx2=evaluate(assemble(dd))
                for k in np.where(te)[0]:
                    results_race.append(dict(cand=fs+'|'+part, scope=scope, scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'],
                                             layer=race_layer[k], hit=h2[k], pay=p2[k], zero=z2[k], box=bx2[k],
                                             base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=sc))
            log(fs, scope, scheme, th, 'lam', lam, 'scale', sc)
    # also store fixed-scale grid outcomes on test halves for post-hoc salvage (all lam/scale combos), race level
    for scheme, wins in SCHEMES.items():
        for th in TEST:
            train=wins[th]
            for lam in LAMS:
                deltas,_=cache[(fs, tuple(train), lam)]
                if scope=='le3only':
                    deltas=np.where(layer_arr=='≤3歳', deltas, 0.0)
                trm=np.isin(half_arr, train)
                sd=np.std(deltas[trm])+1e-12
                for sc in SCALES:
                    if sc==0: continue
                    h,p,z,bx=evaluate(assemble(deltas/sd*sc))
                    te=race_half==th
                    for k in np.where(te)[0]:
                        results_race.append(dict(cand=fs+'|fixed', scope=scope, scheme=scheme, test_half=th, rid=races[k]['rid'], date=races[k]['date'],
                                                 layer=race_layer[k], hit=h[k], pay=p[k], zero=z[k], box=bx[k],
                                                 base_hit=bh[k], base_pay=bp[k], base_zero=bz[k], base_box=bbox[k], lam=lam, scale=sc))

RR=pd.DataFrame(results_race)
RR.to_csv(OUT+'race_level_forward.csv.gz', index=False)
pd.DataFrame(sel_rows).to_csv(OUT+'selections.csv', index=False)
pd.DataFrame(coef_rows).to_csv(OUT+'coefficients.csv', index=False)
pd.DataFrame(grid_rows).to_csv(OUT+'train_grid.csv', index=False)
pd.DataFrame(horse_scores_out).to_csv(OUT+'horse_scores_forward_selected.csv.gz', index=False)
pd.DataFrame(dict(rid=[rc['rid'] for rc in races], date=[rc['date'] for rc in races], layer=race_layer, half=race_half,
                  base_hit=bh, base_pay=bp, base_zero=bz, base_box=bbox)).to_csv(OUT+'baseline_race_level.csv', index=False)
log('done')
