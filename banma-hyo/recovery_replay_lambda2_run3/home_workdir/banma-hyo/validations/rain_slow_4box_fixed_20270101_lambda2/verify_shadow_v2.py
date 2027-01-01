#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""shadow_rule.py の照合（v2: 出走表日付の切り出し修正）。基準スコア（_baseline_horse_scores.csv と baseline BOX）を本番 horse_scores.csv 形式に書き出し、
racecard がある日を中心に shadow_rule.py を実行して、eval_run_1/added_races.csv と照合する。出力は verify/ 以下。"""
import os, subprocess, json, pandas as pd, numpy as np
V='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations'; O=f'{V}/rain_slow_4box_fixed_20270101_lambda2'; VD=f'{O}/verify'; os.makedirs(VD,exist_ok=True)
CARDS='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/results_20261228_21/repo/frontend/src/data/racecards'
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
H=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','horse']]
H['umaban']=H.umaban.astype(int)
box=dict(zip(B.rid,B.box.map(lambda s:set(int(x) for x in s.split('-')))))
BH['umaban']=BH.umaban.astype(int); BH=BH.merge(H,on=['rid','umaban'],how='left')
BH['in_box']=[int(u in box[r]) for r,u in zip(BH.rid,BH.umaban)]
BH['date']=BH.rid.str[:4]+'-'+BH.rid.str[4:6]+'-'+BH.rid.str[6:8]
S=BH.rename(columns={'rid':'race_id','horse':'name'})[['race_id','date','umaban','name','score','in_box']]
sp=f'{VD}/baseline_scores_as_horse_scores.csv'
if not os.path.exists(sp): S.to_csv(sp,index=False,encoding='utf-8-sig')
moist=RD.groupby('date').prerace_moist.first()
A=pd.read_csv(f'{O}/eval_run_1/added_races.csv')
card_dates=sorted(f[9:19] for f in os.listdir(CARDS))  # v1 は切り出し位置の誤りで出走表の日が0件だった
extra=['2024-01-04','2024-06-15','2025-03-02','2025-10-19']  # 出走表JSONが無い過去日（scores の name 列で代用）
res=[]
for ver in ['hist','orig']:
    fl=A[A.ver==ver]
    dates=card_dates+sorted(set(extra)|set(fl.date[fl.date<'2026-11-01'].unique()[:3]))
    for d in dates:
        if pd.isna(moist.get(d)): continue
        out=f'{VD}/shadow_{ver}_{d}.csv'
        cmd=['python3',f'{O}/shadow_rule.py','--date',d,'--scores',sp,'--moisture',str(moist[d]),'--version',ver]
        cp=f'{CARDS}/racecard_{d}.json'
        if os.path.exists(cp): cmd+=['--card',cp]
        if not os.path.exists(out): cmd+=['--out',out]
        p=subprocess.run(cmd,capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        if p.returncode!=0: res.append(dict(ver=ver,date=d,error=p.stderr[-300:])); continue
        R=pd.read_csv(out)
        got=set(zip(R.rid[R.add4==1],R.add_umaban[R.add4==1].astype(int)))
        exp=set(zip(fl.rid[fl.date==d],fl.add_umaban[fl.date==d].astype(int)))
        res.append(dict(ver=ver,date=d,moisture=moist[d],card=os.path.exists(cp),races=len(R),expected=len(exp),got=len(got),match=got==exp,
                        missing=';'.join(f'{r}:{u}' for r,u in sorted(exp-got)),extra=';'.join(f'{r}:{u}' for r,u in sorted(got-exp))))
        print(res[-1],flush=True)
pd.DataFrame(res).to_csv(f'{VD}/verify_summary_v2.csv',index=False,encoding='utf-8-sig')
