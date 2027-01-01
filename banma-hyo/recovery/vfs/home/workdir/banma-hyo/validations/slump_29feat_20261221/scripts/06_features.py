#!/usr/bin/env python3
"""29-feature shift analysis: correlation with finish, flown vs surging horses, weight x feature contribution push."""
import json, numpy as np, pandas as pd
from scipy import stats
B='/home/workdir/banma-hyo/validations/slump_29feat_20261221/'
D='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
LAY={'Y':'≤3歳','O_normal':'≥4歳平場','O_graded':'重賞'}
def jp(d):
    y,m,dd=str(d).split('-'); return f'{int(m)}月{int(dd)}日'
MR=json.load(open(D+'learned_model_rain.json')); MN=json.load(open(D+'learned_model.json'))
feat=MR['features']; assert len(feat)==29
Rain=MR['final']['finish']; Norm=MN['final']['finish']
rl=pd.read_csv(B+'work/race_level_env.csv').sort_values('rid').reset_index(drop=True)
def P(d):
    if d<='2026-10-31': return 'P0'
    if d<='2026-11-15': return 'P1'
    if d<='2026-12-19': return 'P2'
    return 'P3'
rl['per']=rl.date.map(P)
rlx=rl.set_index('rid')
# model used for base 29-feature score: rain if model-selection moisture >= 1.8 else normal
def moist_sel(r):
    if pd.notna(r.moist_used): return r.moist_used
    if pd.notna(r.yhat): return r.yhat
    return r.est
rl['msel']=[moist_sel(r) for _,r in rl.iterrows()]
rl['base_model']=np.where(rl.msel>=1.8,'rain','normal')
print(pd.crosstab(rl.per, rl.base_model))
BM=rl.set_index('rid').base_model.to_dict()

def prep(v):
    h=pd.read_csv(B+f'work/horse_{v}_with_finish.csv')
    h=h.merge(rl[['rid','per','msel','base_model']],on='rid',how='left',suffixes=('','_r'))
    # within-race z
    for f in feat:
        g=h.groupby('rid')[f]; sd=g.transform('std'); mu=g.transform('mean')
        h['z_'+f]=np.where(sd>0,(h[f]-mu)/sd,0.0); h.loc[h[f].isna(),'z_'+f]=0.0
    # model-standardised contribution
    for f in feat:
        j=feat.index(f)
        def c(row):
            m=Rain if row.base_model=='rain' else Norm
            val=m['mu'][j] if pd.isna(row[f]) else row[f]
            return m['b'][j+1]*(val-m['mu'][j])/max(m['sd'][j],1e-9)
        h['c_'+f]=h.apply(c,axis=1)
    h['nf']=-h.finish
    return h
H={v:prep(v) for v in ['full','aspred']}

def race_rho(h):
    out=[]
    for rid,g in h.groupby('rid'):
        row={'rid':rid}
        for f in feat:
            row[f]=stats.spearmanr(g[f],g.nf)[0] if g[f].nunique()>1 and g.finish.nunique()>1 else np.nan
        out.append(row)
    c=pd.DataFrame(out).merge(rl[['rid','date','layer','per']],on='rid')
    return c
C={v:race_rho(H[v]) for v in H}

def box_of(r,series):
    b=r.box_pub if (series=='act' and isinstance(r.box_pub,str)) else r.box_repro
    return set(int(x) for x in str(b).split('-'))
def axis(h,series):
    res=[]
    for rid,g in h.groupby('rid'):
        r=rlx.loc[rid]
        hit=r.hit_act if series=='act' else r.hit_repro
        box=box_of(r,series)
        gg=g.copy(); gg['top3']=gg.finish<=3
        flown=gg[gg.no.isin(box)&~gg.top3]; surg=gg[~gg.no.isin(box)&gg.top3]
        row={'rid':rid,'date':r.date,'layer':r.layer,'per':r.per,'series':series,'hit':int(hit),'flown':'-'.join(map(str,sorted(flown.no))),'surging':'-'.join(map(str,sorted(surg.no))),
             'n_box_in_top3':int(gg[gg.no.isin(box)].top3.sum()),'box':'-'.join(map(str,sorted(box)))}
        for f in feat:
            if len(flown) and len(surg):
                row['dz_'+f]=surg['z_'+f].mean()-flown['z_'+f].mean()   # surging minus flown (within-race z)
                row['dc_'+f]=flown['c_'+f].mean()-surg['c_'+f].mean()   # contribution push toward flown (positive = model favoured flown over surging)
            else:
                row['dz_'+f]=np.nan; row['dc_'+f]=np.nan
        res.append(row)
    return pd.DataFrame(res)
