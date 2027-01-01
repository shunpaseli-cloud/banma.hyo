"""Phase14 L: ≥4歳平場 の行だけで学習した CatBoost top3（NP_P2_base_bag と同じ入力・設定、5シード平均）。出力 layer_scores_job{k}.csv.gz"""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import train_phase2 as T
import features_phase3 as F3
from catboost import CatBoostClassifier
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
name, tr, pr = T.JOBS[job]
train = DF[(DF.date >= tr[0]) & (DF.date <= tr[1]) & (DF.layer == "≥4歳平場")]
pred = DF[(DF.date >= pr[0]) & (DF.date <= pr[1])].reset_index(drop=True)
tr_ = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
pp = PPNoP([]).fit_transform_setup(tr_)
Xtr = pp.transform(tr_).fillna(-999.0); Xp = pp.transform(pred).fillna(-999.0)
log(name, "train rows", len(tr_), "pred rows", len(pred), "features", Xtr.shape[1])
acc = []
for sd in SEEDS:
    m = CatBoostClassifier(random_seed=sd, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
    m.fit(Xtr, tr_.y_top3)
    s = m.predict_proba(Xp)[:, 1]
    acc.append(pd.Series(s).groupby(pred.rid.values).rank(pct=True).values)
    log(name, "seed", sd, "done")
out = pred[["rid", "date", "layer", "umaban"]].copy()
out["split"] = name; out["model"] = "P14_layer_only_bag"; out["score"] = np.mean(acc, axis=0)
out.to_csv(f"layer_scores_job{job}.csv.gz", index=False, compression="gzip")
log(name, "done")
