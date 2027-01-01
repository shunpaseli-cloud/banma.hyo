#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""【水分差し替え版・特徴を B_feat_v5mb に】baseline_backfill_2019_2022_lambda2 の同名スクリプトの写し。入力Aは元フォルダを読むだけ。
作業2-6（part2 の写し、特徴を B_feat_v5＝クラス判定も既存に合わせた版に替える）: ずれの切り分け（2023年1月2日〜2026年12月21日、既存 H_prev_all3 と比較）。入力は読むだけ。出力は v3/ の中。
≤3歳: 既存のWFモデル係数（_wf_prev_jkhist.npz）× 既存の設計行列 を基点に、特徴量グループを1つずつ再現版に差し替えてBOX一致率を見る。
≥4歳平場: 再現PLスコアに雨の class_up 補正（age4ClassUpWet.js v3: 水分≥2.5で w0.5、≥1.8で w0.25、u − 0.605·w·z_class_up）を足す・学習開始を2022年にする。
重賞: graded5（card効用zと直近フォームのロジスティックzの等重み、ロジスティックは開催日前までの重賞で学習）を入れる。"""
import os, sys, json, itertools, datetime as dt
import numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'; W=f'{OUT}/d4'; os.makedirs(W,exist_ok=True); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
sys.path.insert(0,f'{V}/feature29_importance_20261227'); import baseline_check as BC
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); S=pd.read_pickle(f'{SRC}/C_horse_scores_v4.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
F['date']=F.rid.map(RR.date); F['layer']=F.rid.map(RR.layer); F['sub']=F.rid.map(RR['sub'])
races=BC.load_races(); BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig').set_index('rid')
key_f={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
F29=["est_moist","sled_weight","body_weight","age","sex_male","sex_gelding","field","race_no","gate","umaban","jockey_count","horse_starts","horse_prev_fin_mean","moist_x_body","moist_x_sled","body_x_sled","last5_fin_std","last5_fin_mean","same_jockey_n","same_jockey_fin_mean","same_moist_bucket_n","same_moist_bucket_fin_mean","sled_change_prev","sled_change_vs_last3mean","horse_win_streak","horse_win_rate_10","jockey_win_streak","jockey_win_rate_100","is_grade"]
EX7=["form_last1","form_slope","top3_streak","class_up","class_down","wet_x_class_up","sled_rel_band"]; C36=F29+EX7
GROUPS={'水分(est_moist・水分×体重/そり・同水分帯成績)':['est_moist','moist_x_body','moist_x_sled','same_moist_bucket_n','same_moist_bucket_fin_mean'],
 '馬体重(前走)':['body_weight','body_x_sled','moist_x_body'],'そり重量':['sled_weight','sled_change_prev','sled_change_vs_last3mean','moist_x_sled','body_x_sled','sled_rel_band'],
 '騎手の履歴':['jockey_count','same_jockey_n','same_jockey_fin_mean','jockey_win_streak','jockey_win_rate_100'],
 '馬の走歴':['horse_starts','horse_prev_fin_mean','last5_fin_std','last5_fin_mean','horse_win_streak','horse_win_rate_10'],
 '追加7信号':EX7,'出走表の静的項目(年齢・性・頭数・R番号・枠・馬番・重賞)':['age','sex_male','sex_gelding','field','race_no','gate','umaban','is_grade']}
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); PP=np.load(f'{V}/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz')
IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv'); KI={(r,int(u)):i for r,u,i in zip(IDX.rid,IDX.u,IDX.i)}
XD=P2['design'][:,:36].astype(float); XP=PP['design'][:,:36].astype(float); XH=XD.copy()
for j in [2,13,15]: XH[:,j]=XP[:,j]
MOR=P2['model_of_row']
def box3(rc,s):
    return '-'.join(map(str,sorted(int(rc['u'][k]) for k in BC.box_idx(rc,s))))
rows=[]
# ---------- ≤3歳（modeled） ----------
Ym=[rc for rc in races if BR.loc[rc['rid'],'modeled']]
# ベクトル化（v1 は1変種4分で遅すぎたため）: 行ごとのモデル係数を前もって並べる
ROWS=[];RACE=[];POS=[]
for k,rc in enumerate(Ym):
    for h,u in enumerate(rc['u']): ROWS.append(KI[(rc['rid'],int(u))]); RACE.append(k); POS.append(h)
ROWS=np.array(ROWS); RACE=np.array(RACE)
mids=MOR[ROWS]; HI=P2['kind'][mids]=='hi'
MU=P2['mu'][mids].astype(float); SDm=np.maximum(np.nan_to_num(P2['sd'][mids].astype(float),nan=1.0),1e-9); Bm=P2['b'][mids].astype(float)
MU=np.nan_to_num(MU); Bm=np.nan_to_num(Bm)
HS=XD[ROWS,24]
MINE=np.array([[F[c].values[key_f[(Ym[k]['rid'],int(Ym[k]['u'][h]))]] if (Ym[k]['rid'],int(Ym[k]['u'][h])) in key_f else np.nan for c in C36] for k,h in zip(RACE,POS)],float)
def raw_of(X):
    XX=np.hstack([X,np.where(HI[:,None],X,np.nan)])
    Z=(np.where(np.isnan(XX),MU,XX)-MU)/SDm; Z[:,36:]=np.where(HI[:,None],Z[:,36:],0.0)
    return Bm[:,0]+(Bm[:,1:73]*Z).sum(1)
def yrun(name,swap):
    X=XH[ROWS].copy()
    if isinstance(swap,str) and swap=='all': X=MINE.copy()
    elif swap:
        for c in swap: j=C36.index(c); X[:,j]=MINE[:,j]
    raw=raw_of(X); same=0
    for k,rc in enumerate(Ym):
        t=RACE==k; r=raw[t]; pen=np.where(rc['mem'],0.0,0.05*np.minimum(np.nan_to_num(HS[t]),3.0)); s0=np.maximum(r,0.001)-pen
        s=s0-np.where(rc['lowj'],0.05*float(np.std(s0)),0.0); same+=int(box3(rc,s)==BR.loc[rc['rid'],'box'])
    rows.append(dict(layer='≤3歳',variant=name,races=len(Ym),box_same=same,box_same_rate=round(same/len(Ym)*100,1))); print(rows[-1],flush=True)
    pd.DataFrame(rows).to_csv(f'{W}/ablation_mb_progress.csv',index=False,encoding='utf-8-sig')
def yscore(rc,X): return None

MO=GROUPS['水分(est_moist・水分×体重/そり・同水分帯成績)']+['wet_x_class_up']
yrun('既存の係数×既存の特徴（再現の確認）',None)
yrun('既存の係数×既存の特徴、ただし jockey_count だけ v4',['jockey_count'])
yrun('既存の係数×既存の特徴、ただし is_grade だけ v4',['is_grade'])
yrun('既存の係数×既存の特徴、ただし sex_gelding だけ v4',['sex_gelding'])
yrun('既存の係数×v4の特徴（全部）','all')
yrun('既存の係数×v4の特徴、ただし水分由来6列は既存',[c for c in C36 if c not in MO])
yrun('既存の係数×v4の特徴、ただし水分由来6列と class_up/class_down は既存',[c for c in C36 if c not in MO+['class_up','class_down']])
pd.DataFrame(rows).to_csv(f'{W}/ablation_mb.csv',index=False,encoding='utf-8-sig')
