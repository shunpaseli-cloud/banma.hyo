#!/usr/bin/env python3
# 柱3: ゼロベース再学習（現行重み・スコア・順位・BOX不使用）。2023-2024学習 → 2025内部検証で選定 → 2026テスト評価
import json, ast, itertools, time, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
OUT='.'
H=pd.read_pickle('_zb_horses.pkl').copy()
B=pd.read_csv('../one_hit_vs_zero_hit_20261228/_baseline_race.csv')
RAW=[c for c in json.load(open('_raw_feature_list.json')) if c!='career_fs_mean']
H['year']=H.date.str[:4].astype(int)
H['y']=H.placed.astype(int)
H=H.sort_values(['rid','umaban']).reset_index(drop=True)

REL=[c for c in RAW if c+'__z' in H.columns]
SETS={
 'raw': RAW,
 'raw+rel': RAW + [c+'__z' for c in REL] + [c+'__rp' for c in REL],
 'rel_only': [c+'__z' for c in REL] + [c+'__rp' for c in REL] + ['field','race_no','moisture','is_le3','is_graded'],
}
# 着順スコア（回帰ターゲット）: 完走は 1-(f-1)/(n-1)、中止・失格は0
fin=H.finish.values.astype(float); n=H.field.values.astype(float)
fs=1-(fin-1)/np.maximum(n-1,1)
fs[~np.isfinite(fin) | (fin<1)]=0.0
H['fs_target']=fs

tr2324=(H.year<=2024).values; tr2325=(H.year<=2025).values
def design(cols, train_mask):
    X=H[cols].astype(float).copy()
    med=X[train_mask].median()
    miss=X.isna()
    X=X.fillna(med).fillna(0.0)
    # 線形用: 標準化（学習期間の平均・SD）
    mu=X[train_mask].mean(); sd=X[train_mask].std().replace(0,1)
    Z=(X-mu)/sd
    ind=[c for c in cols if miss[c][train_mask].mean()>0.005]
    for c in ind: Z[c+'__miss']=miss[c].astype(float)
    return X.values, Z.values

# レース評価
pays={r:[ (set(c),y) for c,y in ast.literal_eval(p)] for r,p in zip(B.rid,B.pays)}
race_order=B.rid.tolist()
H['ridx']=H.rid.map({r:i for i,r in enumerate(race_order)})
def evaluate(score):
    df=pd.DataFrame({'ridx':H.ridx.values,'u':H.umaban.values,'s':score})
    df=df.sort_values(['ridx','s','u'],ascending=[True,False,True])
    top=df.groupby('ridx').head(3)
    boxes=top.groupby('ridx').u.apply(lambda s: frozenset(s))
    hit=np.zeros(len(race_order),int); pay=np.zeros(len(race_order)); kp=np.zeros(len(race_order),int)
    placed=H[H.placed].groupby('ridx').umaban.apply(set)
    for i,bx in boxes.items():
        pay[i]=sum(y for c,y in pays[race_order[i]] if c==bx)
        hit[i]=int(pay[i]>0)
        kp[i]=len(set(bx)&placed.get(i,set()))
    boxstr=boxes.apply(lambda b:'-'.join(map(str,sorted(b))))
    return pd.DataFrame({'rid':race_order,'hit':hit,'pay':pay,'k':kp,'box':boxstr.values})

configs=[]
for sname in SETS:
    for C in [0.01,0.1,1.0]:
        configs.append(dict(name=f'logit_{sname}_C{C}',kind='logit',set=sname,p=C))
    for a in [1.0,10.0,100.0]:
        configs.append(dict(name=f'ridge_{sname}_a{a}',kind='ridge',set=sname,p=a))
    for lr,lv,ml in [(0.05,31,50),(0.05,15,100),(0.03,31,200)]:
        configs.append(dict(name=f'hgbclf_{sname}_lr{lr}_lv{lv}_ml{ml}',kind='hgbclf',set=sname,p=(lr,lv,ml)))
        configs.append(dict(name=f'hgbreg_{sname}_lr{lr}_lv{lv}_ml{ml}',kind='hgbreg',set=sname,p=(lr,lv,ml)))

def fit_predict(cfg, train_mask):
    cols=SETS[cfg['set']]
    X,Z=design(cols, train_mask)
    k=cfg['kind']
    if k=='logit':
        m=LogisticRegression(C=cfg['p'],max_iter=3000).fit(Z[train_mask],H.y.values[train_mask]); return m.predict_proba(Z)[:,1], m
    if k=='ridge':
        m=Ridge(alpha=cfg['p']).fit(Z[train_mask],H.fs_target.values[train_mask]); return m.predict(Z), m
    lr,lv,ml=cfg['p']
    if k=='hgbclf':
        m=HistGradientBoostingClassifier(learning_rate=lr,max_leaf_nodes=lv,min_samples_leaf=ml,max_iter=400,l2_regularization=1.0,early_stopping=False,random_state=0).fit(X[train_mask],H.y.values[train_mask]); return m.predict_proba(X)[:,1], m
    if k=='hgbreg':
        m=HistGradientBoostingRegressor(learning_rate=lr,max_leaf_nodes=lv,min_samples_leaf=ml,max_iter=400,l2_regularization=1.0,early_stopping=False,random_state=0).fit(X[train_mask],H.fs_target.values[train_mask]); return m.predict(X), m

if __name__=='__main__':
    res=[]; preds={}
    for cfg in configs:
        t=time.time()
        s,_=fit_predict(cfg,tr2324)
        E=evaluate(s); preds[cfg['name']]=s
        E['date']=B.date.values; E['year']=E.date.str[:4].astype(int)
        v=E[E.year==2025]
        res.append(dict(cfg, val_hits=int(v.hit.sum()), val_roi=v.pay.sum()/(600*len(v))*100, val_zero=int((v.k==0).sum()), sec=time.time()-t))
        print(cfg['name'], res[-1]['val_hits'], round(res[-1]['val_roi'],2), round(time.time()-t,1), flush=True)
    R=pd.DataFrame(res).sort_values(['val_hits','val_roi'],ascending=False)
    R.to_csv('p3_model_selection_2025.csv',index=False)
    np.savez('p3_preds_train2324.npz', **preds)
    print(R[['name','val_hits','val_roi','val_zero']].to_string())
