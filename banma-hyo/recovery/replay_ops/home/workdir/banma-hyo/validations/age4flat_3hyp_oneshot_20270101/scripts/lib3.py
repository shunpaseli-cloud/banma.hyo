# -*- coding: utf-8 -*-
"""3仮説の共通部品。前回 lib_a4（読み取りのみ）の races・ZB・BASE・H2M・決済をそのまま使う。"""
import sys, os, json, hashlib
import numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101')
import lib_a4 as L
from lib_a4 import races, NR, ZB, BASE, A4, dates, year, band, layer, BC, settle, outcome_box, metr, h2m_delta
OUT='/home/workdir/banma-hyo/validations/age4flat_3hyp_oneshot_20270101'
OLD=L.FEATS
S_FEATS=['s_diff1','s_vs_avg3','s_trend3','s_upstreak','s_per_prevbw','s_over_top3max']
P_FEATS=['p_class_drop','p_class_gap','p_fin_std5','p_best_fp5','p_sc_best_margin','p_sc_top3rate']
A_FEATS=['a_'+f for f in OLD]
F=pd.read_pickle(OUT+'/features_3hyp_v2.pkl')
_fm={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
def zmat(M):
    Zm=np.zeros_like(M)
    for j in range(M.shape[1]):
        col=M[:,j]; ok=np.isfinite(col)
        if ok.sum()>=2 and np.nanstd(col[ok])>1e-12: Zm[ok,j]=(col[ok]-col[ok].mean())/col[ok].std()
    return Zm
def zvec(s): s=np.asarray(s,float); sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
def rank47(zb):
    o=np.argsort(-zb,kind='stable'); r=np.empty(len(zb),int); r[o]=np.arange(1,len(zb)+1); return ((r>=4)&(r<=7)).astype(float)
def feats_for(rid,us,cols):
    A=F[cols].values
    return np.array([A[_fm[(rid,int(u))]] if (rid,int(u)) in _fm else np.full(len(cols),np.nan) for u in us],float)
# 2023〜2026年（評価の本体）の特徴行列
XO=L.X   # 前回の14特徴（H1用）
XS=[None]*NR; XP=[None]*NR
for k,rc in enumerate(races):
    if not A4[k]: continue
    XS[k]=zmat(feats_for(rc['rid'],rc['u'],S_FEATS))
    XP[k]=zmat(feats_for(rc['rid'],rc['u'],P_FEATS))*rank47(ZB[k])[:,None]
def pl_data(idx, getX, zbget, finget):
    R=[]
    for k in idx:
        f=finget(k); order=[j for j in np.argsort(f) if np.isfinite(f[j])][:3]
        if len(order)<3 or not np.all(np.isfinite(f[order])) or len(set(f[order]))<3: continue
        R.append((zbget(k), getX(k), order))
    M=max(len(r[0]) for r in R); n=len(R); p=R[0][1].shape[1]
    Zb=np.zeros((n,M)); Xa=np.zeros((n,M,p)); mask=np.zeros((n,M),bool); W=np.zeros((n,3),int)
    for i,(zb,x,o) in enumerate(R):
        m=len(zb); Zb[i,:m]=zb; Xa[i,:m]=x; mask[i,:m]=True; W[i]=o
    return Zb,Xa,mask,W
def pld(idx,getX): return pl_data(idx,getX,lambda k:ZB[k],lambda k:races[k]['finish'])
def ll_util(D_U):
    """D_U: list of (U, order)。top3 PL の平均対数尤度"""
    tot=0.0
    for U,o in D_U:
        rem=np.ones(len(U),bool)
        for w in o:
            Ur=U[rem]; mx=Ur.max(); tot+=U[w]-(np.log(np.exp(Ur-mx).sum())+mx); rem[w]=False
    return tot/len(D_U)
def top3order(f):
    order=[j for j in np.argsort(f) if np.isfinite(f[j])][:3]
    return order if len(order)==3 and np.all(np.isfinite(f[order])) and len(set(f[order]))==3 else None
def delta_lin(Xk, th, part, lam=1.0):
    a=max(th[0],0.1); d=(Xk@th[1:])/a
    if part=='plus': d=np.maximum(d,0)
    elif part=='minus': d=np.minimum(d,0)
    return lam*d
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
