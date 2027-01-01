#!/usr/bin/env python3
import os, json, itertools, random, pickle
import numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
V='/home/workdir/banma-hyo/validations'; MB=f'{V}/moisture_backfill_2019_2022_lambda2'; HERE=f'{V}/loop_redo_protocol_20270101/real_run_prep'
T=pd.read_pickle(f'{HERE}/horse_features_loop_redo_v4e.pkl').reset_index(drop=True)
F=pd.read_pickle(f'{MB}/B_feat_v5mb.pkl').reset_index(drop=True)
assert (F.rid.values==T.rid.values).all() and (F.umaban.values==T.umaban.values).all()
E5=pd.read_pickle(f'{MB}/C_horse_scores_v5e.pkl')
pos={(r,int(u)):i for i,(r,u) in enumerate(zip(E5.rid,E5.umaban))}
j=np.array([pos.get((r,int(u)),-1) for r,u in zip(F.rid,F.umaban)])
SO=np.where(j>=0,E5.score_o.values.astype(float)[np.maximum(j,0)],np.nan)
T['lowj']=F.lowj.values.astype(bool); T['hs']=np.minimum(F.horse_win_streak.fillna(0).values,3.0)
T['yr']=T.date.str[:4].astype(int)
def load(nm,key):
    z=np.load(f'{OUT}/{nm}.npz',allow_pickle=True); assert (z['rid']==F.rid.values.astype(str)).all(); return z[key].astype(float)
LE={k:load(f'le3_{k}','raw') for k in ['none','sqrt','cap']}
O4={k:load(f'o4_{k}','score_o') for k in ['none','sqrt','cap']}
MEMa=T.mem.values.astype(bool); HSa=T.hs.values; LOWJa=T.lowj.values; LAYa=T.layer.values; BS=T.score.values.astype(float)
def le3_score(raw):
    s0=np.maximum(raw,0.001)-np.where(MEMa,0.0,0.05*HSa); sc=s0.copy()
    for rid,idx in T[LAYa=='≤3歳'].groupby('rid').groups.items():
        idx=np.asarray(idx); s=s0[idx]
        if np.isfinite(s).all(): sc[idx]=s-np.where(LOWJa[idx]&~MEMa[idx],0.05*float(np.std(s)),0.0)
    return sc
ev_rows=(T.yr.values>=2021)
def build(le_kind,o_kind):
    s=BS.copy()
    if le_kind:
        nl=le3_score(LE[le_kind]); m=(LAYa=='≤3歳')&ev_rows&np.isfinite(nl); s[m]=nl[m]
    if o_kind:
        m=(LAYa=='≥4歳平場')&ev_rows&np.isfinite(O4[o_kind])&np.isfinite(SO)
        s[m]=O4[o_kind][m]+(BS[m]-SO[m])
    return s
# 再現チェック
chk={}
nl=le3_score(LE['none']); m=(LAYa=='≤3歳')&ev_rows&np.isfinite(BS)
chk['le3_none_vs_v4e_maxdiff']=float(np.nanmax(np.abs(nl[m]-BS[m]))); chk['le3_nan']=int((~np.isfinite(nl[m])).sum())
m=(LAYa=='≥4歳平場')&ev_rows&np.isfinite(BS)
chk['o4_none_vs_v4e_maxdiff']=float(np.nanmax(np.abs(O4['none'][m]-SO[m]))); chk['o4_nan']=int((~np.isfinite(O4['none'][m])).sum())
CFG={'C0_対照_重みなし再計算':('none','none'),'A_sqrt_≤3歳のみ':('sqrt',None),'A_cap_≤3歳のみ':('cap',None),
     'B_sqrt_≥4歳平場のみ':(None,'sqrt'),'B_cap_≥4歳平場のみ':(None,'cap'),'AB_sqrt_両方':('sqrt','sqrt'),'AB_cap_両方':('cap','cap')}
