#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階9(c) 評価: s9_cache2 のスコアで BOX（v4e と同じ決め方: ≥4歳平場は class_up 雨補正＋PL最尤BOX、全頭4歳以上の重賞は v4e の graded ロジットと等重み、他は上位3頭・メムロ強制）を作り、
テスト年ごとに 的中・的中率・回収率（600円/R）・上位3レース除き回収率・0頭絡み を層別・水分帯別に出す。出力: s9_results.csv, s9_race_level.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/stageD_evaluate_v4e.py',encoding='utf-8').read()
a=src.split('# ---- BOX ----')[0]; a='\n'.join(l for l in a.split('\n') if 'raise SystemExit' not in l)
b=src.split('# ---- BOX ----')[1].split('CFG=')[0]
G={'__file__':f'{OUT}/stageD_evaluate_v4e.py','__name__':'s9lib'}; exec(compile(a,'d_defs','exec'),G); exec(compile(b,'d_box','exec'),G)
RR=G['RR']; grp=G['grp']; GX=G['GX']; WF=G['WF']; z=G['z']; plbox=G['plbox']; topbox=G['topbox']; pays=G['pays']; band=G['band']
C=pd.read_pickle(f'{OUT}/C_horse_scores_v5e.pkl'); mem=C.mem.values.astype(bool); lowj=C.lowj.values.astype(bool); yl=(C.layer.values=='≤3歳')
IDX=C.groupby('rid').indices
def rebuild(raw,hs):
    s0=np.maximum(raw,0.001)-np.where(mem,0.0,0.05*np.nan_to_num(hs)); sc=s0.copy()
    for rid,ix in C[yl].groupby('rid').indices.items():
        ii=np.where(yl)[0][ix]; s=s0[ii]
        if np.isfinite(s).all(): sc[ii]=s-np.where(lowj[ii]&~mem[ii],0.05*float(np.std(s)),0.0)
    return sc
cache={}
def run(nm):
    if nm not in cache:
        if nm=='v4e': cache[nm]=C.score.values.astype(float)
        else:
            d=np.load(f'{OUT}/s9_cache2/{nm}.npz',allow_pickle=True); sc=np.where(yl,rebuild(d['raw'],d['hs']),d['so']); cache[nm]=sc
    return cache[nm]
def scores(ynm,onm): return np.where(yl,run(ynm),run(onm))
KEY={(r,int(u)):i for i,(r,u) in enumerate(zip(C.rid,C.umaban))}
def evaluate(vec,lo,hi,tag):
    out=[]
    for rid,g in grp.items():
        D=RR.date[rid]
        if not (lo<=D<=hi) or rid not in pays or len(g)<3: continue
        s=np.array([vec[KEY[(rid,int(u))]] for u in g.umaban.values],float)
        if not np.isfinite(s).all(): out.append(dict(rid=rid,miss=1)); continue
        L=RR.layer[rid]; u=g.umaban.values; mm=g.mem.values.astype(bool); mi=int(np.where(mm)[0][0]) if mm.any() else None
        if L=='≥4歳平場':
            m=RR.pre_moist[rid]; w=0.5 if m>=2.5 else (0.25 if m>=1.8 else 0.0); s=s-0.605*w*z(g.class_up.values); bi=tuple(sorted(plbox(s,mi)))
        else:
            if rid in GX and WF.get(rid) is not None: s=0.5*z(s)+0.5*z(WF[rid])
            bi=topbox(u,s,mi)
        bb=frozenset(int(u[k]) for k in bi); ps_=pays[rid]; hp=[y for cc,y in ps_ if cc==bb]; t3=frozenset().union(*[cc for cc,y in ps_]); dh=len(ps_)>1
        out.append(dict(rid=rid,miss=0,date=D,layer=L,band=band(RR.pre_moist[rid]),hit=int(bool(hp)),pay=float(sum(hp)),zero=int((not hp) and (not dh) and len(bb&t3)==0)))
    X=pd.DataFrame(out); X['tag']=tag; return X
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None,zero=int(x.zero.sum()))
VAR={'S（前年1月2日起点＝v4e型）':('S','S'),'≤3歳だけ2019年から':('L','S'),'≥4歳平場だけ2019年から':('S','L'),'両方2019年から':('L','L')}
res=[]; RL=[]
for yr in [2020,2021,2022,2023]:
    for sch in ['exp','roll']:
        Lr=f'L_{sch}'; Sr=Lr if yr==2020 else f'S_{sch}_{yr}'
        for vn,(yv,ov) in VAR.items():
            X=evaluate(scores(Lr if yv=='L' else Sr, Lr if ov=='L' else Sr),f'{yr}-01-01',f'{yr}-12-31',f'{yr}|{sch}|{vn}')
            miss=int(X.miss.sum()); X=X[X.miss==0]; RL.append(X)
            for sl,m in [('全体',slice(None))]+[(L,X.layer==L) for L in ['≤3歳','≥4歳平場','重賞']]+[('水分帯 '+bd,X.band==bd) for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']]:
                res.append(dict(period=str(yr),scheme={'exp':'拡大型','roll':'移動窓'}[sch],variant=vn,slice=sl,missing_races=miss,**agg(X[m] if sl!='全体' else X)))
        print(yr,sch,'done',flush=True)
# 参考 2024〜2026年（12月21日まで）
for vn,(yn,on) in {'v4e（2022年1月2日起点・拡大）':('v4e','v4e'),'両方2019年から・拡大型':('L_exp','L_exp'),'両方2019年から・移動窓':('L_roll','L_roll'),'≤3歳だけ2019年から・拡大型':('L_exp','v4e'),'≥4歳平場だけ2019年から・拡大型':('v4e','L_exp')}.items():
    X=evaluate(scores(yn,on),'2024-01-01','2026-12-21','ref|'+vn); miss=int(X.miss.sum()); X=X[X.miss==0]; RL.append(X)
    for sl,m in [('全体',None)]+[(L,X.layer==L) for L in ['≤3歳','≥4歳平場','重賞']]+[('水分帯 '+bd,X.band==bd) for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']]:
        res.append(dict(period='2024-2026(参考)',scheme='',variant=vn,slice=sl,missing_races=miss,**agg(X if m is None else X[m])))
R=pd.DataFrame(res); R.to_csv(f'{OUT}/s9_results.csv',index=False,encoding='utf-8-sig')
pd.concat(RL).to_csv(f'{OUT}/s9_race_level.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
print(R[R.slice=='全体'][['period','scheme','variant','races','missing_races','hits','hit_rate','roi','roi_ex_top3','zero']].to_string(index=False))