A={}
for v in H:
    for s in ['act','repro']:
        A[(v,s)]=axis(H[v],s)
        A[(v,s)].to_csv(B+f'work/axis_{v}_{s}.csv',index=False)
for v in H: C[v].to_csv(B+f'work/race_corr2_{v}.csv',index=False)

EARLY_J=lambda d: d>='2026-10-25'   # jockey_count etc. only populated from cards (Oct 25 onward)
rows=[]
for f in feat:
    j=feat.index(f)
    row={'特徴':f,'雨モデル係数':round(Rain['b'][j+1],4),'通常モデル係数':round(Norm['b'][j+1],4)}
    for v in H:
        c=C[v]
        for p in ['P0','P1','P2','P3']:
            x=c[c.per==p][f].dropna(); row[f'相関_{v}_{p}']=round(x.mean(),3) if len(x) else None
            row[f'相関R数_{v}_{p}']=len(x)
        x0=c[c.per=='P0'][f].dropna(); x2=c[c.per=='P2'][f].dropna(); xnd=c[(c.date>='2026-11-16')][f].dropna()
        row[f'相関変化_10月→11月16日〜12月19日_{v}']=round(x2.mean()-x0.mean(),3) if len(x0) and len(x2) else None
        row[f'相関_11月16日〜12月21日_{v}']=round(xnd.mean(),3) if len(xnd) else None
        try: row[f'変化p_{v}']=round(stats.mannwhitneyu(x0,x2)[1],3)
        except Exception: row[f'変化p_{v}']=None
        row[f'符号反転_{v}']=bool(len(x0) and len(x2) and np.sign(x0.mean())!=np.sign(x2.mean()) and abs(x0.mean())>=0.03)
        # layer-specific
        for L in ['Y','O_normal']:
            a=c[(c.per=='P0')&(c.layer==L)][f].dropna(); b=c[(c.per=='P2')&(c.layer==L)][f].dropna()
            row[f'相関_{LAY[L]}_10月_{v}']=round(a.mean(),3) if len(a) else None
            row[f'相関_{LAY[L]}_不調期_{v}']=round(b.mean(),3) if len(b) else None
    for v in H:
      for s in ['act']:
        a=A[(v,s)]; am=a[a.hit==0]
        for p,lab in [('P0','10月外れ'),('P1','11月1日〜11月15日外れ'),('P2','不調期外れ')]:
            q=am[am.per==p]
            x=q['dz_'+f].dropna(); y=q['dc_'+f].dropna()
            row[f'激走−飛び_z差_{v}_{lab}']=round(x.mean(),3) if len(x) else None
            row[f'外れ側へ押した寄与(飛び−激走)_{v}_{lab}']=round(y.mean(),4) if len(y) else None
        q=am[am.per=='P2']['dz_'+f].dropna()
        row[f'同方向割合%_{v}_不調期外れ']=round((np.sign(q)==np.sign(q.mean())).mean()*100,1) if len(q) else None
        try:
            qq=am[am.per=='P2']['dz_'+f].dropna()
            row[f'激走−飛び_p_{v}_不調期外れ']=round(stats.wilcoxon(qq)[1],3) if len(qq)>5 and (qq!=0).any() else None
        except Exception: row[f'激走−飛び_p_{v}_不調期外れ']=None
    # distribution shift (raw means)
    for v in H:
        h=H[v]
        m0=h[h.per=='P0'][f].mean(); m2=h[h.per=='P2'][f].mean(); s0=h[h.per=='P0'][f].std()
        row[f'平均値_10月_{v}']=round(m0,3) if pd.notna(m0) else None
        row[f'平均値_不調期_{v}']=round(m2,3) if pd.notna(m2) else None
        row[f'分布シフトSD単位_{v}']=round((m2-m0)/s0,3) if s0 and s0>0 and pd.notna(m2) else None
        row[f'欠損率_10月_{v}']=round(h[h.per=='P0'][f].isna().mean(),3)
        row[f'欠損率_不調期_{v}']=round(h[h.per=='P2'][f].isna().mean(),3)
    rows.append(row)
F=pd.DataFrame(rows)
F.to_csv(B+'feature_29_shift.csv',index=False,encoding='utf-8-sig')
rl[['rid','per','msel','base_model']].to_csv(B+'work/race_base_model.csv',index=False)