SC={k:build(*v) for k,v in CFG.items()}
# ---- レース順
RL=pd.read_csv(f'{MB}/d4e/D3_race_level.csv'); RL=RL[RL.date<='2026-12-21'].copy()
RL['band']=RL.band_prerace.map({'乾<1.8':'乾<1.8%','雨1.8-2.9':'雨1.8〜2.9%','重≥3.0':'重≥3.0%'}).fillna('不明')
RL['year']=RL.date.str[:4].astype(int)
races=RL.rid.tolist(); ridx={r:i for i,r in enumerate(races)}
keep=T.rid.isin(ridx).values; T=T[keep].copy(); SC={k:v[keep] for k,v in SC.items()}
T['k']=T.rid.map(ridx); o=np.argsort(T.k.values,kind='mergesort'); T=T.iloc[o].reset_index(drop=True); SC={k:v[o] for k,v in SC.items()}
sizes=T.groupby('k',sort=True).size().values; starts=np.r_[0,np.cumsum(sizes)[:-1]]
SL=[(starts[i],starts[i]+sizes[i]) for i in range(len(races))]
U=T.umaban.values.astype(int); MEM=T.mem.values.astype(bool); BASE_S=T.score.values.astype(float)
RLAYER=RL.layer.values; RBAND=RL.band.values; RYEAR=RL.year.values; RDATE=RL.date.values
P=pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/A_payouts.pkl')
pays={r:[(frozenset(int(x) for x in c),float(y)) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
PAYS=[pays.get(r,[]) for r in races]
TOP3=[frozenset().union(*[c for c,y in p]) if p else frozenset() for p in PAYS]; DH=[len(p)>1 for p in PAYS]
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
        if not np.isfinite(s).all(): s=BASE_S[a:b]
        bi=tuple(sorted(plbox(s,MI[i]))) if RLAYER[i]=='≥4歳平場' else topbox(u,s,MI[i])
        out.append(frozenset(int(u[k]) for k in bi))
    return out
def settle(boxlist):
    n=len(races); hit=np.zeros(n); pay=np.zeros(n); zero=np.zeros(n)
    for i,bx in enumerate(boxlist):
        if bx is None: continue
        b=set(bx); hp=[y for c,y in PAYS[i] if c==b]
        hit[i]=int(bool(hp)); pay[i]=sum(hp); zero[i]=int((not hp) and (not DH[i]) and len(b&TOP3[i])==0)
    return dict(hit=hit,pay=pay,zero=zero,box=boxlist)
BASE=settle(boxes_from(BASE_S)); ok=(BASE['hit']==RL.hit.values)&np.isclose(BASE['pay'],RL.pay.values)
chk['v4e_box_repro']=f"{int(ok[VALID].sum())}/{int(VALID.sum())}"
RES={k:settle(boxes_from(v)) for k,v in SC.items()}
YEARS=list(range(2021,2027)); EVM=VALID&np.isin(RYEAR,YEARS)
chk['C0_box_same_as_v4e']=f"{sum(1 for i in np.where(EVM)[0] if RES['C0_対照_重みなし再計算']['box'][i]==BASE['box'][i])}/{int(EVM.sum())}"
EXA=dict(hit=np.array([E.hit.get(r,np.nan) for r in races],float),pay=np.array([E.pay.get(r,np.nan) for r in races],float),zero=np.array([E.zero.get(r,np.nan) for r in races],float))
HAS_EX=np.isfinite(EXA['hit'])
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
ALLM={'v4e相当':BASE,**RES}
for nm,A in ALLM.items():
    for per,ys in [('2021-2023',[2021,2022,2023]),('2024-2026',[2024,2025,2026]),('2021-2026',YEARS)]:
        m=VALID&np.isin(RYEAR,ys); add(nm,A,'period',per,m)
        for L in ['≤3歳','≥4歳平場','重賞']: add(nm,A,'layer:'+per,L,m&(RLAYER==L))
        for bd in ['乾<1.8%','雨1.8〜2.9%','重≥3.0%']: add(nm,A,'band:'+per,bd,m&(RBAND==bd))
    for y in YEARS: add(nm,A,'year',str(y),VALID&(RYEAR==y))
for nm,A in list(ALLM.items())+[('既存H_prev_all3',EXA)]:
    for per,ys in [('2023',[2023]),('2024',[2024]),('2025',[2025]),('2026',[2026]),('2024-2026',[2024,2025,2026])]:
        add(nm,A,'exist_cmp',per,VALID&HAS_EX&np.isin(RYEAR,ys))
df=pd.DataFrame(rows); df.to_csv(f'{OUT}/summary_all.csv',index=False)
bt=[]
for nm in RES:
    for per,ys in [('2021-2023',[2021,2022,2023]),('2024-2026',[2024,2025,2026])]:
        m=VALID&np.isin(RYEAR,ys); h,r=boot(m,RES[nm],BASE); bt.append(dict(method=nm,vs='v4e相当',period=per,d_hits_ci=h,d_roi_ci=r))
        m2=m&HAS_EX; h,r=boot(m2,RES[nm],EXA); bt.append(dict(method=nm,vs='既存',period=per+'(既存あり)',d_hits_ci=h,d_roi_ci=r))
pd.DataFrame(bt).to_csv(f'{OUT}/bootstrap_ci.csv',index=False)
chk['box_changed_vs_v4e']={k:int(sum(1 for i in np.where(EVM)[0] if RES[k]['box'][i]!=BASE['box'][i])) for k in RES}
json.dump(chk,open(f'{OUT}/checks.json','w'),ensure_ascii=False,indent=1)
pickle.dump(dict(RES=RES,BASE=BASE,races=races),open(f'{OUT}/_results.pkl','wb'))
print(json.dumps(chk,ensure_ascii=False))
