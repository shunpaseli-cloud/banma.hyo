#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""事前登録（preregistered.json）と2023年の選択（selection_2023.json）で固定した3仮説を、2024-01-01〜2026-12-21で1回だけ評価。
あわせて (b) 朝の水分の基準との並記、2019〜2022年（v4e）の補助確認も1回だけ。出力は eval_run_1/（新規のみ）。"""
import os, json, hashlib, itertools
import numpy as np, pandas as pd
from lib3 import *
import lib3
assert sha(OUT+'/preregistered.json')==open(OUT+'/preregistered.sha256').read().split()[0]
assert sha(OUT+'/selection_2023.json')==open(OUT+'/selection_2023.sha256').read().split()[0]
SEL=json.load(open(OUT+'/selection_2023.json'))
EV=OUT+'/eval_run_1'
if os.path.exists(EV): raise SystemExit('exists '+EV)
os.makedirs(EV)
FW=(dates>='2024-01-01'); idxfw=np.where(FW)[0]
def train_idx(scheme, Y):
    if scheme=='expanding': return [k for k in range(NR) if A4[k] and '2023-01-01'<=dates[k]<f'{Y}-01-01']
    return [k for k in range(NR) if A4[k] and year[k]==str(Y-1)]
HX={'H1':(XO,100),'H2':(XS,SEL['H2']['L2']),'H3':(XP,SEL['H3']['L2'])}
LAM={'H1':SEL['H1']['lambda_sel'],'H2':SEL['H2']['lambda_sel'],'H3':SEL['H3']['lambda_sel']}
fits={}; wrows=[]
def get_fit(H,scheme,Y):
    key=(H,scheme,Y)
    if key not in fits:
        XX,l2=HX[H]; th=L.pl_fit(pld(train_idx(scheme,Y),lambda k:XX[k]),l2); fits[key]=th
        names=OLD if H=='H1' else (S_FEATS if H=='H2' else P_FEATS)
        wrows.append(dict(hyp=H,scheme=scheme,eval_year=Y,L2=l2,a=th[0],**dict(zip(names,th[1:]))))
    return fits[key]
# 変種: (名前, 仮説, パーツ, H2Mを足すか, 主案か)
VARS=[('H1主案: H2M+減点のみ','H1','minus',True,True),('H1パーツ: 減点のみ（H2Mなし）','H1','minus',False,False),('H1パーツ: H2Mのみ','H1',None,True,False),('H1参照: 加点のみ','H1','plus',False,False),
      ('H2主案: 斤量 両方','H2','both',False,True),('H2パーツ: 斤量 加点のみ','H2','plus',False,False),('H2パーツ: 斤量 減点のみ','H2','minus',False,False),
      ('H3主案: 4〜7位の型 両方','H3','both',False,True),('H3パーツ: 4〜7位の型 加点のみ','H3','plus',False,False),('H3パーツ: 4〜7位の型 減点のみ','H3','minus',False,False)]
def deltas(H,part,h2,scheme):
    XX,_=HX[H]; dl={}
    for k in idxfw:
        if not A4[k]: continue
        d=np.zeros(len(ZB[k]))
        if part is not None: d=d+delta_lin(XX[k],get_fit(H,scheme,int(year[k])),part,LAM[H])
        if h2: d=d+h2m_delta(k,scheme)
        dl[k]=d
    return dl
def run(dl):
    res={}
    for k in idxfw:
        d=dl.get(k)
        if d is not None and np.any(d!=0):
            box=outcome_box(k,ZB[k]+d); h,p,zz=settle(k,box); res[k]=(box,h,p,600.0,zz)
        else: res[k]=BASE[k]
    return res
slices=[('全体',None),('≤3歳',layer=='≤3歳'),('≥4歳平場',A4),('重賞',layer=='重賞')]
for b in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']: slices+=[(f'水分|{b}',band==b),(f'≥4歳平場|水分|{b}',A4&(band==b))]
for y in ['2024','2025','2026']: slices+=[(f'年{y}',year==y),(f'≥4歳平場|年{y}',A4&(year==y))]
BASEF={k:BASE[k] for k in range(NR)}
# (b) 朝の水分の基準
M=pd.read_csv('/home/workdir/banma-hyo/validations/leak_check_20270101/morning_align_race_level.csv',encoding='utf-8-sig')
M=M[(M.model=='H_prev_all3')&(M.variant=='b')].set_index('rid')
MB={}
for k in idxfw:
    r=M.loc[races[k]['rid']]; MB[k]=(None,int(r.hit),float(r.pay),600.0,int(r.zero))
a4f=[k for k in idxfw if A4[k]]
assert sum(MB[k][1] for k in a4f)==sum(BASE[k][1] for k in a4f) and abs(sum(MB[k][2] for k in a4f)-sum(BASE[k][2] for k in a4f))<1
assert sum(MB[k][1] for k in idxfw)==349
rng=np.random.default_rng(20270101)
days=np.array(sorted(set(dates[idxfw]))); dpos={d:i for i,d in enumerate(days)}
dix=np.array([dpos[dates[k]] for k in idxfw]); ND=len(days)
BSC=np.array([np.bincount(rng.integers(0,ND,ND),minlength=ND) for _ in range(2000)])
def boot(vres,bres,mk):
    vp=np.array([vres[k][2] for k in idxfw]); bp=np.array([bres[k][2] for k in idxfw])
    vh=np.array([vres[k][1] for k in idxfw]); bh=np.array([bres[k][1] for k in idxfw])
    dp=np.bincount(dix[mk],weights=(vp-bp)[mk],minlength=ND); dh=np.bincount(dix[mk],weights=(vh-bh)[mk].astype(float),minlength=ND); nr=np.bincount(dix[mk],minlength=ND).astype(float)
    droi=(BSC@dp)/(BSC@nr*600)*100; dhit=BSC@dh
    return dict(d_roi_lo=round(np.percentile(droi,2.5),2),d_roi_hi=round(np.percentile(droi,97.5),2),d_roi_se=round(droi.std(),2),mde_roi=round(droi.std()*2.8,2),
                d_hits_lo=float(np.percentile(dhit,2.5)),d_hits_hi=float(np.percentile(dhit,97.5)),p_droi_le0=round((droi<=0).mean(),3))
rows=[]; brows=[]; race_rows=[]
def add(nm,H,scheme,res,primary):
    for sn,mask in slices:
        m=metr(res,idxfw,mask); b=metr(BASEF,idxfw,mask)
        rows.append(dict(variant=nm,hyp=H,primary=primary,scheme=scheme,base='H_prev_all3',slice=sn,**m,base_hits=b['hits'],base_roi=b['roi'],base_zero=b['zero'],base_roi_ex_top3=b['roi_ex_top3'],
            d_hits=m['hits']-b['hits'],d_roi=round(m['roi']-b['roi'],2) if m['roi'] is not None else None))
    # (b) 基準: ≤3歳・重賞は (b)、≥4歳平場は変種の結果
    resb={k:(res[k] if A4[k] else MB[k]) for k in idxfw}
    for sn,mask in [('全体',None),('≤3歳',layer=='≤3歳'),('≥4歳平場',A4),('重賞',layer=='重賞')]:
        m=metr(resb,idxfw,mask); b=metr(MB,idxfw,mask)
        rows.append(dict(variant=nm,hyp=H,primary=primary,scheme=scheme,base='朝の水分(b)',slice=sn,**m,base_hits=b['hits'],base_roi=b['roi'],base_zero=b['zero'],base_roi_ex_top3=b['roi_ex_top3'],
            d_hits=m['hits']-b['hits'],d_roi=round(m['roi']-b['roi'],2) if m['roi'] is not None else None))
    for sn,mk in [('全体',np.ones(len(idxfw),bool)),('≥4歳平場',A4[idxfw])]:
        brows.append(dict(variant=nm,hyp=H,scheme=scheme,slice=sn,**boot(res,BASEF,mk)))
    for k in a4f:
        r=res[k]; race_rows.append(dict(variant=nm,scheme=scheme,rid=races[k]['rid'],date=dates[k],band=band[k],box='-'.join(map(str,sorted(r[0]))),hit=r[1],pay=r[2],zero=r[4],
            base_box='-'.join(map(str,sorted(BASE[k][0]))),base_hit=BASE[k][1],base_pay=BASE[k][2]))
add('基準','-','-',BASEF,False)
for nm,H,part,h2,pri in VARS:
    for scheme in ['expanding','rolling_1y']:
        add(nm,H,scheme,run(deltas(H,part,h2,scheme)),pri)
    print(nm,'done',flush=True)
R=pd.DataFrame(rows); R.to_csv(EV+'/results_all_slices.csv',index=False,encoding='utf-8-sig')
pd.DataFrame(brows).to_csv(EV+'/bootstrap_by_meeting_day.csv',index=False,encoding='utf-8-sig')
pd.DataFrame(race_rows).to_csv(EV+'/race_level_age4flat.csv.gz',index=False)
pd.DataFrame(wrows).to_csv(EV+'/fitted_weights.csv',index=False,encoding='utf-8-sig')
# ---------------- 補助確認 2019〜2022年（v4e） ----------------
V='/home/workdir/banma-hyo/validations'
SV=pd.read_csv(V+'/moisture_backfill_2019_2022_lambda2/horse_scores_2019_2026_v4e.csv',encoding='utf-8-sig')
SV=SV[(SV.layer=='≥4歳平場')&(SV.date<'2023-01-01')]
P=pd.read_pickle(V+'/baseline_backfill_2019_2022_lambda2/A_payouts.pkl'); pays={r:[(frozenset(c),y) for c,y in zip(g.combo,g.yen)] for r,g in P.groupby('rid')}
AUXF={'H1':[ 'a_'+f for f in OLD],'H2':S_FEATS,'H3':P_FEATS}
ARaces=[]
for rid,g in SV.groupby('race_id'):
    s=g.score.values.astype(float)
    if len(g)<3 or not np.isfinite(s).all() or rid not in pays: continue
    u=g.umaban.values.astype(int); mem=(g.name.values=='メムロボブサップ'); mi=int(np.where(mem)[0][0]) if mem.any() else None
    zb=zvec(s); ps=pays[rid]; top=frozenset().union(*[c for c,_ in ps]) if ps else frozenset()
    ib=frozenset(int(x) for x in u[g.in_box.values.astype(bool)])
    X={H:zmat(feats_for(rid,u,c)) for H,c in AUXF.items()}; X['H3']=X['H3']*rank47(zb)[:,None]
    ARaces.append(dict(rid=rid,date=g.date.iloc[0],u=u,mi=mi,zb=zb,pays=ps,top=top,dh=len(ps)>1,inbox=ib,X=X))
def aset(rc,box):
    hp=[y for c,y in rc['pays'] if c==box]; return int(bool(hp)),float(sum(hp)),int(len(box&rc['top'])==0 and not rc['dh'])
ABASE=[]
for rc in ARaces:
    b=frozenset(int(rc['u'][j]) for j in BC.plbox(rc['zb'],rc['mi'])); assert b==rc['inbox']; ABASE.append(aset(rc,b))
# 2023年1年分で重み（補助用の特徴定義）
t23=[k for k in range(NR) if A4[k] and year[k]=='2023']
AX23={}
for H,c in AUXF.items():
    for k in t23:
        m=zmat(feats_for(races[k]['rid'],races[k]['u'],c))
        if H=='H3': m=m*rank47(ZB[k])[:,None]
        AX23[(H,k)]=m
AUXW={H:L.pl_fit(pld(t23,lambda k,H=H:AX23[(H,k)]),HX[H][1]) for H in AUXF}
pd.DataFrame([dict(hyp=H,L2=HX[H][1],a=th[0],**dict(zip(AUXF[H],th[1:]))) for H,th in AUXW.items()]).to_csv(EV+'/aux_2019_2022_weights.csv',index=False,encoding='utf-8-sig')
AV=[('H1補助: 減点のみ（H2Mなし、近似14特徴）','H1','minus'),('H1補助: 加点のみ（参照）','H1','plus'),('H2補助: 斤量 両方','H2','both'),('H2補助: 加点のみ','H2','plus'),('H2補助: 減点のみ','H2','minus'),
    ('H3補助: 4〜7位の型 両方','H3','both'),('H3補助: 加点のみ','H3','plus'),('H3補助: 減点のみ','H3','minus')]
ay=np.array([rc['date'][:4] for rc in ARaces]); ad=np.array([rc['date'] for rc in ARaces]); aday=sorted(set(ad)); apos={d:i for i,d in enumerate(aday)}; adix=np.array([apos[d] for d in ad])
ABSC=np.array([np.bincount(rng.integers(0,len(aday),len(aday)),minlength=len(aday)) for _ in range(2000)])
def am(res,mask):
    x=np.array([r for r,m in zip(res,mask) if m],float); n=len(x); pay=x[:,1].sum(); o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),hit_rate=round(x[:,0].mean()*100,2),roi=round(pay/(600*n)*100,2),zero=int(x[:,2].sum()),roi_ex_top3=round((pay-x[o,1].sum())/(600*(n-3))*100,2))
arows=[]
for nm,H,part in [('基準v4e','-',None)]+AV:
    res=[]
    for rc,bs in zip(ARaces,ABASE):
        if part is None: res.append(bs); continue
        d=delta_lin(rc['X'][H],AUXW[H],part,LAM[H])
        if np.any(d!=0): b=frozenset(int(rc['u'][j]) for j in BC.plbox(rc['zb']+d,rc['mi'])); res.append(aset(rc,b))
        else: res.append(bs)
    dp=np.bincount(adix,weights=np.array([r[1]-b[1] for r,b in zip(res,ABASE)]),minlength=len(aday)); nr=np.bincount(adix,minlength=len(aday)).astype(float)
    droi=(ABSC@dp)/(ABSC@nr*600)*100
    for sn,mask in [('≥4歳平場 2019〜2022',np.ones(len(res),bool))]+[(f'≥4歳平場 {y}',ay==y) for y in ['2019','2020','2021','2022']]:
        m=am(res,mask); b=am(ABASE,mask)
        arows.append(dict(variant=nm,hyp=H,slice=sn,**m,base_hits=b['hits'],base_roi=b['roi'],d_hits=m['hits']-b['hits'],d_roi=round(m['roi']-b['roi'],2),
            **(dict(d_roi_lo=round(np.percentile(droi,2.5),2),d_roi_hi=round(np.percentile(droi,97.5),2),mde_roi=round(droi.std()*2.8,2)) if sn.endswith('2022') else {})))
pd.DataFrame(arows).to_csv(EV+'/aux_2019_2022_results.csv',index=False,encoding='utf-8-sig')
# 補助の特徴の近似の出来（2023年以降、前回14特徴との相関。成績は見ない）
F2=lib3.F; OLDF=pd.read_pickle('/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101/_features_age4flat.pkl')
J=OLDF.merge(F2,on=['rid','umaban']); J=J[J.layer=='≥4歳平場']
pd.DataFrame([dict(feature=f,corr=J[[f,'a_'+f]].dropna().corr().iloc[0,1],n=int(J[[f,'a_'+f]].dropna().shape[0])) for f in OLD]).to_csv(EV+'/aux_feature_approx_corr_2023_2026.csv',index=False,encoding='utf-8-sig')
print('AUX base', am(ABASE,np.ones(len(ABASE),bool)))
print('done')
