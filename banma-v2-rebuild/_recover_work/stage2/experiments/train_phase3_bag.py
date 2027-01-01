"""Phase 3: シード平均モデルの学習（2スレッド固定）
P3_top3_bag : CatBoost top3, Phase1特徴 + Phase2追加特徴 + Phase3追加特徴, 5シードのレース内順位平均
P3_rank_bag : CatBoost YetiRank, 同特徴, 5シード平均
P3_top3nf_bag: CatBoost top3, Phase1特徴 + Phase3追加特徴（Phase2追加特徴なし）, 5シード平均
"""
import sys
import time
import numpy as np
import pandas as pd
import train_phase2 as T
import features_phase3 as F3

SEEDS = [42, 7, 123, 2024, 99]
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DF = F3.load_phase3_table()
P2NEW = list(T.NEW)
P3NEW = list(F3.P3_FEATURES)
log("table", DF.shape, "p2new", len(P2NEW), "p3new", len(P3NEW))

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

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

def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values

SPECS = {
    "P3_top3_bag": ("top3", P2NEW + P3NEW),
    "P3_rank_bag": ("rank", P2NEW + P3NEW),
    "P3_top3nf_bag": ("top3", P3NEW),
}

rows = []
for name, tr, pr in T.JOBS:
    train, pred = P(*tr), P(*pr)
    pred = pred.reset_index(drop=True)
    for c, (kind, extra) in SPECS.items():
        acc = [rp(pred, fit_pred_seed(kind, train, pred, extra, sd)) for sd in SEEDS]
        t = pred[["rid", "date", "layer", "umaban"]].copy()
        t["split"] = name
        t["model"] = c
        t["score"] = np.mean(acc, axis=0)
        rows.append(t)
    log(name, "done")
pd.concat(rows, ignore_index=True).to_csv(T.OUT / "phase3_bag_scores.csv.gz", index=False, compression="gzip")
log("all done")
