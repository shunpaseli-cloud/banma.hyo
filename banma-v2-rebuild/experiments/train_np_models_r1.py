#!/usr/bin/env python3
# 復旧版: NP_P2_base_bag / NP_P2_rank_feat_bag / NP_P3_rank_bag（CatBoost, 5 seeds, ≤2 threads）
# usage: train_np_models_r1.py MODEL TRAIN_START TRAIN_END PRED_START PRED_END OUTDIR
import sys, json, os, numpy as np, pandas as pd
from catboost import CatBoostClassifier, CatBoostRanker, Pool
model, ts, te, ps, pe, outdir = sys.argv[1:7]
FEAT='/workspace/banma-v2-rebuild/data/features_r2.pkl'; FL=json.load(open('/workspace/banma-v2-rebuild/data/feature_lists_r2.json'))
SEEDS=[42,7,123,2024,99]
H=pd.read_pickle(FEAT)
feats = FL['base'] if model=='NP_P2_base_bag' else FL['base']+FL['rank']
tr=H[(H.date>=ts)&(H.date<=te)&H.top3.notna()].copy()
pr=H[(H.date>=ps)&(H.date<=pe)].copy()
bw_mean=tr.bw_prev.mean()
for df in (tr,pr):
    for c in ['bw_prev','rk_bw_prev','dm_bw_prev']:
        if c in df: df[c]=df[c].fillna(bw_mean if c=='bw_prev' else (0.5 if c.startswith('rk_') else 0.0))
os.makedirs(outdir, exist_ok=True)
tr=tr.sort_values(['rid','horse_no']); pr=pr.sort_values(['rid','horse_no'])
preds=[]
for s in SEEDS:
    if model=='NP_P3_rank_bag':
        m=CatBoostRanker(loss_function='YetiRank',iterations=800,learning_rate=0.05,depth=6,random_seed=s,thread_count=2,verbose=0)
        m.fit(Pool(tr[feats],label=tr.rel,group_id=tr.rid))
        p=m.predict(Pool(pr[feats],group_id=pr.rid))
    else:
        m=CatBoostClassifier(loss_function='Logloss',iterations=800,learning_rate=0.05,depth=6,random_seed=s,thread_count=2,verbose=0)
        m.fit(tr[feats],tr.top3.astype(int))
        p=m.predict_proba(pr[feats])[:,1]
    m.save_model(f'{outdir}/{model}_seed{s}.cbm'); preds.append(p)
pr['score']=np.mean(preds,axis=0)
pr[['rid','date','race_no','horse_no','name','layer','score']].to_csv(f'{outdir}/pred_{model}.csv',index=False)
json.dump(dict(model=model,train=[ts,te],pred=[ps,pe],n_train=len(tr),n_pred=len(pr),n_feats=len(feats),bw_prev_train_mean=bw_mean,seeds=SEEDS),open(f'{outdir}/meta_{model}.json','w'),ensure_ascii=False,indent=1)
print(model,'done',len(tr),len(pr))
