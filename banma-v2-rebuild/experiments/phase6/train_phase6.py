"""Phase 6: 候補 B / A21 / A20 の学習（P4 と同じモデル構成・設定・シード）
usage: python3 train_phase6.py <B|A21|A20>
出力: experiments/phase6/phase6_scores_<cand>.csv.gz（新規）
"""
import sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import train_phase2 as T
import features_phase3 as F3

cand = sys.argv[1]
START = {"B": "2023-01-01", "A21": "2021-01-01", "A20": "2020-01-01"}[cand]
SEEDS = [42, 7, 123, 2024, 99]
P6 = "/home/workdir/banma-v2-rebuild/experiments/phase6/"
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

DF = pd.read_pickle(P6 + "feat_ext_hist_v2.pkl")
P2NEW = list(T.NEW)
P3NEW = list(F3.P3_FEATURES)

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

def fit_pred_seed(kind, train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPNoP(extra).fit_transform_setup(tr)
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

rows = []
out = P6 + f"phase6_scores_{cand}.csv.gz"
for name, tr, pr in T.JOBS:
    train, pred = P(max(tr[0], START), tr[1]), P(*pr)
    pred = pred.reset_index(drop=True)
    base = pred[["rid", "date", "layer", "umaban"]].copy()
    base["split"] = name
    t = base.copy(); t["model"] = "NP_P2_base"; t["score"] = fit_pred_seed("top3", train, pred, [], 42); rows.append(t)
    for c, kind, extra in [("NP_P2_base_bag", "top3", []), ("NP_P2_rank_feat_bag", "rank", P2NEW), ("NP_P3_rank_bag", "rank", P2NEW + P3NEW)]:
        acc = [rp(pred, fit_pred_seed(kind, train, pred, extra, sd)) for sd in SEEDS]
        t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    log(cand, name, "done", "train", train.date.min(), train.date.max(), "rows", len(train), "races", train.rid.nunique())
    pd.concat(rows, ignore_index=True).to_csv(out, index=False, compression="gzip")
log("all done")
