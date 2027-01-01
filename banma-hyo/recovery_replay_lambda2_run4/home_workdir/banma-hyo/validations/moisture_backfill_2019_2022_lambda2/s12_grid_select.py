#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Elo 格子の選択（2020〜2022年のテスト期間だけを使う。2023年以降は読まない）。
選択規則（実行前に決めたもの）: 各設定を「L19 の Elo 2列だけ差し替え」で評価し、2020〜2022年通算・全層で
 拡大型と移動窓の両方で「的中が既定（K=24, R0=1500, 戻りなし）以上」かつ「回収率が既定より上」の設定だけを候補にし、
 その中で2つの分割の回収率の平均が最大の設定を選ぶ。候補が無ければ既定のまま。
選んだ設定を frozen_rule_elo.json に保存する（既にあれば止める）。出力: s12_grid.csv, frozen_rule_elo.json"""
import os, json, glob, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
if os.path.exists(f'{OUT}/frozen_rule_elo.json'): raise SystemExit('frozen_rule_elo.json は既にある')
src=open(f'{OUT}/s9_eval.py',encoding='utf-8').read().split('VAR={')[0]
G={'__file__':f'{OUT}/s9_eval.py','__name__':'s12g'}; exec(compile(src,'s9_defs','exec'),G)
evaluate=G['evaluate']; C=G['C']; yl=G['yl']; base=C.score.values.astype(float)
d=C.date.astype(str).values
# 確認: 既定の格子＝s11 の L19（2021〜2022年）
a=np.load(f'{OUT}/s12_cache/G_elo_K24_R1500_H0_exp.npz')['so']; b=np.load(f'{OUT}/s11_cache/L19.npz')['so']; m=(~yl)&(d>='2021-01-01')&(d<='2022-12-31')
print('既定 vs s11 L19 最大差',np.nanmax(np.abs(a[m]-b[m])))
rows=[]
for f in sorted(glob.glob(f'{OUT}/s12_cache/G_elo_*_exp.npz')):
    cfg=os.path.basename(f)[2:-8]
    r=dict(cfg=cfg)
    for sch in ['exp','roll']:
        so=np.load(f'{OUT}/s12_cache/G_{cfg}_{sch}.npz')['so']
        X=evaluate(np.where(yl,base,so),'2020-01-01','2022-12-31',cfg); X=X[X.miss==0]
        pp=np.sort(X.pay.values)[::-1]
        r[f'{sch}_hits']=int(X.hit.sum()); r[f'{sch}_roi']=round(X.pay.sum()/len(X)/6,2); r[f'{sch}_ex3']=round((X.pay.sum()-pp[:3].sum())/(len(X)-3)/6,2); r[f'{sch}_zero']=int(X.zero.sum()); r[f'{sch}_races']=len(X)
        a4=X[X.layer=='≥4歳平場']; r[f'{sch}_age4_hits']=int(a4.hit.sum()); r[f'{sch}_age4_roi']=round(a4.pay.sum()/len(a4)/6,2)
    rows.append(r)
T=pd.DataFrame(rows); T.to_csv(f'{OUT}/s12_grid.csv',index=False,encoding='utf-8-sig')
D=T[T.cfg=='elo_K24_R1500_H0'].iloc[0]
T['eligible']=(T.exp_hits>=D.exp_hits)&(T.roll_hits>=D.roll_hits)&(T.exp_roi>D.exp_roi)&(T.roll_roi>D.roll_roi)&(T.cfg!=D.cfg)
T['mean_roi']=(T.exp_roi+T.roll_roi)/2
E=T[T.eligible].sort_values('mean_roi',ascending=False)
chosen=E.iloc[0].cfg if len(E) else D.cfg
pd.set_option('display.width',250); print(T.sort_values('mean_roi',ascending=False)[['cfg','exp_hits','exp_roi','exp_ex3','exp_zero','roll_hits','roll_roi','roll_ex3','roll_zero','exp_age4_hits','exp_age4_roi','eligible']].to_string(index=False))
c=T[T.cfg==chosen].iloc[0]
K,R0,H=[int(x[1:]) for x in chosen.replace('elo_','').split('_')]
json.dump(dict(chosen=chosen,K=K,R0=R0,half_life_days=H,decided_at='2027年1月1日（日本時間）',
  selection_period='2020年1月1日〜2022年12月31日（テスト年2020・2021・2022年。2023年以降は未使用）',
  rule='L19 の Elo 2列だけ差し替え。2020〜2022年通算・全層で、拡大型と移動窓の両方で的中が既定以上かつ回収率が既定より上の設定のうち、2分割の回収率平均が最大のもの。候補なしなら既定。',
  default=dict(cfg=D.cfg,exp_hits=int(D.exp_hits),exp_roi=float(D.exp_roi),roll_hits=int(D.roll_hits),roll_roi=float(D.roll_roi)),
  chosen_scores=dict(exp_hits=int(c.exp_hits),exp_roi=float(c.exp_roi),roll_hits=int(c.roll_hits),roll_roi=float(c.roll_roi)),
  eligible_count=int(T.eligible.sum()),
  judged_in_2023=['L19＋調整Elo','P＋調整Elo＋log_starts2019','P＋Elo2019＋log_starts2019（(1) 既定Elo）','v4e相当＋Elo2019＋log_starts2019'],
  baselines=['P 前年起点','L19 2019年起点','v4e相当','P＋Elo2019（前回）','v4e相当＋Elo2019（前回）'],
  grid=dict(K=[12,24,36,48],R0=[1500,1450,1400],half_life_days=[0,365,730])),open(f'{OUT}/frozen_rule_elo.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('chosen',chosen,'eligible',int(T.eligible.sum()))
