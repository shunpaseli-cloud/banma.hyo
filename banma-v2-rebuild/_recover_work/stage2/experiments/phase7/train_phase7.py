"""Phase 7: 血統43列を加えた候補 A の学習（P4 と同じモデル構成・設定・シード）
usage: python train_phase7.py <job_index>
出力（新規）: experiments/phase7/phase7_scores_A_job<idx>.csv.gz
"""
import sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import train_phase2 as T
import features_phase3 as F3

ji = int(sys.argv[1])
SEEDS = [42, 7, 123, 2024, 99]
P7 = "/home/workdir/banma-v2-rebuild/experiments/phase7/"
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

DF = pd.read_pickle(P7 + "feat_pedigree.pkl")
PED = [c for c in DF.columns if c.startswith("ped_")]
assert len(PED) == 43, len(PED)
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

name, tr, pr = T.JOBS[ji]
train, pred = P(*tr), P(*pr)
pred = pred.reset_index(drop=True)
base = pred[["rid", "date", "layer", "umaban"]].copy()
base["split"] = name
rows = []
out = P7 + f"phase7_scores_A_job{ji}.csv.gz"
t = base.copy(); t["model"] = "NP_P2_base"; t["score"] = fit_pred_seed("top3", train, pred, PED, 42); rows.append(t)
log(name, "NP_P2_base done")
for c, kind, extra in [("NP_P2_base_bag", "top3", PED), ("NP_P2_rank_feat_bag", "rank", P2NEW + PED), ("NP_P3_rank_bag", "rank", P2NEW + P3NEW + PED)]:
    acc = []
    for sd in SEEDS:
        acc.append(rp(pred, fit_pred_seed(kind, train, pred, extra, sd)))
        log(name, c, "seed", sd, "done")
    t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    pd.concat(rows, ignore_index=True).to_csv(out, index=False, compression="gzip")
log(name, "done", "train", train.date.min(), train.date.max(), "rows", len(train), "races", train.rid.nunique())
