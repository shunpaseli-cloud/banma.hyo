#!/usr/bin/env python3
# 柱3: ゼロベース再学習（現行重み・スコア・順位・BOXは学習入力に不使用）。
# 2023-2024学習 → 2025内部検証で選定 → 2026テスト評価。展開版（2023-2025学習→2026）とウォークフォワードOOFも作成。
import json, ast, time, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier, RandomForestRegressor
H=pd.read_pickle('_zb_horses.pkl').copy()
B=pd.read_csv('../one_hit_vs_zero_hit_20261228/_baseline_race.csv')
RAW=[c for c in json.load(open('_raw_feature_list.json')) if c!='career_fs_mean']
H['year']=H.date.str[:4].astype(int); H['y']=H.placed.astype(int)
H=H.sort_values(['rid','umaban']).reset_index(drop=True)
REL=[c for c in RAW if c+'__z' in H.columns]
SETS={'raw':RAW,
      'raw+rel':RAW+[c+'__z' for c in REL]+[c+'__rp' for c in REL],
      'rel_only':[c+'__z' for c in REL]+[c+'__rp' for c in REL]+['field','race_no','moisture','is_le3','is_graded']}
fin=H.finish.values.astype(float); n=H.field.values.astype(float)
fs=1-(fin-1)/np.maximum(n-1,1); fs[~np.isfinite(fin)|(fin<1)]=0.0
H['fs_target']=fs
yr=H.year.values
pays={r:[(set(c),y) for c,y in ast.literal_eval(p)] for r,p in zip(B.rid,B.pays)}
race_order=B.rid.tolist(); ridx_of={r:i for i,r in enumerate(race_order)}
H['ridx']=H.rid.map(ridx_of)
placed_sets=H[H.placed].groupby('ridx').umaban.apply(set).to_dict()
NR=len(race_order)
def evaluate(score):
    df=pd.DataFrame({'ridx':H.ridx.values,'u':H.umaban.values,'s':score}).sort_values(['ridx','s','u'],ascending=[True,False,True])
    top3=df.groupby('ridx').u.apply(list)
    hit=np.zeros(NR,int); pay=np.zeros(NR); kp=np.zeros(NR,int); box=['']*NR
    for i,lst in top3.items():
        bx=set(lst[:3]); box[i]='-'.join(map(str,sorted(bx)))
        pay[i]=sum(y for c,y in pays[race_order[i]] if c==bx); hit[i]=int(pay[i]>0)
        kp[i]=len(bx & placed_sets.get(i,set()))
    return pd.DataFrame({'rid':race_order,'hit':hit,'pay':pay,'k':kp,'box':box})

_design={}
def design(sname, train_mask):
    key=(sname, train_mask.tobytes())
    if key in _design: return _design[key]
    cols=SETS[sname]
    X=H[cols].astype(float).copy()
    med=X[train_mask].median(); miss=X.isna()
    X=X.fillna(med).fillna(0.0)
    mu=X[train_mask].mean(); sd=X[train_mask].std().replace(0,1)
    Z=(X-mu)/sd
    for c in cols:
        if miss[c][train_mask].mean()>0.005: Z[c+'__miss']=miss[c].astype(float)
    _design[key]=(np.ascontiguousarray(X.values), np.ascontiguousarray(Z.values), list(X.columns), list(Z.columns))
    return _design[key]

