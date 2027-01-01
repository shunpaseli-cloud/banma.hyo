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

tr=HVALID&(HY<2021); te=HVALID&(HY==2021)
rk=np.unique(K[tr]); cap=np.nanpercentile(RYEN[rk],99)
wr=np.sqrt(np.minimum(np.nan_to_num(RYEN,nan=np.nanmedian(RYEN)),cap)); wr=wr/wr[rk].mean()
idx=np.where(tr)[0]; Xt=X[idx]; Yt=Y[idx]; kt=K[idx]
bnd=np.r_[0,np.where(np.diff(kt)!=0)[0]+1]; L=np.diff(np.r_[bnd,len(kt)]); wrow=wr[kt]; nR=len(bnd)
print('nR',nR,'rows',len(idx),'Ysum per race mean',Yt.sum()/nR)
beta=np.zeros(X.shape[1])
for it in range(301):
    s=Xt@beta; mx=np.maximum.reduceat(s,bnd); e=np.exp(s-np.repeat(mx,L)); den=np.add.reduceat(e,bnd); p=e/np.repeat(den,L)
    ny=np.repeat(np.add.reduceat(Yt,bnd),L)
    loss=-(wrow*Yt*np.log(p+1e-300)).sum()/nR
    g=((wrow*(ny*p-Yt))@Xt)/nR+1e-3*beta
    if it%50==0: print(it,round(loss,4),round(float(np.corrcoef(Xt@beta if it else Xt[:,0],ZB[idx])[0,1]),3), round(float(np.abs(beta).max()),3))
    beta-=0.5*g
st=X[te]@beta; print('corr test with ZB',np.corrcoef(st,ZB[te])[0,1])
print('top feats',sorted(zip(beta,FEATS))[:3],sorted(zip(beta,FEATS))[-3:])
