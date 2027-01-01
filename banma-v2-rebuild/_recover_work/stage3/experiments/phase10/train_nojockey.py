"""Phase 10 H9-3: 騎手複勝率とその派生列を除いた P4 相当（NP_blend）の学習し直し
usage: train_nojockey.py <job_index> [noj|full]
出力（新規のみ）: experiments/phase10/noj_scores_job<idx>_<mode>.csv.gz
"""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import train_phase2 as T
import features_phase3 as F3

IDX = int(sys.argv[1]); MODE = sys.argv[2] if len(sys.argv) > 2 else "noj"
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase10/"
SEEDS = [42, 7, 123, 2024, 99]
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]
JDROP = ["j_top3_sh"] + ["j_top3_sh" + s for s in ("__z", "__rp", "__dm", "__gap")] if MODE == "noj" else []

class PPX(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP + JDROP if c in X.columns])

DF = F3.load_phase3_table()
P2NEW = list(T.NEW)

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

def fit_pred_seed(kind, train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPX(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    Xp = pp.transform(pred).fillna(-999.0)
    if seed == SEEDS[0]:
        bad = [c for c in Xtr.columns if c.startswith("p_") or c.startswith("pair")]
        assert not bad, bad
        left = [c for c in Xtr.columns if c in JDROP]
        assert not left, left
        log(kind, "n features", Xtr.shape[1], "j_cols", [c for c in Xtr.columns if c.startswith("j")])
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

name, tr, pr = T.JOBS[IDX]
train, pred = P(*tr), P(*pr)
pred = pred.reset_index(drop=True)
base = pred[["rid", "date", "layer", "umaban"]].copy()
base["split"] = name
rows = []
for c, kind, extra in [("NP_P2_base_bag", "top3", []), ("NP_P2_rank_feat_bag", "rank", P2NEW)]:
    acc = []
    for sd in SEEDS:
        acc.append(rp(pred, fit_pred_seed(kind, train, pred, extra, sd)))
        log(name, c, "seed", sd, "done")
    t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    pd.concat(rows, ignore_index=True).to_csv(OUT + f"noj_scores_job{IDX}_{MODE}.csv.gz", index=False, compression="gzip")
log(name, "done")
