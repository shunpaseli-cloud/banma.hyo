#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Elo 混合版・履歴の長さ特徴量の評価。≤3歳は v4e のまま、O層（≥4歳平場・全頭4歳以上の重賞の基礎）を各版に替えて全層の BOX を v4e と同じ決め方で作る。
分割: 拡大型（学習の始まり固定）／移動窓（直前365日で学習）。テスト年 2021〜2023年、参考 2024〜2026年（12月21日まで）。
出力: s11_results.csv, s11_race_level.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s9_eval.py',encoding='utf-8').read().split('VAR={')[0]
G={'__file__':f'{OUT}/s9_eval.py','__name__':'s11e'}; exec(compile(src,'s9_defs','exec'),G)
evaluate=G['evaluate']; C=G['C']; yl=G['yl']; RR=G['RR']; base=C.score.values.astype(float); d=C.date.astype(str).values
def L(nm): return np.load(f'{OUT}/s11_cache/{nm}.npz')['so']
def comp(pre,R):
    v=np.full(len(C),np.nan)
    for yr in range(2021,2027):
        s=L(f'{pre}{R}_{yr}'); m=np.isfinite(s); v[m]=s[m]
    return v
def v4e(l19,a22):
    v=l19.copy(); m=d>='2023-01-01'; v[m]=a22[m]; return v
# 確認
p10=np.full(len(C),np.nan)
for yr in range(2021,2027):
    s=np.load(f'{OUT}/s10_cache/P_{yr}.npz')['so']; p10[np.isfinite(s)]=s[np.isfinite(s)]
ok=~yl&(d>='2021-01-01')
print('確認 P vs s10',np.nanmax(np.abs(comp('P','')[ok]-p10[ok])),'L19 vs s10',np.nanmax(np.abs(L('L19')[ok]-np.load(f'{OUT}/s10_cache/L19.npz')['so'][ok])),
      'A22 vs O_a22',np.nanmax(np.abs(L('A22')[ok&(d>='2023-01-01')]-np.load(f'{OUT}/s7_cache/O_a22.npz')['score'][ok&(d>='2023-01-01')])))
VERS={}
for R,sch in [('','拡大型'),('R','移動窓')]:
    VERS[(sch,'P 前年起点')]=comp('P',R); VERS[(sch,'P＋Elo2019')]=comp('PE',R); VERS[(sch,'P＋履歴長')]=comp('PH',R); VERS[(sch,'P＋Elo2019＋履歴長')]=comp('PEH',R)
    VERS[(sch,'L19 2019年起点')]=L('L19'+R); VERS[(sch,'L19＋履歴長')]=L('L19H'+R)
    VERS[(sch,'v4e相当')]=v4e(L('L19'+R),L('A22'+R)); VERS[(sch,'v4e相当＋Elo2019')]=v4e(L('L19'+R),L('A22E'+R))
    VERS[(sch,'v4e相当＋履歴長')]=v4e(L('L19H'+R),L('A22H'+R)); VERS[(sch,'v4e相当＋Elo2019＋履歴長')]=v4e(L('L19H'+R),L('A22EH'+R))
RL=[]
for (sch,vn),v in VERS.items():
    X=evaluate(np.where(yl,base,v),'2021-01-01','2026-12-21',f'{sch}|{vn}'); X=X[X.miss==0]; X['scheme']=sch; X['version']=vn; RL.append(X)
RL=pd.concat(RL); RL['year']=RL.date.str[:4]
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); F['date']=F.rid.map(RR.date).astype(str); F['first']=F.key.map(F.groupby('key').date.min())
osh=(F['first']<'2022-01-01').groupby(F.rid).mean(); RL['old_share']=RL.rid.map(osh)
RL['old_bin']=pd.cut(RL.old_share,[-0.01,0.4,0.7,1.0],labels=['<40%','40〜70%','≥70%']).astype(str)
RL.to_csv(f'{OUT}/s11_race_level.csv',index=False,encoding='utf-8-sig')
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None,zero=int(x.zero.sum()))
PER={'2021-2023':('2021','2023'),'2024-2026(参考)':('2024','2026'),**{y:(y,y) for y in ['2021','2022','2023','2024','2025','2026']}}
res=[]
for (sch,vn),g0 in RL.groupby(['scheme','version'],sort=False):
    for pn,(a,b) in PER.items():
        g=g0[(g0.year>=a)&(g0.year<=b)]
        res.append(dict(scheme=sch,version=vn,period=pn,slice='全体',**agg(g)))
        for Ly in ['≤3歳','≥4歳平場','重賞']: res.append(dict(scheme=sch,version=vn,period=pn,slice=Ly,**agg(g[g.layer==Ly])))
        if len(pn)>4:
            for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: res.append(dict(scheme=sch,version=vn,period=pn,slice='水分帯 '+bd,**agg(g[g.band==bd])))
            for bd in ['<40%','40〜70%','≥70%']:
                h=g[(g.layer=='≥4歳平場')&(g.old_bin==bd)]
                if len(h): res.append(dict(scheme=sch,version=vn,period=pn,slice='≥4歳平場 履歴馬'+bd,**agg(h)))
Rs=pd.DataFrame(res); Rs.to_csv(f'{OUT}/s11_results.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
x=Rs[Rs.period.isin(['2021-2023','2024-2026(参考)'])&Rs.slice.isin(['全体','≥4歳平場','重賞'])]
print(x[['scheme','version','period','slice','hits','roi','roi_ex_top3','zero']].to_string(index=False))
