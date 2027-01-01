"""Phase12: 目的関数を変えたモデル（P4 と同じ特徴量・同じ設定・5シード平均）
  P12_qsm_bag : CatBoost QuerySoftMax, P3 特徴量（NP_P3_rank_bag と同じ入力）, 勝ち馬=1 他=0
  P12_win_bag : CatBoost Logloss（勝ち馬かどうか）, P3 特徴量
  P12_pl_bag  : CatBoost QuerySoftMax, Phase1 特徴量（NP_P2_base_bag と同じ入力）, 3着内=1
出力: loss_scores_job{k}.csv.gz
"""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import train_phase2 as T
import features_phase3 as F3
from catboost import CatBoostClassifier, CatBoostRanker

SEEDS = [42, 7, 123, 2024, 99]
job = int(sys.argv[1])
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)
DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]
class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])
DF = F3.load_phase3_table()
P2NEW = list(T.NEW); P3NEW = list(F3.P3_FEATURES)

def P(s, e): return DF[(DF.date >= s) & (DF.date <= e)]

def fit_pred(kind, train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPNoP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0); Xp = pp.transform(pred).fillna(-999.0)
    if kind == "win":
        m = CatBoostClassifier(random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
        m.fit(Xtr, (tr.finish == 1).astype(int))
        return m.predict_proba(Xp)[:, 1]
    gid = pd.factorize(tr.rid)[0]
    y = (tr.finish == 1).astype(int) if kind == "qsm_win" else tr.y_top3
    m = CatBoostRanker(loss_function="QuerySoftMax", random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
    m.fit(Xtr, y, group_id=gid)
    return m.predict(Xp)

def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values

name, tr, pr = T.JOBS[job]
train, pred = P(*tr), P(*pr)
pred = pred.reset_index(drop=True)
base = pred[["rid", "date", "layer", "umaban"]].copy(); base["split"] = name
rows = []
for c, kind, extra in [("P12_qsm_bag", "qsm_win", P2NEW + P3NEW), ("P12_win_bag", "win", P2NEW + P3NEW), ("P12_pl_bag", "qsm_top3", [])]:
    acc = []
    for sd in SEEDS:
        acc.append(rp(pred, fit_pred(kind, train, pred, extra, sd)))
        log(name, c, "seed", sd, "done")
    t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    pd.concat(rows, ignore_index=True).to_csv(f"loss_scores_job{job}.csv.gz", index=False, compression="gzip")
log(name, "done")
