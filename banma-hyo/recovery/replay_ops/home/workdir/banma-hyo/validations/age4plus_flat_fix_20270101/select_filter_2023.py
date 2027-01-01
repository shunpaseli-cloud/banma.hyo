#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≥4歳平場で買うレースを絞る案：閾値を2023年の≥4歳平場だけで決め frozen_rule_filter.json に固定する。
2024年以降の成績は見ない。入力は読み取り専用。既存ファイルがあれば停止する。"""
import os, json, itertools, datetime, sys
import numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/feature29_importance_20261227')
import baseline_check as BC
V='/home/workdir/banma-hyo/validations'; OUT=V+'/age4plus_flat_fix_20270101'
for f in ['frozen_rule_filter.json','selection_grid_filter_2023.csv']:
    if os.path.exists(f'{OUT}/{f}'): raise SystemExit('exists '+f)

R=pd.read_csv(f'{OUT}/analysis_race_table.csv',encoding='utf-8-sig')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
assert (R.rid.values==B.rid.values).all()
R['hit']=B.hit.values; R['pay']=B.pay.values; R['zero']=B.zero.values
# 自信度: モデル順位3位と4位のスコア差 / レース内sd（4頭目試算の g34_rel と同じ定義）
races=BC.load_races(); assert [rc['rid'] for rc in races]==list(R.rid)
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
g34={}
for rc in races:
    s=np.array([key[(rc['rid'],int(u))] for u in rc['u']],float); sd=s.std()
    o=sorted(range(len(s)), key=lambda j:(-s[j], rc['u'][j]))
    g34[rc['rid']]=(s[o[2]]-s[o[3]])/sd if len(s)>=4 and sd>1e-12 else np.nan
R['g34']=R.rid.map(g34)
F4=pd.read_csv(f'{V}/fourth_horse_addon_20270101/race_base_outcomes.csv')
print('g34 corr with saved g34_rel', np.corrcoef(R.g34.fillna(0), F4.set_index('rid').loc[R.rid,'g34_rel'].fillna(0))[0,1].round(4))

def cgrp(k):
    if not isinstance(k,str): return '不明'
    c=k[0]
    return {'Ａ':'A','Ｂ':'B','Ｃ':'C','オ':'オープン'}.get(c, '表記なし')
R['cgrp']=R.klass.map(cgrp)

A4=(R.layer=='≥4歳平場').values
Y23=(R.date<='2023-12-31').values
M23=A4&Y23

def buy_mask(rule):
    """rule: dict cond->param. ≥4歳平場以外は常に買う。戻り値: 買う=True"""
    m=np.ones(len(R),bool)
    if 'FIELD' in rule:
        m &= ~(A4 & (R.field.values>=rule['FIELD']['skip_if_field_ge']))
    if 'SLED' in rule:
        m &= ~(A4 & (R.sled_spread.values>rule['SLED']['skip_if_spread_gt']))
    if 'CLASS' in rule:
        m &= ~(A4 & R.cgrp.isin(rule['CLASS']['skip_classes']).values)
    if 'MOIST' in rule:
        m &= ~(A4 & ~R.band_prerace.isin(rule['MOIST']['buy_bands']).values)
    if 'CONF' in rule:
        g=R.g34.values
        m &= ~(A4 & ~(g>=rule['CONF']['buy_if_g34_ge']))  # 欠損は見送り
    return m

def metr(hit,pay,zero,buy,mask):
    idx=np.where(mask)[0]
    b=buy[idx]
    st=np.where(b,600.0,0.0); p=np.where(b,pay[idx],0.0); h=np.where(b,hit[idx],0)
    z=np.where(b,zero[idx],0)
    n=len(idx); nb=int(b.sum()); S=st.sum(); P=p.sum()
    o=np.argsort(-p)[:3]
    return dict(races=n, bought=nb, hits=int(h.sum()), stake=int(S), payout=int(P), roi=round(P/S*100,2) if S else None,
                zero=int(z.sum()), roi_ex_top3=round((P-p[o].sum())/(S-st[o].sum())*100,2) if nb>3 else None)

hit=R.hit.values; pay=R.pay.values.astype(float); zero=R.zero.values
base23=metr(hit,pay,zero,np.ones(len(R),bool),M23)
print('baseline 2023 ≥4歳平場', base23)
MIN_BUY=int(np.ceil(base23['races']*0.30))
print('min bought', MIN_BUY)

G={
 'FIELD':[{'skip_if_field_ge':k} for k in [8,9,10]],
 'SLED':[{'skip_if_spread_gt':k} for k in [20,25,30,35]],
 'CLASS':[{'skip_classes':list(c)} for r in [1,2] for c in itertools.combinations(['A','B','C','オープン','表記なし'],r)],
 'MOIST':[{'buy_bands':list(c)} for c in [('乾<1.8',),('雨1.8-2.9',),('重≥3.0',),('乾<1.8','雨1.8-2.9'),('雨1.8-2.9','重≥3.0'),('乾<1.8','重≥3.0')]],
 'CONF':[{'buy_if_g34_ge':round(float(np.nanquantile(R.g34.values[M23],q)),5),'q':q} for q in [0.1,0.2,0.3,0.4,0.5]],
}
rows=[]
def ev(name,rule):
    m=metr(hit,pay,zero,buy_mask(rule),M23)
    rows.append(dict(rule=name,spec=json.dumps(rule,ensure_ascii=False,sort_keys=True),**m))
    return m
ev('基準',{})
single={}
for c,grid in G.items():
    best=None
    for p in grid:
        m=ev(c,{c:p})
        if m['bought']<MIN_BUY: continue
        k=(m['roi'],m['hits'],m['roi_ex_top3'] or -1)
        if best is None or k>best[0]: best=(k,p,m)
    single[c]=best
    print(c,best[1],best[2])
combos={}
names=list(G)
for r in [2,3]:
    for cs in itertools.combinations(names,r):
        rule={c:single[c][1] for c in cs}
        nm='+'.join(cs); combos[nm]=(rule,ev(nm,rule))
# 例示の条件（指示文の例）も記録
examples={'例_9頭以上見送り':{'FIELD':{'skip_if_field_ge':9}},'例_斤量差30kg超見送り':{'SLED':{'skip_if_spread_gt':30}}}
for nm,rule in examples.items(): ev(nm,rule)
for nm,(rule,m) in combos.items(): print(nm,m)
for nm,rule in examples.items(): print(nm, metr(hit,pay,zero,buy_mask(rule),M23))

# 2023年の≥4歳平場で基準の回収率を上回るもののうち最良（単独・組合せ）を「主ルール」とする。上回るものが無ければ基準（絞らない）
cands=[(c,{c:single[c][1]},single[c][2]) for c in single]+[(nm,rule,m) for nm,(rule,m) in combos.items()]
elig=[c for c in cands if c[2]['bought']>=MIN_BUY and c[2]['roi']>base23['roi']]
elig.sort(key=lambda c:(c[2]['roi'],c[2]['hits']),reverse=True)
primary=elig[0] if elig else ('基準',{},base23)
print('PRIMARY',primary[0],primary[2])

pd.DataFrame(rows).to_csv(f'{OUT}/selection_grid_filter_2023.csv',index=False,encoding='utf-8-sig')
frozen=dict(
 created_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M JST'),
 selection_period='2023-01-02〜2023-12-31 の≥4歳平場',
 criterion=f'2023年≥4歳平場の回収率（見送りは賭け金0円）最大。購入レース数が2023年≥4歳平場の30%（{MIN_BUY}R）未満の設定は除外。同点は的中数、次に上位3除外回収率',
 baseline_2023_age4flat=base23,
 definitions=dict(
   FIELD='出走頭数（race_dataset 由来の field）が閾値以上なら≥4歳平場を見送る',
   SLED='レース内の発走前ソリ重量（斤量）の最大−最小が閾値超なら見送る。data_dig_lambda2 b_runner_prerace_attrs v2 の pre_sled_kg',
   CLASS='レース条件のクラス表記を A/B/C/オープン/表記なし にまとめ、指定クラスを見送る',
   MOIST='発走前水分帯（band_prerace）が指定帯以外なら見送る。不明は見送り',
   CONF='モデル順位3位と4位のスコア差÷レース内sd（g34）が閾値以上のときだけ買う。閾値は2023年≥4歳平場の分位点',
   skip='見送りは賭け金0円・払戻0円。0頭絡みは購入したレースだけで数える',
   combo='各要素は単独で2023年に選ばれた設定のまま組み合わせ、すべて満たすレースだけ買う'),
 components={c:dict(params=single[c][1],metrics_2023=single[c][2]) for c in single},
 combinations={nm:dict(rule=rule,metrics_2023=m) for nm,(rule,m) in combos.items()},
 examples={nm:dict(rule=rule,metrics_2023=metr(hit,pay,zero,buy_mask(rule),M23)) for nm,rule in examples.items()},
 primary=dict(name=primary[0],rule=primary[1],metrics_2023=primary[2]),
 h2m=dict(note='H2M は前回 frozen_rule.json の設定（lam1.0・強さ0.5・減点のみ・≥4歳平場のみ）。併用は H2M のBOXに primary の絞り込みを重ねる。絞り込み条件は発走前情報だけで決まり、BOXには依存しない'))
with open(f'{OUT}/frozen_rule_filter.json','x',encoding='utf-8') as f: json.dump(frozen,f,ensure_ascii=False,indent=1,default=float)
print('saved')
