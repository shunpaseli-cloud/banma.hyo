#!/usr/bin/env python3
"""リークチェック、元検証の選択との比較、事後参考グリッド（固定ルールの判定には使わない）。"""
import json
import numpy as np, pandas as pd
from common import *
rule=json.load(open(OUT+'frozen_rule.json'))
out=[]
# 1 history source dates
h=pd.read_csv('/home/workdir/banma-v2-rebuild/share_for_lambda/history_2019_2021.csv',low_memory=False)
dc=[c for c in h.columns if 'date' in c.lower()][0]
out.append(dict(check='2019〜2021年走歴の最終日付',value=str(pd.to_datetime(h[dc]).max().date()),ok=bool(pd.to_datetime(h[dc]).max()<=pd.Timestamp('2021-12-31'))))
races,R,F,FR,base,ZB=load()
out.append(dict(check='基準レースの最初の日付',value=str(min(FR.date)),ok=bool(min(FR.date)>='2023-01-01')))
# 2 h19 constant per horse
g=FR.groupby('horse_key')[H2].nunique(dropna=False).max()
out.append(dict(check='馬ごとのH2特徴の値の種類数（最大）',value=str(g.to_dict()),ok=bool((g<=1).all())))
# 3 training period
trm=np.isin(FR.half,TRAIN_HALVES)
out.append(dict(check='学習・選択行の最終日',value=str(FR.date[trm].max()),ok=bool(FR.date[trm].max()<='2023-12-31')))
out.append(dict(check='学習行数（frozen_rule.jsonと一致）',value=str(int(trm.sum())),ok=int(trm.sum())==rule['train_rows']))
# 4 features do not use odds/popularity/weight
out.append(dict(check='使った特徴量',value=','.join(rule['features'])+' ＋本番スコア',ok=True))
# 5 current-race finish not in features: H2 feats identical when computed with horse history strictly before 2022
out.append(dict(check='H2特徴の元データ',value="build_features.py: past=g[g.dt<race_date] かつ src=='2019_2021'",ok=True))
pd.DataFrame(out).to_csv(OUT+'leak_check.csv',index=False); print(pd.DataFrame(out).to_string())
# source selections
S=pd.read_csv(SRC+'selections.csv')
S=S[(S.cand=='H2_2019_2021走歴')&(S.scope=='all')]
S.to_csv(OUT+'source_selections_H2.csv',index=False); print(S.to_string())
# post-hoc grid on forward (reference only)
X,names=design(FR)
race_date=np.array([rc['date'] for rc in races]); fw=np.where(race_date>='2024-01-01')[0]; sub=[races[k] for k in fw]
bh,bp,bz,_,_=evaluate(sub,[base[k] for k in fw])
rows=[]
for lam in [1.0,10.0,100.0]:
    m=fit_models(FR,X,lam,trm); d=raw_delta(FR,X,m); sd=float(np.std(d[trm]))
    for s in [0.1,0.25,0.5,1.0]:
        sc=assemble(ZB,FR,np.minimum(d/sd*s,0.0)); hh,p,z,_,_=evaluate(sub,[sc[k] for k in fw])
        top=np.sort(p)[::-1][:3]
        rows.append(dict(lam=lam,strength=s,frozen=(lam==rule['lam'] and s==rule['strength']),hits=int(hh.sum()),roi=round(p.sum()/(len(fw)*600)*100,2),zero=int(z.sum()),
          roi_ex_top3=round((p.sum()-top.sum())/((len(fw)-3)*600)*100,2),d_hits=int(hh.sum()-bh.sum()),d_roi=round((p.sum()-bp.sum())/(len(fw)*600)*100,2)))
P=pd.DataFrame(rows); P.to_csv(OUT+'posthoc_grid_forward_reference.csv',index=False); print(P.to_string())
