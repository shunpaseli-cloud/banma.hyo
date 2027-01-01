#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frozen_rule_elo.json を固定したあとの評価（2023年の判定1回・2024〜2026年は参考）。2020〜2022年は選択期間の値として並べる。
≤3歳は v4e のまま。出力: s12_results.csv, s12_race_level.csv"""
import os, json, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
FR=json.load(open(f'{OUT}/frozen_rule_elo.json',encoding='utf-8')); ch=FR['chosen']
src=open(f'{OUT}/s9_eval.py',encoding='utf-8').read().split('VAR={')[0]
G={'__file__':f'{OUT}/s9_eval.py','__name__':'s12e'}; exec(compile(src,'s9_defs','exec'),G)
evaluate=G['evaluate']; C=G['C']; yl=G['yl']; RR=G['RR']; base=C.score.values.astype(float); d=C.date.astype(str).values
def ld(p): return np.load(f'{OUT}/{p}.npz')['so']
def put(v,s,lo,hi):
    m=(d>=lo)&(d<=hi)&np.isfinite(s); v[m]=s[m]
def comp(parts):
    v=np.full(len(C),np.nan)
    for p,lo,hi in parts: put(v,ld(p),lo,hi)
    return v
VERS={}
for sch,R,g in [('拡大型','', 'exp'),('移動窓','R','roll')]:
    g20=f's12_cache/G_elo_K24_R1500_H0_{g}'; gch=f's12_cache/G_{ch}_{g}'
    yrs=lambda pre,cache: [(f'{cache}/{pre}{R}_{y}',f'{y}-01-01',f'{y}-12-31') for y in range(2021,2027)]
    VERS[(sch,'P 前年起点')]=comp([(g20,'2020-01-01','2020-12-31')]+yrs('P','s11_cache'))
    VERS[(sch,'P＋Elo2019（前回）')]=comp([(g20,'2020-01-01','2020-12-31')]+yrs('PE','s11_cache'))
    VERS[(sch,'P＋Elo2019＋log_starts2019')]=comp([(g20,'2020-01-01','2020-12-31')]+yrs('PEL','s12_cache'))
    VERS[(sch,'L19 2019年起点')]=comp([(g20,'2020-01-01','2022-12-31'),(f's11_cache/L19{R}','2023-01-01','2026-12-31')])
    VERS[(sch,'v4e相当')]=comp([(g20,'2020-01-01','2022-12-31'),(f's11_cache/A22{R}','2023-01-01','2026-12-31')])
    VERS[(sch,'v4e相当＋Elo2019（前回）')]=comp([(g20,'2020-01-01','2022-12-31'),(f's11_cache/A22E{R}','2023-01-01','2026-12-31')])
    VERS[(sch,'v4e相当＋Elo2019＋log_starts2019')]=comp([(g20,'2020-01-01','2022-12-31'),(f's12_cache/A22EL{R}','2023-01-01','2026-12-31')])
    if ch!='elo_K24_R1500_H0': VERS[(sch,'L19＋調整Elo')]=comp([(gch,'2020-01-01','2022-12-31')])  # 2023年以降の調整版はこの後に作る
# 確認: P と v4e相当 の 2021〜2022年、v4e相当 2023年以降は s11 と同じ
RL=[]
for (sch,vn),v in VERS.items():
    X=evaluate(np.where(yl,base,v),'2020-01-01','2026-12-21',f'{sch}|{vn}'); miss=int(X.miss.sum()); X=X[X.miss==0]; X['scheme']=sch; X['version']=vn; X['missing']=miss; RL.append(X)
RL=pd.concat(RL); RL['year']=RL.date.str[:4]
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); F['date']=F.rid.map(RR.date).astype(str); F['first']=F.key.map(F.groupby('key').date.min())
RL['old_bin']=pd.cut(RL.rid.map((F['first']<'2022-01-01').groupby(F.rid).mean()),[-0.01,0.4,0.7,1.0],labels=['<40%','40〜70%','≥70%']).astype(str)
RL.to_csv(f'{OUT}/s12_race_level.csv',index=False,encoding='utf-8-sig')
def agg(x):
    n=len(x)
    if n==0: return dict(races=0)
    pp=np.sort(x.pay.values)[::-1]
    return dict(races=n,hits=int(x.hit.sum()),hit_rate=round(x.hit.mean()*100,2),roi=round(x.pay.sum()/(n*600)*100,2),roi_ex_top3=round((x.pay.sum()-pp[:3].sum())/((n-3)*600)*100,2) if n>3 else None,zero=int(x.zero.sum()))
PER={'2020-2022（選択期間）':('2020','2022'),'2023（判定）':('2023','2023'),'2024-2026（参考）':('2024','2026'),**{y:(y,y) for y in ['2020','2021','2022','2024','2025','2026']}}
res=[]
for (sch,vn),g0 in RL.groupby(['scheme','version'],sort=False):
    for pn,(a,b) in PER.items():
        g=g0[(g0.year>=a)&(g0.year<=b)]
        res.append(dict(scheme=sch,version=vn,period=pn,slice='全体',missing=int(g0.missing.iloc[0]),**agg(g)))
        for Ly in ['≤3歳','≥4歳平場','重賞']: res.append(dict(scheme=sch,version=vn,period=pn,slice=Ly,**agg(g[g.layer==Ly])))
        if len(pn)>4:
            for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: res.append(dict(scheme=sch,version=vn,period=pn,slice='水分帯 '+bd,**agg(g[g.band==bd])))
            for bd in ['<40%','40〜70%','≥70%']:
                h=g[(g.layer=='≥4歳平場')&(g.old_bin==bd)]
                if len(h): res.append(dict(scheme=sch,version=vn,period=pn,slice='≥4歳平場 履歴馬'+bd,**agg(h)))
Rs=pd.DataFrame(res); Rs.to_csv(f'{OUT}/s12_results.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
x=Rs[Rs.period.isin(['2020-2022（選択期間）','2023（判定）','2024-2026（参考）'])&Rs.slice.isin(['全体','≥4歳平場'])]
print(x[['scheme','version','period','slice','hits','hit_rate','roi','roi_ex_top3','zero']].to_string(index=False))
