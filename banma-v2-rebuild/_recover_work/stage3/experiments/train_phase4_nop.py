"""Phase 4: p_* とその派生列を除去して作り直し（CatBoost 2スレッド、Phase 2 と同一設定・同一シード）
出力: outputs/phase4_nop_scores.csv.gz
  NP_P2_base        : CatBoost top3, Phase1特徴（p_*除去）, seed 42
  NP_P2_base_bag    : 同 5シードのレース内順位平均
  NP_P2_rank_feat_bag: CatBoost YetiRank, Phase1特徴+Phase2追加特徴（p_*除去）, 5シード平均
  NP_P3_rank_bag    : CatBoost YetiRank, Phase1特徴+Phase2追加特徴+Phase3追加特徴（p_*除去）, 5シード平均
"""
import time
import numpy as np
import pandas as pd
import train_phase2 as T
import features_phase3 as F3

SEEDS = [42, 7, 123, 2024, 99]
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

DF = F3.load_phase3_table()
P2NEW = list(T.NEW)
P3NEW = list(F3.P3_FEATURES)
assert not any(c.startswith("p_") or c.startswith("pair") for c in P2NEW + P3NEW)

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

def fit_pred_seed(kind, train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPNoP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    Xp = pp.transform(pred).fillna(-999.0)
    if seed == SEEDS[0] and kind == "top3" and not extra:
        bad = [c for c in Xtr.columns if c.startswith("p_") or c.startswith("pair")]
        assert not bad, bad
        log("n features", Xtr.shape[1])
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

rows = []
for name, tr, pr in T.JOBS:
    train, pred = P(*tr), P(*pr)
    pred = pred.reset_index(drop=True)
    base = pred[["rid", "date", "layer", "umaban"]].copy()
    base["split"] = name
    t = base.copy(); t["model"] = "NP_P2_base"; t["score"] = fit_pred_seed("top3", train, pred, [], 42); rows.append(t)
    for c, kind, extra in [("NP_P2_base_bag", "top3", []), ("NP_P2_rank_feat_bag", "rank", P2NEW), ("NP_P3_rank_bag", "rank", P2NEW + P3NEW)]:
        acc = [rp(pred, fit_pred_seed(kind, train, pred, extra, sd)) for sd in SEEDS]
        t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    log(name, "done")
    pd.concat(rows, ignore_index=True).to_csv(T.OUT / "phase4_nop_scores.csv.gz", index=False, compression="gzip")
log("all done")
