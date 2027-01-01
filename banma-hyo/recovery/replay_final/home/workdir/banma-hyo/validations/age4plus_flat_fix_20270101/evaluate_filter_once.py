#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frozen_rule_filter.json を 2024-01-01〜2026-12-21 で一度だけ評価する。出力は eval_filter_run_1/ のみ。"""
import os, json, hashlib, sys
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=V+'/age4plus_flat_fix_20270101'
EV=f'{OUT}/eval_filter_run_1'
if os.path.exists(EV): raise SystemExit('exists '+EV)
sha=hashlib.sha256(open(f'{OUT}/frozen_rule_filter.json','rb').read()).hexdigest()
assert sha==open(f'{OUT}/frozen_rule_filter.sha256').read().split()[0]
FR=json.load(open(f'{OUT}/frozen_rule_filter.json',encoding='utf-8'))
sys.path.insert(0,f'{V}/feature29_importance_20261227')
import baseline_check as BC

R=pd.read_csv(f'{OUT}/analysis_race_table.csv',encoding='utf-8-sig')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
assert (R.rid.values==B.rid.values).all()
R['hit']=B.hit.values; R['pay']=B.pay.values.astype(float); R['zero']=B.zero.values
races=BC.load_races()
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
g34={}
for rc in races:
    s=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); sd=s.std()
    o=sorted(range(len(s)), key=lambda j:(-s[j], rc['u'][j]))
    g34[rc['rid']]=(s[o[2]]-s[o[3]])/sd if len(s)>=4 and sd>1e-12 else np.nan
R['g34']=R.rid.map(g34)
def cgrp(k):
    if not isinstance(k,str): return '不明'
    return {'Ａ':'A','Ｂ':'B','Ｃ':'C','オ':'オープン'}.get(k[0],'表記なし')
R['cgrp']=R.klass.map(cgrp)
A4=(R.layer=='≥4歳平場').values

def buy_mask(rule):
    m=np.ones(len(R),bool)
    if 'FIELD' in rule: m &= ~(A4 & (R.field.values>=rule['FIELD']['skip_if_field_ge']))
    if 'SLED' in rule: m &= ~(A4 & (R.sled_spread.values>rule['SLED']['skip_if_spread_gt']))
    if 'CLASS' in rule: m &= ~(A4 & R.cgrp.isin(rule['CLASS']['skip_classes']).values)
    if 'MOIST' in rule: m &= ~(A4 & ~R.band_prerace.isin(rule['MOIST']['buy_bands']).values)
    if 'CONF' in rule:
        g=R.g34.values; m &= ~(A4 & ~(g>=rule['CONF']['buy_if_g34_ge']))
    return m

rules={'基準':None}
for c,v in FR['components'].items(): rules[c]={c:v['params']}
for nm,v in FR['combinations'].items(): rules[nm]=v['rule']
for nm,v in FR['examples'].items(): rules[nm]=v['rule']
primary=FR['primary']

# H2M の前向きレース別結果（前回 eval_run_2）
L=pd.read_csv(f'{OUT}/eval_run_2/race_level_forward.csv.gz')
FW=(R.date>='2024-01-01').values
base_fw=R[FW]
variants={}  # (name, scheme) -> dataframe with hit,pay,zero,stake,bought per race (forward, all layers)
def apply_filter(df, buy):
    d=df.copy()
    d['bought']=buy.astype(int)
    d['stake']=np.where(buy,600.0,0.0)
    d['hit']=np.where(buy,d.hit,0); d['pay']=np.where(buy,d.pay,0.0); d['zero']=np.where(buy,d.zero,0)
    return d
bdf=R.loc[FW,['rid','date','layer','band_prerace']].copy()
bdf['hit']=R.hit.values[FW]; bdf['pay']=R.pay.values[FW]; bdf['zero']=R.zero.values[FW]
for nm,rule in rules.items():
    buy=np.ones(len(R),bool) if rule is None else buy_mask(rule)
    variants[(nm,'both')]=apply_filter(bdf, buy[FW])
for scheme in ['expanding','rolling_1y']:
    h=L[(L.rule=='H2M')&(L.scheme==scheme)].set_index('rid').loc[bdf.rid]
    hd=bdf.copy(); hd['hit']=h.hit.values; hd['pay']=h.pay.values; hd['zero']=h.zero.values
    variants[('H2M',scheme)]=apply_filter(hd, np.ones(len(hd),bool))
    variants[('H2M+'+primary['name'],scheme)]=apply_filter(hd, buy_mask(primary['rule'])[FW])
    # 参考: H2M に各単独フィルタ
    for c in FR['components']:
        variants[('H2M+'+c,scheme)]=apply_filter(hd, buy_mask({c:FR['components'][c]['params']})[FW])

def metr(d):
    n=len(d); nb=int(d.bought.sum()); S=d.stake.sum(); P=d.pay.sum()
    o=np.argsort(-d.pay.values)[:3]
    st=d.stake.values
    return dict(races=n,bought=nb,hits=int(d.hit.sum()),stake=int(S),payout=int(P),roi=round(P/S*100,2) if S else None,
                zero=int(d.zero.sum()),roi_ex_top3=round((P-d.pay.values[o].sum())/(S-st[o].sum())*100,2) if nb>3 else None)
rows=[]; race_rows=[]
for (nm,scheme),d in variants.items():
    d=d.copy(); d['year']=d.date.str[:4]
    slices=[('全体',np.ones(len(d),bool)),('≥4歳平場',(d.layer=='≥4歳平場').values)]
    for y in ['2024','2025','2026']:
        slices.append((f'年{y}',(d.year==y).values)); slices.append((f'≥4歳平場|年{y}',((d.year==y)&(d.layer=='≥4歳平場')).values))
    for b in ['乾<1.8','雨1.8-2.9','重≥3.0']:
        slices.append((f'≥4歳平場|水分|{b}',((d.band_prerace==b)&(d.layer=='≥4歳平場')).values))
    for sn,m in slices:
        rows.append(dict(rule=nm,scheme=scheme,slice=sn,**metr(d[m])))
    dd=d.copy(); dd.insert(0,'scheme',scheme); dd.insert(0,'rule',nm); race_rows.append(dd)
T=pd.DataFrame(rows)
# 基準との差
bk=T[T.rule=='基準'].set_index('slice')
for col in ['hits','roi','zero','roi_ex_top3','bought']:
    T['base_'+col]=T.slice.map(bk[col])
    T['d_'+col]=(T[col]-T['base_'+col]).round(2)
# H2M 併用は H2M 単独との差も
os.makedirs(EV)
T.to_csv(f'{EV}/results_filter_all_slices.csv',index=False,encoding='utf-8-sig')
pd.concat(race_rows).to_csv(f'{EV}/race_level_filter_forward.csv.gz',index=False)
print(T[T.slice.isin(['全体','≥4歳平場'])][['rule','scheme','slice','bought','hits','roi','zero','roi_ex_top3','d_hits','d_roi']].to_string(index=False))
