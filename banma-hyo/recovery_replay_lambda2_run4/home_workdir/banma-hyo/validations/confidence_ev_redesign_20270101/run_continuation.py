#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""評価の続き（ordering と ブートストラップ）。前回の実行は ordering の直前で止まった（出力なし）。既存ファイルは上書きしない。"""
import os, json, datetime
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
V='/home/workdir/banma-hyo/validations'; OUT=V+'/confidence_ev_redesign_20270101'
STAKE=600; LAYERS=['≤3歳','≥4歳平場','重賞']
def save_csv(name, df):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    df.to_csv(p,index=False,encoding='utf-8-sig')
def dump(name, obj):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    json.dump(obj, open(p,'w',encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
LOG=[]
def log(*a):
    s=' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)
log('start continuation', datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
R=pd.read_csv(f'{OUT}/race_predictions_ev_forward.csv',encoding='utf-8-sig')
T_over=pd.read_csv(f'{OUT}/band_quartile_overall.csv',encoding='utf-8-sig')
T_wl=pd.read_csv(f'{OUT}/band_quartile_within_layer.csv',encoding='utf-8-sig')
YR=pd.read_csv(f'{OUT}/band_quartile_by_year_layer.csv',encoding='utf-8-sig')
def qband(v,k=4): return pd.qcut(pd.Series(np.asarray(v,float)).rank(method='first'), k, labels=False).to_numpy()+1
def spear(a,b): return float(pd.Series(np.asarray(a,float)).corr(pd.Series(np.asarray(b,float)),method='spearman'))
def roi_of(pay,n): return float(pay.sum()/(n*STAKE)*100) if n else np.nan
def mono(v): v=list(v); return all(v[i]<v[i+1] for i in range(len(v)-1))

# ---------- 配当の校正 ----------
pc=[]
hitR=R.hit.values==1
for name,pv in [('chosen', R.pred_pay.values), ('alt', R.pred_pay_alt.values)]:
    qb=qband(pv)
    for q in [1,2,3,4]:
        for L in ['全体']+LAYERS:
            m=(qb==q)&((R.layer.values==L) if L!='全体' else True); mh=m&hitR
            pc.append(dict(which=name, layer=L, quartile=q, races=int(m.sum()), hits=int(mh.sum()),
                mean_pred_pay=round(float(pv[m].mean()),0),
                mean_actual_pay_hit=round(float(R.pay.values[mh].mean()),0) if mh.sum() else np.nan,
                median_actual_pay_hit=round(float(np.median(R.pay.values[mh])),0) if mh.sum() else np.nan,
                mean_tri_pay_all=round(float(R.tri_pay.values[m].mean()),0),
                median_tri_pay_all=round(float(np.median(R.tri_pay.values[m])),0),
                roi=round(roi_of(R.pay.values[m], m.sum()),2), hit_rate=round(float(R.hit.values[m].mean()*100),2)))
PC=pd.DataFrame(pc); save_csv('payout_calibration_quartiles.csv', PC); log(PC.to_string())
log('pred_pay mean', R.pred_pay.mean(), 'actual hit pay mean', R.pay[R.hit==1].mean(), 'tri mean', R.tri_pay.mean(), 'tri median', R.tri_pay.median())
log('pred_pay_alt mean', R.pred_pay_alt.mean(), 'median', R.pred_pay_alt.median())
# 層ごとの平均
for L in LAYERS:
    m=(R.layer==L).values
    log('layer', L, 'pred', round(R.pred_pay[m].mean()), 'alt', round(R.pred_pay_alt[m].mean()), 'tri mean', round(R.tri_pay[m].mean()), 'hit pay mean', round(R.pay[m&(R.hit==1)].mean()) if (m&(R.hit==1)).sum() else None)

# ---------- 並び順 ----------
orows=[]
for cuts,T in [('overall',T_over),('within_layer',T_wl)]:
    for model in T.model.unique():
        for L in ['全体']+LAYERS:
            g=T[(T.model==model)&(T.layer==L)].sort_values('quartile')
            orows.append(dict(cut=cuts,model=model,layer=L,roi_by_q=' / '.join(f'{x:.1f}' for x in g.roi), hit_rate_by_q=' / '.join(f'{x:.2f}' for x in g.hit_rate),
                              hits_by_q=' / '.join(str(x) for x in g.hits), roi_monotone_up=mono(g.roi.values), hit_monotone_up=mono(g.hit_rate.values),
                              spearman_q_roi=round(spear(g.quartile,g.roi),3), roi_q4_minus_q1=round(float(g.roi.values[-1]-g.roi.values[0]),2)))
for Y in [2024,2025,2026]:
    for model in YR.model.unique():
        for L in ['全体']+LAYERS:
            g=YR[(YR.model==model)&(YR.year==Y)&(YR.layer==L)].sort_values('quartile')
            orows.append(dict(cut=f'overall_year{Y}',model=model,layer=L,roi_by_q=' / '.join(f'{x:.1f}' for x in g.roi), hit_rate_by_q=' / '.join(f'{x:.2f}' for x in g.hit_rate),
                              hits_by_q=' / '.join(str(x) for x in g.hits), roi_monotone_up=mono(g.roi.values), hit_monotone_up=mono(g.hit_rate.values),
                              spearman_q_roi=round(spear(g.quartile,g.roi),3), roi_q4_minus_q1=round(float(g.roi.values[-1]-g.roi.values[0]),2)))
# 年内の層内四分位
for Y in [2024,2025,2026]:
    df=R[R.year==Y]
    for model,c in [('ev_prereg','ev_prereg'),('p_layer_platt_layer','p_layer_cal'),('frozen_logit','prev_frozen_hit_logit')]:
        qb=pd.Series(np.nan,index=df.index)
        for L in LAYERS:
            m=df.layer==L; qb[m]=qband(df.loc[m,c])
        for L in ['全体']+LAYERS:
            rois=[]; hits=[]
            for q in [1,2,3,4]:
                g=df[(qb==q)&((df.layer==L) if L!='全体' else True)]
                rois.append(roi_of(g.pay.values,len(g))); hits.append(int(g.hit.sum()))
            orows.append(dict(cut=f'within_layer_year{Y}',model=model,layer=L,roi_by_q=' / '.join(f'{x:.1f}' for x in rois), hits_by_q=' / '.join(map(str,hits)),
                              roi_monotone_up=mono(rois), spearman_q_roi=round(spear([1,2,3,4],rois),3), roi_q4_minus_q1=round(rois[-1]-rois[0],2)))
OR=pd.DataFrame(orows); save_csv('ordering_check.csv', OR)
log(OR[OR.model.isin(['ev_prereg','ev_layer_cal','ev_alt_payout','p_layer_platt_layer','frozen_logit'])].to_string())

# ---------- 開催日ブートストラップ ----------
rng=np.random.default_rng(0); B=2000
days=R.date.values; ud=np.unique(days); idx_by={d:np.where(days==d)[0] for d in ud}
pay=R.pay.values; hit=R.hit.values; lay=R.layer.values
bs_targets={m:qband(R[c]) for m,c in [('ev_prereg','ev_prereg'),('ev_layer_cal','ev_layer_cal'),('ev_alt_payout','ev_alt_payout'),('p_layer_cal','p_layer_cal'),('prev_frozen','prev_frozen_hit_logit'),('pred_pay','pred_pay')]}
wl={}
for m,c in [('ev_prereg','ev_prereg'),('p_layer_cal','p_layer_cal'),('prev_frozen','prev_frozen_hit_logit')]:
    qb=np.zeros(len(R),int)
    for L in LAYERS:
        mm=(lay==L); qb[mm]=qband(R[c].values[mm])
    wl[m]=qb
def roi_diff(qb, ii, L=None):
    m1=qb[ii]==1; m4=qb[ii]==4
    if L is not None: m1&=lay[ii]==L; m4&=lay[ii]==L
    if m1.sum()==0 or m4.sum()==0: return np.nan
    return pay[ii][m4].sum()/(m4.sum()*STAKE)*100 - pay[ii][m1].sum()/(m1.sum()*STAKE)*100
fns={}
for m,qb in bs_targets.items():
    for L in [None]+LAYERS:
        fns[f'{m} 全体四分位 Q4−Q1 回収率差pt'+(f' [{L}]' if L else '')]=(lambda qb,L: (lambda ii: roi_diff(qb,ii,L)))(qb,L)
for m,qb in wl.items():
    for L in [None]+LAYERS:
        fns[f'{m} 層内四分位 Q4−Q1 回収率差pt'+(f' [{L}]' if L else '')]=(lambda qb,L: (lambda ii: roi_diff(qb,ii,L)))(qb,L)
lp=np.log(R.pay.values)
PM=pd.read_csv(f'{OUT}/payout_model_forward.csv',encoding='utf-8-sig')
# 配当モデルの予測は保存済みが chosen と alt のみ。順位相関の区間は保存列で出す
for c,nm in [('pred_pay','chosen'),('pred_pay_alt','alt')]:
    v=R[c].values
    fns[f'配当予想 {nm} 順位相関（的中レース、予測配当 vs 実払戻）']=(lambda v: (lambda ii: spear(v[ii][hit[ii]==1], lp[ii][hit[ii]==1])))(v)
    fns[f'配当予想 {nm} 順位相関（全レース、予測配当 vs 三連単配当）']=(lambda v: (lambda ii: spear(v[ii], np.log(R.tri_pay.values)[ii])))(v)
for c in ['p_raw','p_layer_cal','prev_frozen_hit_logit','ev_prereg']:
    v=R[c].values
    fns[f'AUC的中 {c}']=(lambda v: (lambda ii: roc_auc_score(hit[ii], v[ii]) if len(np.unique(hit[ii]))>1 else np.nan))(v)
allidx=np.arange(len(R))
point={k:f(allidx) for k,f in fns.items()}
draws={k:[] for k in fns}
samples=[np.concatenate([idx_by[d] for d in rng.choice(ud,len(ud),replace=True)]) for _ in range(B)]
for ii in samples:
    for k,f in fns.items(): draws[k].append(f(ii))
bs=[]
for k in fns:
    a=np.array(draws[k],float); a=a[~np.isnan(a)]
    bs.append(dict(item=k, point=round(float(point[k]),4), lo95=round(float(np.percentile(a,2.5)),4), hi95=round(float(np.percentile(a,97.5)),4), p_le0=round(float((a<=0).mean()),4), n_days=len(ud), B=B))
BS=pd.DataFrame(bs); save_csv('bootstrap_meeting_day.csv', BS); log(BS.to_string())
rows=[]
for model,qb in list(bs_targets.items())+[('ev_prereg_within_layer',wl['ev_prereg']),('p_layer_cal_within_layer',wl['p_layer_cal'])]:
    for q in [1,2,3,4]:
        for L in ['全体']+LAYERS:
            vals=[]
            for ii in samples[:1000]:
                m=(qb[ii]==q)&((lay[ii]==L) if L!='全体' else True)
                vals.append(pay[ii][m].sum()/(m.sum()*STAKE)*100 if m.sum() else np.nan)
            m=(qb==q)&((lay==L) if L!='全体' else True)
            vals=np.array(vals,float); vals=vals[~np.isnan(vals)]
            rows.append(dict(model=model,layer=L,quartile=q,races=int(m.sum()),hits=int(hit[m].sum()),roi=round(roi_of(pay[m],m.sum()),2),
                             lo95=round(float(np.percentile(vals,2.5)),2) if len(vals) else np.nan, hi95=round(float(np.percentile(vals,97.5)),2) if len(vals) else np.nan))
save_csv('bootstrap_band_roi.csv', pd.DataFrame(rows))
base=dict(races=int(len(R)), hits=int(hit.sum()), roi=round(pay.sum()/(len(R)*STAKE)*100,2), zero=int(R.zero.sum()))
dump('summary.json', dict(baseline=base, finished=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
log('baseline', base)
open(os.path.join(OUT,'continuation.log'),'w').write('\n'.join(LOG))
