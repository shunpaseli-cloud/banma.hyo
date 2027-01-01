#!/usr/bin/env python3
"""配当重み学習の検証（preregistered.json に従う）。既存ファイルは読むだけ。出力はこのフォルダの新規ファイル。"""
import os, json, itertools, random, pickle
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
OUT=os.path.dirname(os.path.abspath(__file__))
V='/home/workdir/banma-hyo/validations'; MB=f'{V}/moisture_backfill_2019_2022_lambda2'; HERE=f'{V}/loop_redo_protocol_20270101/real_run_prep'
T=pd.read_pickle(f'{HERE}/horse_features_loop_redo_v4e.pkl').reset_index(drop=True)
F=pd.read_pickle(f'{MB}/B_feat_v5mb.pkl').reset_index(drop=True)
assert (F.rid.values==T.rid.values).all() and (F.umaban.values==T.umaban.values).all()
EXCL={'finish','dnf','placed','best3','est_moist','body_weight','moist_x_body','body_x_sled','w_rel','w_delta_prev','w_minus_best_top3','F_dnf','score_o'}
fcols=[c for c in F.columns if c not in EXCL and c not in ('rid','umaban') and pd.api.types.is_numeric_dtype(F[c])]
tcols=[c for c in ['score','pre_career_1st','pre_career_2nd','pre_career_3rd','pre_career_starts','life_starts','life_top3_rate','h19_starts','h19_top3_rate','h19_best_time','pre_prior_dnf_n','pre_prior_scratch_n','pre_prior_starts','pre_prior_note_ability_recheck_n','pre_prior_note_diagonal_n','pre_breeder_top3_rate_shrunk','pre_owner_top3_rate_shrunk','pre_jockey_prior_top3_rate_shrunk']]
for c in fcols: T['f_'+c]=F[c].astype(float).values
T['lowj']=F.lowj.values.astype(bool); T['hs']=np.minimum(F.horse_win_streak.fillna(0).values,3.0)
FEATS=tcols+['f_'+c for c in fcols]
RL=pd.read_csv(f'{MB}/d4e/D3_race_level.csv'); RL=RL[RL.date<='2026-12-21'].copy()
RL['band']=RL.band_prerace.map({'乾<1.8':'乾<1.8%','雨1.8-2.9':'雨1.8〜2.9%','重≥3.0':'重≥3.0%'}).fillna('不明')
RL['year']=RL.date.str[:4].astype(int)
races=RL.rid.tolist(); ridx={r:i for i,r in enumerate(races)}
T=T[T.rid.isin(ridx)].copy(); T['k']=T.rid.map(ridx); T=T.sort_values(['k']).reset_index(drop=True)
# 元の行順（rid内）は保持: sort_values は安定でないので mergesort
T=T.iloc[np.argsort(T.k.values,kind='mergesort')].reset_index(drop=True)
sizes=T.groupby('k',sort=True).size().values; starts=np.r_[0,np.cumsum(sizes)[:-1]]
SL=[(starts[i],starts[i]+sizes[i]) for i in range(len(races))]
U=T.umaban.values.astype(int); MEM=T.mem.values.astype(bool); BASE_S=T.score.values.astype(float)
RLAYER=RL.layer.values; RBAND=RL.band.values; RYEAR=RL.year.values; RDATE=RL.date.values
HY=RYEAR[T.k.values]; HL=RLAYER[T.k.values]
P=pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/A_payouts.pkl')
pays={r:[(frozenset(int(x) for x in c),float(y)) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
PAYS=[pays.get(r,[]) for r in races]
TOP3=[frozenset().union(*[c for c,y in p]) if p else frozenset() for p in PAYS]
DH=[len(p)>1 for p in PAYS]
RYEN=np.array([max([y for c,y in p]) if p else np.nan for p in PAYS])   # 100円あたり三連単払戻（重みにだけ使う）
E=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv').set_index('rid')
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
VALID=np.array([np.isfinite(BASE_S[a:b]).all() for a,b in SL])
MI=[]
for a,b in SL:
    m=np.where(MEM[a:b])[0]; MI.append(int(m[0]) if len(m) else None)
def boxes_from(scores):
    out=[]
    for i,(a,b) in enumerate(SL):
        if not VALID[i]: out.append(None); continue
        s=scores[a:b]; u=U[a:b]
        bi=tuple(sorted(plbox(s,MI[i]))) if RLAYER[i]=='≥4歳平場' else topbox(u,s,MI[i])
        out.append(frozenset(int(u[k]) for k in bi))
    return out
def settle(boxlist):
    n=len(races); hit=np.zeros(n); pay=np.zeros(n); zero=np.zeros(n)
    for i,bx in enumerate(boxlist):
        if bx is None: continue
        b=set(bx); hp=[y for c,y in PAYS[i] if c==b]
        hit[i]=int(bool(hp)); pay[i]=sum(hp); zero[i]=int((not hp) and (not DH[i]) and len(b&TOP3[i])==0)
    return dict(hit=hit,pay=pay,zero=zero,stake=np.full(n,600.0),box=boxlist)
BASE=settle(boxes_from(BASE_S))
ok=(BASE['hit']==RL.hit.values)&np.isclose(BASE['pay'],RL.pay.values)
print('v4e再現 一致', int(ok[VALID].sum()),'/',int(VALID.sum()))
EXA=dict(hit=np.array([E.hit.get(r,np.nan) for r in races],float),pay=np.array([E.pay.get(r,np.nan) for r in races],float),
         zero=np.array([E.zero.get(r,np.nan) for r in races],float),stake=np.full(len(races),600.0))
HAS_EX=np.isfinite(EXA['hit'])
# ---- 特徴量（レース内z、欠損0）
K=T.k.values
def zr(col):
    s=pd.Series(np.asarray(col,float)); g=s.groupby(K)
    mu=g.transform('mean'); sd=g.transform('std')
    return ((s-mu)/sd).where(sd>1e-12,0.0).fillna(0.0).to_numpy(float)
X=np.column_stack([zr(T[c].values) for c in FEATS])
Y=(T.finish.values<=3).astype(float); Y[~np.isfinite(T.finish.values)]=0
HVALID=VALID[K]
yen_h=RYEN[K]
ZB=zr(np.nan_to_num(BASE_S,nan=0.0))
def pos_w(kind,tr):
    w=np.ones(len(K))
    yy=np.nan_to_num(yen_h,nan=np.nanmedian(RYEN))*1.0
    if kind=='log': v=np.log(np.maximum(yy,100.0))
    else:
        cap=np.nanpercentile(RYEN[np.isin(np.arange(len(races)),np.unique(K[tr]))],99); v=np.sqrt(np.minimum(yy,cap))
    pos=tr&(Y==1); w[pos]=v[pos]/v[pos].mean(); return w
def fit_lr(tr,w):
    m=LogisticRegression(C=0.1,max_iter=1000); m.fit(X[tr],Y[tr],sample_weight=w[tr]); return m
def fit_listwise(tr):
    rk=np.unique(K[tr]); cap=np.nanpercentile(RYEN[rk],99)
    wr=np.sqrt(np.minimum(np.nan_to_num(RYEN,nan=np.nanmedian(RYEN)),cap)); wr=wr/wr[rk].mean()
    idx=np.where(tr)[0]; Xt=X[idx]; Yt=Y[idx]; kt=K[idx]
    bnd=np.r_[0,np.where(np.diff(kt)!=0)[0]+1]; wrow=wr[kt]; nR=len(bnd)
    beta=np.zeros(X.shape[1]); lr=0.5
    for it in range(300):
        s=Xt@beta; mx=np.maximum.reduceat(s,bnd); e=np.exp(s-np.repeat(mx,np.diff(np.r_[bnd,len(s)])))
        den=np.add.reduceat(e,bnd); p=e/np.repeat(den,np.diff(np.r_[bnd,len(s)]))
        ny=np.repeat(np.add.reduceat(Yt,bnd),np.diff(np.r_[bnd,len(s)]))
        g=((wrow*(ny*p-Yt))@Xt)/nR+1e-3*beta
        beta-=lr*g
    return beta

from scipy.optimize import minimize
YEARS=list(range(2021,2027))
def fit_lw(tr):
    rk=np.unique(K[tr]); cap=np.nanpercentile(RYEN[rk],99)
    wr=np.sqrt(np.minimum(np.nan_to_num(RYEN,nan=np.nanmedian(RYEN)),cap)); wr=wr/wr[rk].mean()
    idx=np.where(tr)[0]; Xt=X[idx]; Yt=Y[idx]; kt=K[idx]
    bnd=np.r_[0,np.where(np.diff(kt)!=0)[0]+1]; L=np.diff(np.r_[bnd,len(kt)]); wrow=wr[kt]; nR=len(bnd)
    ny=np.repeat(np.add.reduceat(Yt,bnd),L)
    def f(beta):
        s=Xt@beta; mx=np.maximum.reduceat(s,bnd); e=np.exp(s-np.repeat(mx,L)); den=np.add.reduceat(e,bnd)
        lp=s-np.repeat(mx+np.log(den),L); p=np.exp(lp)
        loss=-(wrow*Yt*lp).sum()/nR+0.5e-3*beta@beta
        g=((wrow*(ny*p-Yt))@Xt)/nR+1e-3*beta
        return loss,g
    r=minimize(f,np.zeros(X.shape[1]),jac=True,method='L-BFGS-B',options=dict(maxiter=300))
    print('lbfgs',r.nit,round(r.fun,4),flush=True); return r.x
S={'M6b_W4_listwise_lbfgs':np.full(len(K),np.nan)}
for y in YEARS:
    tr=HVALID&(HY<y); te=HVALID&(HY==y); b=fit_lw(tr); S['M6b_W4_listwise_lbfgs'][te]=X[te]@b
coefs={2026:dict(zip(FEATS,np.round(b,4).tolist()))}
RES={}
evalmask_r=VALID&np.isin(RYEAR,YEARS)
for nm,sc in S.items():
    sc2=np.where(np.isnan(sc),BASE_S,sc)  # 評価年以外は使わない（マスクで除外）
    bx=boxes_from(sc2); R=settle(bx)
    RES[nm]=R
pickle.dump(dict(RES=RES,BASE=BASE,EXA=EXA,races=races,coefs=coefs,feats=FEATS),open(f'{OUT}/_results_m6b.pkl','wb'))
# ---- 集計
def summ(m,A):
    n=int(m.sum()); pp=np.sort(A['pay'][m])[::-1]; st=600.0*n; h=int(A['hit'][m].sum())
    return dict(races=n,hits=h,roi=round(100*pp.sum()/st,2),roi_ex3=round(100*pp[3:].sum()/st,2),zero=int(A['zero'][m].sum()),avg_hit_pay=round(pp[pp>0].mean(),0) if h else None)
def boot(m,C,B,reps=2000,seed=20270101):
    days={}
    for i in np.where(m)[0]: days.setdefault(RDATE[i],[]).append(i)
    packs=[np.array(v) for v in days.values()]; rng=random.Random(seed); dh=[]; dr=[]
    for _ in range(reps):
        idx=np.concatenate([packs[rng.randrange(len(packs))] for _k in packs])
        dh.append(C['hit'][idx].sum()-B['hit'][idx].sum()); dr.append(100*(C['pay'][idx].sum()-B['pay'][idx].sum())/(600*len(idx)))
    q=lambda a:[round(float(np.percentile(a,2.5)),2),round(float(np.percentile(a,97.5)),2)]
    return q(dh),q(dr)
rows=[]
def add(method,A,grp,key,m):
    if m.sum()==0: return
    d=summ(m,A); d.update(method=method,group=grp,key=key); rows.append(d)
ALLM=dict(S.keys().__iter__().__class__ and {k:RES[k] for k in S}); ALLM={'v4e相当':BASE,**ALLM}
for nm,A in ALLM.items():
    for per,ys in [('2021-2023',[2021,2022,2023]),('2024-2026',[2024,2025,2026]),('2021-2026',YEARS)]:
        m=VALID&np.isin(RYEAR,ys); add(nm,A,'period',per,m)
        for L in ['≤3歳','≥4歳平場','重賞']: add(nm,A,'layer:'+per,L,m&(RLAYER==L))
        for bd in ['乾<1.8%','雨1.8〜2.9%','重≥3.0%','不明']: add(nm,A,'band:'+per,bd,m&(RBAND==bd))
    for y in YEARS: add(nm,A,'year',str(y),VALID&(RYEAR==y))
# 既存との比較（2023年以降、既存があるレースのみ）
for nm,A in list(ALLM.items())+[('既存H_prev_all3',EXA)]:
    for per,ys in [('2023','2023'),('2024-2026',[2024,2025,2026]),('2024',[2024]),('2025',[2025]),('2026',[2026])]:
        ys=[int(ys)] if isinstance(ys,str) else ys
        m=VALID&HAS_EX&np.isin(RYEAR,ys); add(nm,A,'exist_cmp',per,m)
df=pd.DataFrame(rows); df.to_csv(f'{OUT}/summary_m6b.csv',index=False)
bt=[]
for nm in S:
    for per,ys in [('2021-2023',[2021,2022,2023]),('2024-2026',[2024,2025,2026])]:
        m=VALID&np.isin(RYEAR,ys); h,r=boot(m,RES[nm],BASE); bt.append(dict(method=nm,vs='v4e相当',period=per,d_hits_ci=h,d_roi_ci=r))
        m2=m&HAS_EX; h,r=boot(m2,RES[nm],EXA); bt.append(dict(method=nm,vs='既存',period=per+'(既存あり)',d_hits_ci=h,d_roi_ci=r))
pd.DataFrame(bt).to_csv(f'{OUT}/bootstrap_m6b.csv',index=False)
# box変化数
chg={nm:int(sum(1 for i in np.where(evalmask_r)[0] if RES[nm]['box'][i]!=BASE['box'][i])) for nm in S}
json.dump(dict(box_changed_vs_v4e=chg,n_eval_races=int(evalmask_r.sum()),feats=FEATS,coef_M1_2026=coefs[2026]),open(f'{OUT}/meta_m6b.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(chg,ensure_ascii=False))
