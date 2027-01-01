#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階E: 2020年1月1日〜2023年12月31日（2019年は助走として除く）だけで選び直し、frozen_rule_2019_2023.json に保存する。
このスクリプトは2024年以降の成績を計算しない。感度として「2020〜2022年だけ（再現スコアのみ）」の選択も一緒に固定する。"""
import os, sys, json, pickle, datetime
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common_ef import *
p=f'{OUT}/frozen_rule_2019_2023.json'
if os.path.exists(p): raise SystemExit('frozen_rule_2019_2023.json は既にある')
races=load_races()
if os.path.exists(f'{OUT}/E_races_feat.pkl'): races=pickle.load(open(f'{OUT}/E_races_feat.pkl','rb'))
else: races=features(races); pickle.dump(races,open(f'{OUT}/E_races_feat.pkl','wb'))
dates=np.array([rc['date'] for rc in races]); layer=np.array([rc['layer'] for rc in races])
base=[outcome(rc,rc['s']) for rc in races]
ev=(dates>='2024-01-01')&(dates<='2026-12-21')
assert sum(base[i][0] for i in range(len(races)) if dates[i]>='2023-01-02')==456, '既存基準の再現に失敗'
SEL={'main_2020_2023':(dates>='2020-01-01')&(dates<='2023-12-31'),'sens_2020_2022':(dates>='2020-01-01')&(dates<='2022-12-31')}
grid=[]; chosen={}
for sn,sm in SEL.items():
    le3=np.where(sm&(layer=='≤3歳'))[0]; alli=np.where(sm)[0]
    cache={}
    for k,w in R0: cache[(k,w)]=run_bonus(races,k,w,sm)
    for rule,cands in [('R0_前回と同じ70候補',R0),('R1_生産牧場・馬主',R1),('R2_中止の少なさ',R2)]:
        best=None
        for k,w in cands:
            c=composite(races,cache[(k,w)],base,le3); a=agg(races,cache[(k,w)],base,le3)
            grid.append(dict(selection=sn,rule=rule,cand=f'{k}|{w}',composite=round(c,4),**a))
            key=(round(c,9),-w)
            if best is None or key>best[0]: best=(key,dict(feature_set=k,w=w,metrics_sel_le3=a))
        chosen[(sn,rule)]=best[1] if best[0][0]>0 else None
    best=None
    for lam,s_ in R3:
        models,dsd=h2_fit(races,alli,lam); res=run_h2(races,models,dsd,s_,sm)
        c=composite(races,res,base,alli); a=agg(races,res,base,alli)
        grid.append(dict(selection=sn,rule='R3_H2減点',cand=f'lam{lam}|s{s_}',composite=round(c,4),**a))
        key=(round(c,9),-s_,-lam)
        if best is None or key>best[0]: best=(key,dict(lam=lam,strength=s_,delta_sd=dsd,models={L:[m[0].tolist(),m[1].tolist(),m[2].tolist()] for L,m in models.items()},metrics_sel_all=a))
    chosen[(sn,'R3_H2減点')]=best[1] if best[0][0]>0 else None
pd.DataFrame(grid).to_csv(f'{OUT}/E_selection_grid.csv',index=False,encoding='utf-8-sig')
base_sel={sn:dict(le3=agg(races,{},base,np.where(sm&(layer=='≤3歳'))[0]),all=agg(races,{},base,np.where(sm)[0])) for sn,sm in SEL.items()}
rule=dict(saved_at_jst=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S JST'),
  selection_main='2020年1月1日〜2023年12月31日（2020〜2022年=再現スコア、2023年=既存 H_prev_all3）。2019年は助走として除外',
  selection_sensitivity='2020年1月1日〜2022年12月31日（再現スコアのみ）',
  criterion='複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）最大。加点3案は≤3歳レース、H2は全レースで計算。同点は小さい重み/強さ/lam。すべて0以下なら「何もしない」',
  candidates=dict(R0=len(R0),R1=len(R1),R2=len(R2),R3=len(R3),total_evaluated=len(R0)+len(R3),note='R1・R2 は R0 の部分集合（別々に選ぶ）。R3 は lam×強さ。合計の重複なし候補数は82'),
  bonus_application='≤3歳レースの出走馬に std(スコア)×w×z を加えてBOXを作り直す（前回 age3_prior_bonus_frozen_20270101_lambda2 と同じ）',
  h2_definition='history2019_ability_test_20270101/build_features.py の h19_starts・h19_top3_rate・h19_best_time（2019〜2021年走歴）。ここでは発走日より前かつ2022年1月1日より前の走歴だけで作る（2023年以降は元の定義と同じ値）。式は h2_penalty_frozen_20270101_grokbot/frozen_rule.json と同じ: 層ごとのリッジで3着内を学習、delta=予測(全特徴)−予測(H2=0)、adj=zb+min(delta/学習行のdelta標準偏差×強さ,0)',
  baseline_selection=base_sel,
  chosen={f'{sn}|{r}':v for (sn,r),v in chosen.items()},
  evaluation='2024年1月1日〜2026年12月21日を既存 H_prev_all3 に当てて1回だけ（evaluate_once_ef.py）。評価には main_2020_2023 の選択を使い、sens_2020_2022 は参考として並べる')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1,default=float)
print(json.dumps({k:(None if v is None else {kk:vv for kk,vv in v.items() if kk!='models'}) for k,v in rule['chosen'].items()},ensure_ascii=False,indent=1,default=float))
print(rule['saved_at_jst'])
