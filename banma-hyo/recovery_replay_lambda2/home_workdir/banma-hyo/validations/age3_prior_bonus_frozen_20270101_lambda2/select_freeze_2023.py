#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""候補70個（特徴量の組14 × 重み5）を全レースで評価してキャッシュし、2023年の≤3歳レースの成績だけで1つ選び、frozen_rule.json に保存する。
選択基準: 2023年≤3歳レースでの複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大。同点は小さい重み。どれも0以下なら「加点なし」。
前向き（拡大型・移動窓）で使う候補集合と基準も、ここで一緒に固定する。"""
import os, sys, json, pickle, datetime, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, delta, CANDS, SETS, WGRID, composite, m3, OUT
D=load(); meta=D.meta; B=D.evaluate(None); assert B.hit.sum()==456
cache={(('+'.join(s)),w):D.evaluate(delta('+'.join(s),w)) for s,w in CANDS}
pickle.dump(dict(base=B,cache=cache),open(f'{OUT}/_eval_cache.pkl','wb'))
m23=(meta.date.values<='2023-12-31')&(meta.layer.values=='≤3歳')
log=[]; best=None
for k,E in cache.items():
    c=composite(E,B,m23); x=m3(E,m23); log.append(dict(feature_set=k[0],w=k[1],composite_2023=round(c,4),**{a+'_2023':b for a,b in x.items()}))
    key=(round(c,9),-k[1])
    if best is None or key>best[0]: best=(key,k,x)
pd.DataFrame(log).to_csv(f'{OUT}/selection_grid_2023_le3.csv',index=False,encoding='utf-8-sig')
chosen=None if best[0][0]<=0 else dict(feature_set=best[1][0],w=best[1][1],metrics_2023_le3=best[2])
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),selection_data='2023年1月2日〜12月31日の≤3歳レース（1,018R）のみ',
  criterion='複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大、同点は小さい重み。すべて0以下なら加点なし',
  candidates_total=len(CANDS),feature_sets=['+'.join(s) for s in SETS],weights=WGRID,
  application='≤3歳レースの全出走馬に w × z（選んだ特徴量のレース内zの平均を再z化）を本番スコアのレース内z単位で加算し、本番と同じ方法でBOXを作り直す。他の層は本番のまま',
  baseline_2023_le3=m3(B,m23),chosen=chosen,
  forward_protocol=dict(candidates='同じ70候補',criterion='同じ複合基準（学習期間の≤3歳レース）',expanding=['2023→2024','2023〜2024→2025','2023〜2025→2026'],rolling=['2023→2024','2024→2025','2025→2026']))
p=f'{OUT}/frozen_rule.json'
if os.path.exists(p): raise SystemExit('frozen_rule.json は既にある')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1); print(json.dumps(rule,ensure_ascii=False,indent=1))
