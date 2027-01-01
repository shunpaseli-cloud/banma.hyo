"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const s = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作業2-1: ずれの切り分け（2023年1月2日〜2026年12月21日、既存 H_prev_all3 と比較）。入力は読むだけ。出力は v3/ の中。
≤3歳: 既存のWFモデル係数（_wf_prev_jkhist.npz）× 既存の設計行列 を基点に、特徴量グループを1つずつ再現版に差し替えてBOX一致率を見る。
≥4歳平場: 再現PLスコアに雨の class_up 補正（age4ClassUpWet.js v3: 水分≥2.5で w0.5、≥1.8で w0.25、u − 0.605·w·z_class_up）を足す・学習開始を2022年にする。
重賞: graded5（card効用zと直近フォームのロジスティックzの等重み、ロジスティックは開催日前までの重賞で学習）を入れる。"""
import os, sys, json, itertools, datetime as dt
import numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); W=f'{OUT}/v3'; V='/home/workdir/banma-hyo/validations'
sys.path.insert(0,f'{V}/feature29_importance_20261227'); import baseline_check as BC
F=pd.read_pickle(f'{OUT}/B_feat_v3.pkl'); S=pd.read_pickle(f'{OUT}/C_horse_scores_v4.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')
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
def yscore(rc,X):
    idx=np.array([KI[(rc['rid'],int(u))] for u in rc['u']]); raw=np.empty(len(idx))
    for h,i in enumerate(idx):
        m=MOR[i]; hi=P2['kind'][m]=='hi'; w=72 if hi else 36; x=X[h]; xx=np.concatenate([x,x]) if hi else x
        mu=P2['mu'][m,:w]; sd=np.maximum(P2['sd'][m,:w],1e-9); b=P2['b'][m]
        raw[h]=b[0]+(b[1:w+1]*((np.where(np.isnan(xx),mu,xx)-mu)/sd)).sum()
    hs=XD[idx,24]; pen=np.where(rc['mem'],0.0,0.05*np.minimum(np.nan_to_num(hs),3.0))
    s0=np.maximum(raw,0.001)-pen; return s0-np.where(rc['lowj'],0.05*float(np.std(s0)),0.0)
mine={}
for rc in Ym:
    ii=[key_f.get((rc['rid'],int(u))) for u in rc['u']]
    mine[rc['rid']]=np.array([[F[c].values[i] if i is not None else np.nan for c in C36] for i in ii],float)
def yrun(name,swap):
    same=0;n=0;cors=[]
    for rc in Ym:
        idx=[KI[(rc['rid'],int(u))] for u in rc['u']]; X=XH[idx].copy()
        if swap=='all': X=mine[rc['rid']].copy()
        elif swap: 
            for c in swap: j=C36.index(c); X[:,j]=mine[rc['rid']][:,j]
        s=yscore(rc,X); b=box3(rc,s); n+=1; same+=int(b==BR.loc[rc['rid'],'box'])
    rows.append(dict(layer='≤3歳',variant=name,races=n,box_same=same,box_same_rate=round(same/n*100,1)))
    print(rows[-1],flush=True)
yrun('既存の係数×既存の特徴（再現の確認）',None)
for g,cols in GROUPS.items(): yrun('既存の係数×既存の特徴、ただし '+g+' だけ再現版',cols)
yrun('既存の係数×再現版の特徴（全部）','all')
# 再現版そのもの（再現の係数×再現の特徴）
SS=S.set_index(['rid','umaban'])
def myrun(layer_races,name,scorefn):
    same=0;n=0;cr=[]
    for rc in layer_races:
        s=scorefn(rc)
        if s is None or not np.isfinite(s).all(): continue
        b=box3(rc,s); n+=1; same+=int(b==BR.loc[rc['rid'],'box'])
        e=np.array([BH_s[(rc['rid'],int(u))] for u in rc['u']])
        if len(s)>2 and np.std(s)>0 and np.std(e)>0: cr.append(pd.Series(s).rank().corr(pd.Series(e).rank()))
    rows.append(dict(layer=layer_races[0]['layer'] if layer_races else '',variant=name,races=n,box_same=same,box_same_rate=round(same/n*100,1) if n else None,mean_rank_corr=round(float(np.mean(cr)),3) if cr else None))
    print(rows[-1],flush=True)
BH_s={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
mys=lambda rc: np.array([SS.score.get((rc['rid'],int(u)),np.nan) for u in rc['u']])
myrun(Ym,'再現版（再現の係数×再現の特徴）',mys)
myrun(Ym,'既存の係数×既存の特徴（順位相関の確認）',lambda rc: yscore(rc,XH[[KI[(rc['rid'],int(u))] for u in rc['u']]]))
# ---------- ≥4歳平場（kit 区間） ----------
Om=[rc for rc in races if rc['layer']=='≥4歳平場' and rc['source']=='kit_replay_current_prod']
def zcu(v):
    v=np.asarray(v,float); ok=np.isfinite(v)
    if ok.sum()<2: return np.zeros_like(v)
    mu=v[ok].mean(); sd=v[ok].std()
    return np.where(ok,(v-mu)/sd,0.0) if sd>0 else np.zeros_like(v)
FF=F.set_index(['rid','umaban'])
def o_base(rc,col='score_o',src=SS): return np.array([src[col].get((rc['rid'],int(u)),np.nan) for u in rc['u']])
def classup_adj(rc,s,moist):
    cu=np.array([FF.class_up.get((rc['rid'],int(u)),np.nan) for u in rc['u']])
    w=0.5 if moist>=2.5 else (0.25 if moist>=1.8 else 0.0)
    return s-0.605*w*zcu(cu)
lag=lambda rc: RR.lag_moist.get(rc['rid'],np.nan)
pre=lambda rc: RD.prerace_moist.get(rc['rid'],np.nan)
myrun(Om,'再現版PL（補正なし）',lambda rc:o_base(rc))
myrun(Om,'再現版PL＋雨のclass_up補正（水分=直前開催の公式）',lambda rc:classup_adj(rc,o_base(rc),np.nan_to_num(lag(rc))))
myrun(Om,'再現版PL＋雨のclass_up補正（水分=既存の前日予測 band_prevday）',lambda rc:classup_adj(rc,o_base(rc),np.nan_to_num(pre(rc))))
ob=np.load('/workspace/banma_seasonal_v3_20261214/outputs/o_base.npz')
pd.DataFrame(rows).to_csv(f'{W}/ablation_part1.csv',index=False,encoding='utf-8-sig')
`;
    await writeFile({ path: O + "/v3_ablation_part1.py", contents: s });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 timeout 770 python3 v3_ablation_part1.py 2>&1 | tail -20`, block_until_ms: 780000 });
    console.log(r.stdout.slice(-5000), r.stderr.slice(-1500));
})().catch(e => { console.error("CELLERR", e && e.message); });
