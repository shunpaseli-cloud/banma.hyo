#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frozen_rule_2019_2023.json（読むだけ）の H2減点 lam1・強さ0.5 の係数を、Grok Bot 版 frozen_rule.json と同じ形に写して frozen_rule_lam1.json を作る（1回だけ。既にあれば止まる）。"""
import json, os, hashlib
H=os.path.dirname(os.path.abspath(__file__)); SRC=os.path.join(os.path.dirname(H),'frozen_rule_2019_2023.json'); P=os.path.join(H,'frozen_rule_lam1.json')
if os.path.exists(P): raise SystemExit('frozen_rule_lam1.json は既にある')
r=json.load(open(SRC)); c=r['chosen']['main_2020_2023|R3_H2減点']
assert c['lam']==1.0 and c['strength']==0.5
cols=['zb','h19_starts','h19_top3_rate','h19_best_time','h19_top3_rate_miss','h19_best_time_miss']   # common_ef.h2_design の列順
out=dict(name='H2 減点のみ lam1・強さ0.5（2020〜2023年で選択・学習）',frozen_at=r['saved_at_jst'],source_rule=SRC,source_rule_sha256=hashlib.sha256(open(SRC,'rb').read()).hexdigest(),
  train_range='2020年1月1日〜2023年12月31日の全レース（2020〜2022年は再現スコア C_horse_scores_v4、2023年は既存 H_prev_all3）。評価期間（2024年1月1日〜）より前',
  h2_history_rule='学習時のH2は「発走日より前 かつ 2022年1月1日より前」の走歴（2023年以降は2019〜2021年の全走歴と同じ）',
  lam=c['lam'],strength=c['strength'],delta_sd_2023=c['delta_sd'],delta_sd_note='キー名は Grok Bot 版と同じにしたが、値は2020〜2023年の学習行の delta の標準偏差',
  features=cols[1:],feature_transform='Grok Bot 版と同じ（レース内z、pandas std ddof=1、欠損は0＋欠損フラグ。zb はスコアのレース内z、numpy std ddof=0）',
  formula='delta = pred([zb,X]) - pred([zb,0])、adj = zb + min(delta/delta_sd_2023*strength, 0)',
  models={L:dict(x_mean=m[0],x_sd=m[1],coef=m[2],cols=cols) for L,m in c['models'].items()},selection_metrics_2020_2023=c['metrics_sel_all'])
json.dump(out,open(P,'w'),ensure_ascii=False,indent=1); print('written',P,{L:len(m['coef']) for L,m in out['models'].items()})
