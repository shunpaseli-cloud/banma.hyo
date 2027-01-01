#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ばん馬表 自信度の再設計試作（期待値つき）。入力は読み取りのみ。出力はこのフォルダのみ。既存ファイルは上書きしない。
段階: prep（データ作成） -> select（選択期間2022〜2023で設定を決め preregistered.json を保存） -> evaluate（2024〜2026を評価）
"""
import sys, os, json, hashlib, datetime, pickle
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.isotonic import IsotonicRegression
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score

V='/home/workdir/banma-hyo/validations'
OUT=V+'/confidence_ev_redesign_20270101'
STAKE=600
LAYERS=['≤3歳','≥4歳平場','重賞']
BANDS_M=['乾<1.8','雨1.8-2.9','重≥3.0','不明']
def now(): return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def save_csv(name, df):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    df.to_csv(p,index=False,encoding='utf-8-sig')
def dump(name, obj):
    p=os.path.join(OUT,name); assert not os.path.exists(p), p
    with open(p,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=1,default=lambda o: o.item() if hasattr(o,'item') else (sorted(o) if isinstance(o,(set,frozenset)) else str(o)))
LOG=[]
def log(*a):
    s=' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)

stage=sys.argv[1]

# ======================= prep =======================
if stage=='prep':
    sys.path.insert(0, f'{V}/feature29_importance_20261227')
    import baseline_check as BC
    src=open(f'{V}/confidence_redesign_20270101/run_confidence_redesign.py',encoding='utf-8').read().split('\nraces=load()')[0]
    src='\n'.join(l for l in src.split('\n') if not l.startswith('prot_before=') and not l.startswith("save_csv('protected_before") and not l.startswith("log('start'"))
    ns={}; exec(src, ns)
    races=ns['load']()
    rows=[]
    for rc in races:
        bidx=list(BC.box_idx(rc, rc['s']))
        b,h,p,cat=BC.outcome(rc,bidx)
        k=len(b & rc['top3set'])
        s=rc['s']; u=rc['u']
        order=sorted(range(len(u)), key=lambda j:(-s[j], u[j]))
        rank={j:r+1 for r,j in enumerate(order)}
        br=sorted(rank[j] for j in bidx)
        pays=rc['pays']
        rows.append(dict(rid=rc['rid'], hit=int(h), pay=float(p), zero=int(cat=='0頭絡み'), n_in=int(k), box='-'.join(map(str,sorted(b))),
                         box_rank_sum=float(sum(br)), box_rank_max=float(max(br)), box_rank_min=float(min(br)),
                         box_is_top3=int(br==[1,2,3]),
                         tri_pay=float(np.mean([y for c,y in pays])) if pays else np.nan, n_pays=len(pays)))
    O=pd.DataFrame(rows)
    F=pd.read_csv(f'{V}/confidence_redesign_20270101/race_features.csv',encoding='utf-8-sig')
    assert (F.rid.values==O.rid.values).all()
    D=F.merge(O,on='rid')
    ev=D[(D.date>='2024-01-01')&(D.date<='2026-12-21')]
    log('baseline forward', len(ev), int(ev.hit.sum()), round(ev.pay.sum()/(len(ev)*STAKE)*100,2), int(ev.zero.sum()))
    assert len(ev)==5191 and ev.hit.sum()==362 and abs(ev.pay.sum()/(len(ev)*STAKE)*100-96.59)<0.01
    P=pd.read_csv(f'{V}/confidence_redesign_20270101/race_predictions_forward.csv',encoding='utf-8-sig')
    q=P.merge(D[['rid','hit','pay']],on='rid',suffixes=('','_n'))
    assert (q.hit==q.hit_n).all() and (q.base_pay==q.pay).all()
    D=D.merge(P[['rid','frozen_hit_logit']],on='rid',how='left')
    save_csv('race_dataset_ev.csv', D)
    log('saved race_dataset_ev.csv', D.shape, 'tri_pay missing', int(D.tri_pay.isna().sum()))
    open(os.path.join(OUT,'prep.log'),'w').write('\n'.join(LOG))
    sys.exit(0)

D=pd.read_csv(f'{OUT}/race_dataset_ev.csv',encoding='utf-8-sig')
D['band']=D.band.astype(str)
years=D.year.values; dates=D.date.values; layer=D.layer.values
FEATS=['n_field','gap12','gap13','gap23','gap34','gap14','negent','top3_sum','top3_var','top3_mean','is_age3','is_age4','is_graded',
       'm_rain','m_heavy','m_unk','sled_range','sled_sd','sled_top3_range','class_change_abs_top3','top3_last5_std','top3_log_days',
       'top3_starts_log','top3_shallow','top3_nohist','mem','top3_prevfin']
PAYF=FEATS+['box_rank_sum','box_rank_max','box_is_top3']
TR=(years>=2020)&(years<=2023)
EV=(dates>='2024-01-01')&(dates<='2026-12-21')
SEL=(years==2022)|(years==2023)
y_hit=D.hit.values.astype(int)

def logit_fit_predict(trm, tem, feats=FEATS):
    X=D[feats]; med=X[trm].median()
    A=X[trm].fillna(med).to_numpy(float); B=X[tem].fillna(med).to_numpy(float)
    mu=A.mean(0); sd=A.std(0); sd[sd<1e-12]=1
    m=LogisticRegression(C=0.5, max_iter=3000).fit((A-mu)/sd, y_hit[trm])
    return m.predict_proba((B-mu)/sd)[:,1]

def pay_fit_predict(kind, target, trm, tem):
    """target: hit_only（的中レースの log(BOX払戻)）/ all（全レースの log(三連単配当の平均)）"""
    X=D[PAYF]; med=X[trm].median()
    fitm=trm & (D.hit.values==1) if target=='hit_only' else trm & D.tri_pay.notna().values
    yv=np.log(D.pay.values[fitm]) if target=='hit_only' else np.log(D.tri_pay.values[fitm])
    A=X[fitm].fillna(med).to_numpy(float); B=X[tem].fillna(med).to_numpy(float)
    if kind=='ridge':
        mu=A.mean(0); sd=A.std(0); sd[sd<1e-12]=1
        m=Ridge(alpha=10.0).fit((A-mu)/sd, yv); pr=m.predict((B-mu)/sd)
    else:
        m=HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=30, l2_regularization=1.0, random_state=0).fit(A, yv)
        pr=m.predict(B)
    return pr, int(fitm.sum())

def expanding_preds(eval_years):
    """各評価年を、それより前の年（2020〜）で学習して予測"""
    out=pd.DataFrame(index=D.index)
    out['p_raw']=np.nan
    for t in ['hit_only','all']:
        for k in ['ridge','gbdt']: out[f'lp_{t}_{k}']=np.nan
    info=[]
    for Y in eval_years:
        trm=(years>=2020)&(years<Y); tem=years==Y
        out.loc[tem,'p_raw']=logit_fit_predict(trm, tem)
        for t in ['hit_only','all']:
            for k in ['ridge','gbdt']:
                pr,n=pay_fit_predict(k,t,trm,tem); out.loc[tem,f'lp_{t}_{k}']=pr
                info.append(dict(eval_year=Y,target=t,model=k,train_rows=n,train_from=int(years[trm].min()),train_to=int(years[trm].max())))
    return out, info

def lg(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def brier(p,y): return float(np.mean((p-y)**2))
def logloss(p,y): p=np.clip(p,1e-6,1-1e-6); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
def auc(p,y): return float(roc_auc_score(y,p)) if len(np.unique(y))>1 else np.nan
def spear(a,b):
    a=pd.Series(np.asarray(a,float)); b=pd.Series(np.asarray(b,float)); return float(a.corr(b,method='spearman'))

MIN_HITS_LAYER=30
def fit_calibrator(method, p, y, lay):
    """method: none / platt_global / platt_layer / iso_global / iso_layer。層別は校正データの的中が MIN_HITS_LAYER 未満の層を全体で代替"""
    cal={'method':method,'models':{},'fallback':[]}
    def fit_one(pp, yy):
        if method.startswith('platt'):
            m=LogisticRegression(C=1e6, max_iter=3000).fit(lg(pp).reshape(-1,1), yy); return ('platt', float(m.coef_[0,0]), float(m.intercept_[0]))
        m=IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0).fit(pp, yy)
        return ('iso', m.X_thresholds_.tolist(), m.y_thresholds_.tolist())
    if method=='none': return cal
    cal['models']['global']=fit_one(p, y)
    if method.endswith('layer'):
        for L in LAYERS:
            m=lay==L
            if y[m].sum()>=MIN_HITS_LAYER: cal['models'][L]=fit_one(p[m], y[m])
            else: cal['fallback'].append(L)
    return cal
def apply_one(mo, pp):
    if mo[0]=='platt':
        z=mo[2]+mo[1]*lg(pp); return 1/(1+np.exp(-z))
    return np.interp(pp, mo[1], mo[2])
def apply_calibrator(cal, p, lay):
    if cal['method']=='none': return np.asarray(p,float)
    out=apply_one(cal['models']['global'], p)
    if cal['method'].endswith('layer'):
        for L in LAYERS:
            if L in cal['models']:
                m=lay==L; out[m]=apply_one(cal['models'][L], np.asarray(p)[m])
    return out

# ======================= select =======================
if stage=='select':
    log('start select', now())
    S, info = expanding_preds([2022,2023])
    save_csv('selection_expanding_predictions_2022_2023.csv', pd.concat([D.loc[SEL,['rid','date','year','layer','band','hit','pay','zero','n_in','tri_pay']], S[SEL]],axis=1))
    save_csv('selection_train_info.csv', pd.DataFrame(info))
    ps=S.p_raw.values[SEL]; ys=y_hit[SEL]; ls=layer[SEL]
    rows=[]
    # 校正方式の選択: 選択期間を年で二分し、片方で校正を当てはめ、もう片方で Brier を測る（交差）
    for method in ['none','platt_global','platt_layer','iso_global','iso_layer']:
        for a,b in [(2022,2023),(2023,2022)]:
            fa=SEL&(years==a); fb=SEL&(years==b)
            cal=fit_calibrator(method, S.p_raw.values[fa], y_hit[fa], layer[fa])
            pc=apply_calibrator(cal, S.p_raw.values[fb], layer[fb])
            rows.append(dict(method=method, fit_year=a, eval_year=b, brier=brier(pc,y_hit[fb]), logloss=logloss(pc,y_hit[fb]),
                             mean_pred=float(pc.mean()), actual=float(y_hit[fb].mean()), fallback=','.join(cal['fallback'])))
    CAL=pd.DataFrame(rows); save_csv('selection_calibration_crossfit.csv', CAL)
    agg=CAL.groupby('method')[['brier','logloss']].mean().sort_values('brier')
    log(CAL.round(5).to_string()); log(agg.round(6).to_string())
    CH_CAL=str(agg.index[0])
    # 配当モデルの選択: 選択期間の的中レースで、予測 log 配当と実際の log 払戻の順位相関
    prow=[]
    hitm=SEL&(D.hit.values==1)
    for t in ['hit_only','all']:
        for k in ['ridge','gbdt']:
            col=f'lp_{t}_{k}'
            r=dict(target=t, model=k, spearman_hit_races=spear(S.loc[hitm,col], np.log(D.pay.values[hitm])), n_hit=int(hitm.sum()),
                   spearman_all_races_vs_tri=spear(S.loc[SEL,col], np.log(D.tri_pay.values[SEL])))
            for Y in [2022,2023]:
                m=hitm&(years==Y); r[f'spearman_hit_{Y}']=spear(S.loc[m,col], np.log(D.pay.values[m]))
            for L in LAYERS:
                m=hitm&(layer==L); r[f'spearman_hit_{L}']=spear(S.loc[m,col], np.log(D.pay.values[m])); r[f'n_hit_{L}']=int(m.sum())
            prow.append(r)
    PM=pd.DataFrame(prow); save_csv('selection_payout_models.csv', PM); log(PM.round(4).to_string())
    best=PM.sort_values('spearman_hit_races',ascending=False).iloc[0]
    CH_PAY=(str(best.target), str(best.model))
    # 参考: 選択期間での期待値帯の並び（選択には使わない）
    pre=dict(
        frozen_at=now(),
        purpose='自信度の再設計試作（表示用）。BOXは変えない。レースは見送らない。',
        data='前回版 race_features.csv（発走前特徴量）＋前回版と同じ読み込み処理で再現した基準BOXの結果（前向き5,191R・362的中・96.59%を再現）。三連単配当は各レースの pays の平均（同着は複数）。',
        banned_inputs='オッズ・人気・発走後情報・当日馬体重は不使用。水分帯は前回版の band（発走前）。',
        periods=dict(train='2020-2023', selection='2022-2023 expanding predictions (2022<-2020-2021, 2023<-2020-2022)', evaluation='2024-01-01〜2026-12-21'),
        hit_model='ロジスティック回帰 C=0.5、前回版と同じ発走前特徴量27個（PL型確率は前回の保存特徴量に無いため不使用）',
        calibration=dict(chosen=CH_CAL, criterion='選択期間の年交差（2022で当てはめ→2023、2023で当てはめ→2022）の Brier 平均が最小', table=agg.round(6).reset_index().to_dict('records'),
                         final_fit='選ばれた方式を、選択期間2022〜2023の拡大型予測に当てはめて固定し、2020〜2023学習の最終モデルの予測に適用', min_hits_layer=MIN_HITS_LAYER),
        payout_model=dict(chosen_target=CH_PAY[0], chosen_model=CH_PAY[1], criterion='選択期間の的中レースで、予測log配当と実際のlog払戻の順位相関が最大', table=PM.round(4).to_dict('records'),
                          features=PAYF, retransform='Duan のスメアリング（選択期間の的中レースの残差で平均倍率を推定）で平均配当に戻す'),
        ev='EV = 校正済み的中確率 × 予想配当（平均） ÷ 600',
        bands='評価期間の四分位（前回版と同じ切り方）。層の中の四分位も併記。境界は評価期間内の順位で決める（表示の帯分け用で、BOXには使わない）。',
        ordering_check='期待値の四分位で実際の回収率が Q1<Q2<Q3<Q4 と並ぶか。3年それぞれでも確認。開催日ブートストラップ2,000回で Q4−Q1 の回収率差の95%区間。',
        success_rule='本命判定はしない（試作・表示用）。期待値帯が回収率の順に並び、3年とも再現し、区間が0をまたがなければ「表示に使える」とする。',
    )
    dump('preregistered.json', pre)
    log('chosen calibration', CH_CAL, 'chosen payout', CH_PAY)
    open(os.path.join(OUT,'select.log'),'w').write('\n'.join(LOG))
    sys.exit(0)
