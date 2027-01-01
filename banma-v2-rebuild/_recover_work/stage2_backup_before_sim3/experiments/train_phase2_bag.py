"""Phase 2: シード平均（seed bagging）候補
P2_base_bag      : CatBoost top3, Phase1特徴, seeds 42/7/123/2024/99 のレース内順位平均
P2_rank_feat_bag : CatBoost YetiRank, 追加特徴込み, 同5シード平均
P2_layer_feat_bag: 層別分離 CatBoost top3, 追加特徴込み, 同5シード平均
"""
import time
import numpy as np
import pandas as pd
import train_phase2 as T

SEEDS = [42, 7, 123, 2024, 99]
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

def fit_pred_seed(kind, train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = T.PP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    Xp = pp.transform(pred).fillna(-999.0)
    if kind == "top3":
        m = T.CatBoostClassifier(random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
        m.fit(Xtr, tr.y_top3)
        return m.predict_proba(Xp)[:, 1]
    gid = pd.factorize(tr.rid)[0]
    m = T.CatBoostRanker(loss_function="YetiRank", random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
    m.fit(Xtr, tr.y_rel, group_id=gid)
    return m.predict(Xp)

def layer_seed(train, pred, extra, seed):
    pred = pred.reset_index(drop=True)
    out = np.full(len(pred), np.nan)
    for L in T.LAYERS:
        trL = train[train.layer == L]
        idx = np.where(pred.layer.values == L)[0]
        if len(idx) == 0:
            continue
        src = train if trL.rid.nunique() < 50 else trL
        out[idx] = fit_pred_seed("top3", src, pred.iloc[idx], extra, seed)
    return out

def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values

rows = []
for name, tr, pr in T.JOBS:
    train, pred = T.P(*tr), T.P(*pr)
    pred = pred.reset_index(drop=True)
    acc = {"P2_base_bag": [], "P2_rank_feat_bag": [], "P2_layer_feat_bag": []}
    for sd in SEEDS:
        acc["P2_base_bag"].append(rp(pred, fit_pred_seed("top3", train, pred, [], sd)))
        acc["P2_rank_feat_bag"].append(rp(pred, fit_pred_seed("rank", train, pred, T.NEW, sd)))
        acc["P2_layer_feat_bag"].append(rp(pred, layer_seed(train, pred, T.NEW, sd)))
    for c, lst in acc.items():
        t = pred[["rid", "date", "layer", "umaban"]].copy()
        t["split"] = name
        t["model"] = c
        t["score"] = np.mean(lst, axis=0)
        rows.append(t)
    log(name, "done")
pd.concat(rows, ignore_index=True).to_csv(T.OUT / "phase2_bag_scores.csv.gz", index=False, compression="gzip")
log("all done")
