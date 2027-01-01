#!/usr/bin/env python3
"""shadow_rule.py の部品確認（読み取りだけ、出力はこのフォルダの selftest_shadow.csv）。
1) 馬名で引いた2019〜2021年走歴の特徴が、元検証の特徴量（features_history_ability.pkl）と一致するか（2026年の全出走）
2) penalties() が eval_once.py の前向き補正（forward_horse_scores.csv.gz）と一致するか（2026年）"""
import json, numpy as np, pandas as pd
import shadow_rule as SRl
from common import *
rule=json.load(open(OUT+'frozen_rule.json'))
races,R,F,FR,base,ZB=load()
m=FR.date>='2026-01-01'
T=FR[m].copy()
T['name']=[races[k]['horse'][j] for k,j in zip(T.k,T.j)]
T['age']=T['age'] if 'age' in T.columns else np.nan
feat,names=SRl.load_history()
res=[]
for y,g in T.groupby(T.date.str[:4]):
    A=SRl.attach_h2(g[['rid','umaban','name','age']].rename(columns={'rid':'race_id'}),int(y),feat,names)
    for c in ['h19_starts','h19_top3_rate','h19_best_time']:
        a=A[c].to_numpy(float); b=g[c].to_numpy(float)
        same=np.isclose(a,b,equal_nan=True)
        res.append(dict(test='H2特徴の一致',col=c,rows=len(a),match=int(same.sum())))
# penalties
hs=pd.read_csv(OUT+'forward_horse_scores.csv.gz'); hs=hs[hs.date>='2026-01-01']
T2=T[['rid','umaban','layer_race']+['h19_starts','h19_top3_rate','h19_best_time']].rename(columns={'rid':'race_id','layer_race':'layer'}).reset_index(drop=True)
T2['box_score']=[base[k][j] for k,j in zip(T.k,T.j)]
zb,d,pen=SRl.penalties(T2,rule,rule['strength'])
mg=T2.assign(pen=pen).merge(hs[['rid','umaban','penalty']].rename(columns={'rid':'race_id'}),on=['race_id','umaban'])
res.append(dict(test='補正値の一致（強さ0.5）',col='penalty',rows=len(mg),match=int(np.isclose(mg.pen,mg.penalty,atol=1e-9).sum())))
pd.DataFrame(res).to_csv(OUT+'selftest_shadow.csv',index=False); print(pd.DataFrame(res).to_string())