def fit_predict(cfg, train_mask):
    X,Z,xc,zc=design(cfg['set'], train_mask)
    k=cfg['kind']
    if k=='logit':
        m=LogisticRegression(C=cfg['p'],max_iter=3000).fit(Z[train_mask],H.y.values[train_mask]); return m.predict_proba(Z)[:,1], m, zc
    if k=='ridge':
        m=Ridge(alpha=cfg['p']).fit(Z[train_mask],H.fs_target.values[train_mask]); return m.predict(Z), m, zc
    if k=='hgbclf':
        m=HistGradientBoostingClassifier(learning_rate=0.06,max_leaf_nodes=31,min_samples_leaf=50,max_iter=cfg['p'],l2_regularization=1.0,early_stopping=False,random_state=0).fit(X[train_mask],H.y.values[train_mask]); return m.predict_proba(X)[:,1], m, xc
    if k=='hgbreg':
        m=HistGradientBoostingRegressor(learning_rate=0.06,max_leaf_nodes=31,min_samples_leaf=50,max_iter=cfg['p'],l2_regularization=1.0,early_stopping=False,random_state=0).fit(X[train_mask],H.fs_target.values[train_mask]); return m.predict(X), m, xc
    if k=='rfclf':
        m=RandomForestClassifier(n_estimators=300,max_depth=cfg['p'],min_samples_leaf=20,n_jobs=-1,random_state=0).fit(X[train_mask],H.y.values[train_mask]); return m.predict_proba(X)[:,1], m, xc
    if k=='rfreg':
        m=RandomForestRegressor(n_estimators=300,max_depth=cfg['p'],min_samples_leaf=20,n_jobs=-1,random_state=0).fit(X[train_mask],H.fs_target.values[train_mask]); return m.predict(X), m, xc

configs=[]
for s in SETS:
    for C in [0.01,0.1,1.0]: configs.append(dict(name=f'logit_{s}_C{C}',kind='logit',set=s,p=C))
    for a in [1.0,10.0,100.0]: configs.append(dict(name=f'ridge_{s}_a{a}',kind='ridge',set=s,p=a))
    for it in [100,200]:
        configs.append(dict(name=f'hgbclf_{s}_it{it}',kind='hgbclf',set=s,p=it))
        configs.append(dict(name=f'hgbreg_{s}_it{it}',kind='hgbreg',set=s,p=it))
    for d in [6,10]:
        configs.append(dict(name=f'rfclf_{s}_d{d}',kind='rfclf',set=s,p=d))
        configs.append(dict(name=f'rfreg_{s}_d{d}',kind='rfreg',set=s,p=d))

def rank_in_race(s):
    return pd.Series(s).groupby(H.ridx.values).rank(pct=True).values

if __name__=='__main__':
    tr2324=yr<=2024
    res=[]; preds={}
    for cfg in configs:
        t=time.time()
        s,_,_=fit_predict(cfg,tr2324)
        E=evaluate(s); preds[cfg['name']]=s
        E['year']=B.date.str[:4].astype(int).values
        v=E[E.year==2025]
        res.append(dict(cfg,val_hits=int(v.hit.sum()),val_roi=v.pay.sum()/(600*len(v))*100,val_zero=int((v.k==0).sum()),sec=round(time.time()-t,1)))
        print(cfg['name'],res[-1]['val_hits'],round(res[-1]['val_roi'],2),res[-1]['sec'],flush=True)
    R=pd.DataFrame(res)
    # アンサンブル: 最良線形 と 最良非線形 のレース内順位平均
    lin=R[R.kind.isin(['logit','ridge'])].sort_values(['val_hits','val_roi'],ascending=False).iloc[0]
    nl=R[~R.kind.isin(['logit','ridge'])].sort_values(['val_hits','val_roi'],ascending=False).iloc[0]
    ens=rank_in_race(preds[lin['name']])+rank_in_race(preds[nl['name']])
    E=evaluate(ens); E['year']=B.date.str[:4].astype(int).values; v=E[E.year==2025]
    preds['ens_bestlin_bestnl']=ens
    R=pd.concat([R,pd.DataFrame([dict(name='ens_bestlin_bestnl',kind='ens',set=f"{lin['name']}+{nl['name']}",p=np.nan,val_hits=int(v.hit.sum()),val_roi=v.pay.sum()/(600*len(v))*100,val_zero=int((v.k==0).sum()))])],ignore_index=True)
    R=R.sort_values(['val_hits','val_roi'],ascending=False)
    R.to_csv('p3_model_selection_2025.csv',index=False)
    np.savez('p3_preds_train2324.npz',**preds)
    json.dump({'best_lin':lin['name'],'best_nl':nl['name']},open('p3_ens_members.json','w'))
    print(R[['name','val_hits','val_roi','val_zero']].to_string())
