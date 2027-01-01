#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""条件の固定（2023年12月31日までのデータだけ）。frozen_rule.json が既にあれば書かない。
候補: 走歴上限 {0,1,2} × 候補範囲 {モデル4〜7位, 4位以下全部} × 父の勝率の下限（2023年の該当候補の sire_win 分位: なし/上位50/30/20/10%、絶対値で固定）
      × 父の産駒数（その日より前の出走数）下限 {0,50,200}
基準: 2023年全レースにルールを当てた回収率（払戻合計/賭け金合計）最大、足すレース30R以上。同点は足すレースが多い方。"""
import json, os, sys, datetime, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, pick, apply, metr, OUT
B,T,base=load()
m23=B.date.values<='2023-12-31'; T23=T[T.rid<'20240101']
bm=metr(base,m23); log=[]; best=None
for maxn in [0,1,2]:
    for scope in ['4-7','all']:
        c=T23[(~T23.in_box)&(T23.own_n<=maxn)]
        if scope=='4-7': c=c[c.out_rank<=4]
        for q in [None,0.5,0.3,0.2,0.1]:
            thr=-1.0 if q is None else float(np.quantile(c.sire_win,1-q))
            for minn in [0,50,200]:
                add=pick(T23,maxn,scope,thr,minn); add={r:[u] for r,u in add.items()}
                M=apply(B,base,add); x=metr(M,m23); n=len(add)
                log.append(dict(max_own_n=maxn,scope=scope,q=q,thr=thr,min_sire_n=minn,added=n,**x))
                if n<30: continue
                k=(x['roi'],n)
                if best is None or k>best[0]: best=(k,dict(max_own_n=maxn,scope=scope,sire_win_quantile_top=q,sire_win_min=thr,min_sire_n=minn,added_2023=n,metrics_2023=x,baseline_2023=bm))
pd.DataFrame(log).to_csv(f'{OUT}/selection_grid_2023.csv',index=False,encoding='utf-8-sig')
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),selection_period='2023-01-02〜2023-12-31',
  criterion='2023年全レースの回収率（払戻合計/賭け金合計）最大、足すレース30R以上、同点は足すレースが多い方',
  rule='BOX外（モデル4位以下）で、本人の走歴（2019年以降の出走数）が max_own_n 以下、父の勝率 sire_win ≥ sire_win_min、父の産駒の過去出走数 ≥ min_sire_n の馬のうち、sire_win が最大の馬（同点はH_prev_all3スコア上位）を4頭目に加え、三連単4頭BOX（24点・2,400円）',
  sire_win_definition='父の全産駒の過去出走（そのレースの日付より前、2019年以降）の (勝ち − 1/出走頭数) の合計 ÷ (出走数 + 20)。b_runner_prerace_attrs_2019_2026_v2.csv の父名で集計',
  features_source='pedigree_20270101_lambda2/_pedigree_features_v2.pkl',chosen=best[1])
p=f'{OUT}/frozen_rule.json'
if os.path.exists(p): raise SystemExit('frozen_rule.json は既にある')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1); print(json.dumps(rule,ensure_ascii=False,indent=1))
print(pd.DataFrame(log).sort_values('roi',ascending=False).head(8)[['max_own_n','scope','q','min_sire_n','added','hits','roi','roi_ex_top3']].to_string())
