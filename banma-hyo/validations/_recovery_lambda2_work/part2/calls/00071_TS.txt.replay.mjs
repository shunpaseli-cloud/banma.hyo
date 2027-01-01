"use strict";
(async () => {
    const ev = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""固定ルールの一度きり評価（2024年1月1日〜2026年12月21日）。eval_run_<n>/ に書く（最大2回、2回目はバグ修正時のみ）。
雨帯×slow 固定ルール（rain_slow_4box_fixed_20270101_lambda2/eval_run_1/added_races.csv）との重なりと合算も出す。
合算で候補がぶつかる（同じレースで別の馬）場合: (i) 雨帯slowの馬を優先して4頭BOX、(ii) 両方足して5頭BOX（60点・6,000円）の2通り。同じ馬なら4頭BOX。"""
import json, os, sys, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, pick, apply, metr, OUT, V
rule=json.load(open(f'{OUT}/frozen_rule.json'))['chosen']
n=1
while os.path.exists(f'{OUT}/eval_run_{n}'): n+=1
if n>2: raise SystemExit('評価は最大2回')
D=f'{OUT}/eval_run_{n}'; os.makedirs(D)
B,T,base=load()
TEST=(B.date.values>='2024-01-01')
add=pick(T,rule['max_own_n'],rule['scope'],rule['sire_win_min'],rule['min_sire_n'])
add={r:u for r,u in add.items() if r>='20240101'}
M=apply(B,base,{r:[u] for r,u in add.items()})
RS=pd.read_csv(f'{V}/rain_slow_4box_fixed_20270101_lambda2/eval_run_1/added_races.csv')
rs={v:dict(zip(g.rid,g.add_umaban.astype(int))) for v,g in RS.groupby('ver')}
flag=B.rid.isin(add).values
def slices(extra=None):
    yield '通算','全体',TEST
    for y in ['2024','2025','2026']: yield '年',y,TEST&(B.date.str[:4].values==y)
    for L in ['≤3歳','≥4歳平場','重賞']: yield '層',L,TEST&(B.layer.values==L)
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: yield '水分帯_発走前',bd,TEST&(B.band_pre.values==bd)
    yield '足したレースのみ','全体',flag
    for v in ['hist','orig']:
        ov=B.rid.isin(rs[v]).values
        yield f'雨帯slow({v})と',"重なる",flag&ov
        yield f'雨帯slow({v})と',"重ならない",flag&~ov
rows=[]
def rec(name,MM,fl):
    for kind,s,m in slices():
        x=metr(MM,m); b=metr(base,m)
        rows.append(dict(rule=name,kind=kind,slice=s,added_races=int((fl&m).sum()),**x,base_hits=b['hits'],base_roi=b['roi'],base_roi_ex_top3=b['roi_ex_top3'],base_zero=b['zero'],
            base_stake=b['stake'],base_payout=b['payout'],d_hits=x['hits']-b['hits'],d_roi=round(x['roi']-b['roi'],2) if x['roi'] is not None and b['roi'] is not None else None,
            d_stake=x['stake']-b['stake'],d_payout=x['payout']-b['payout']))
rec('若駒父勝率4頭目',M,flag)
conf=[]
for v in ['hist','orig']:
    R=rs[v]
    rec(f'雨帯slow({v})のみ',apply(B,base,{r:[u] for r,u in R.items()}),B.rid.isin(R).values)
    for mode in ['雨帯slow優先','ぶつかれば5頭BOX']:
        comb={}
        for r in set(add)|set(R):
            a=add.get(r); b=R.get(r)
            if a is not None and b is not None and a!=b:
                conf.append(dict(ver=v,rid=r,young=a,rain=b)) if mode=='雨帯slow優先' else None
                comb[r]=[b] if mode=='雨帯slow優先' else [a,b]
            else: comb[r]=[a if a is not None else b]
        rec(f'合算({v}・{mode})',apply(B,base,comb),B.rid.isin(comb).values)
R0=pd.DataFrame(rows); R0.to_csv(f'{D}/results.csv',index=False,encoding='utf-8-sig')
idx={r:i for i,r in enumerate(B.rid)}
A=pd.DataFrame([dict(rid=r,date=B.date.values[idx[r]],layer=B.layer.values[idx[r]],band_pre=B.band_pre.values[idx[r]],box=B.box.values[idx[r]],add_umaban=u,
    horse=T[(T.rid==r)&(T.umaban==u)].horse.iloc[0],sire=T[(T.rid==r)&(T.umaban==u)].pre_sire.iloc[0],sire_win=float(T[(T.rid==r)&(T.umaban==u)].sire_win.iloc[0]),
    base_hit=int(base[idx[r],0]),base_pay=base[idx[r],1],box4_hit=int(M[idx[r],0]),box4_pay=M[idx[r],1]) for r,u in sorted(add.items())])
A.to_csv(f'{D}/added_races.csv',index=False,encoding='utf-8-sig'); pd.DataFrame(conf).to_csv(f'{D}/conflicts.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',260)
print(R0[R0.rule=='若駒父勝率4頭目'][['kind','slice','added_races','hits','hit_rate','roi','roi_ex_top3','zero','base_hits','base_roi','base_roi_ex_top3','base_zero','d_stake','d_payout']].to_string(index=False))
print(R0[R0.kind=='通算'][['rule','added_races','hits','roi','roi_ex_top3','zero','d_hits','d_roi','d_stake','d_payout']].to_string(index=False))
A['gain']=A.box4_pay-A.base_pay; t=A.sort_values('gain',ascending=False)
print(t.head(5)[['rid','layer','add_umaban','horse','sire','gain']].to_string(index=False)); print('gain total',A.gain.sum(),'excl top3',t.gain.iloc[3:].sum(),'extra stake',len(A)*1800,'conflicts',len(conf))
`;
    await writeFile({ path: O + "/evaluate_frozen.py", contents: ev });
    const r3 = await shell({ command: `cd ${O} && sha256sum -c frozen_rule.sha256 && PYTHONDONTWRITEBYTECODE=1 python3 evaluate_frozen.py 2>&1 | tail -50` });
    console.log(r3.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
