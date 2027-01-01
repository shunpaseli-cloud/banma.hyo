"""Phase 4: タイム系・減量幅を加えた YetiRank 5シード平均（p_* 除去、2スレッド）
NP_P3_rank_time_bag
補正係数は各ジョブの学習期間だけで推定する。
"""
import json
import time
import numpy as np
import pandas as pd
import train_phase2 as T
import features_phase3 as F3
import features as F
import features_phase4_time as T4
SEEDS = [42, 7, 123, 2024, 99]
DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

t0 = time.time()
def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DF = F3.load_phase3_table()
Z = pd.read_pickle(F.F_ZB)[["rid", "umaban", "horse"]]
DF = DF.merge(Z, on=["rid", "umaban"], how="left")
DF = DF.merge(T4.reduction_table(), on=["rid", "umaban"], how="left")
hist = T4.load_history()
extra = list(T.NEW) + list(F3.P3_FEATURES) + list(T4.TIME_FEATURES)
coef_log = {}

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

def build(train_range, part, coef):
    part = part.copy()
    f = T4.history_features(part[["rid", "date", "horse"]], hist, coef)
    for c in f.columns:
        part[c] = f[c].values
    part = T4.add_relative(part)
    return part

def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values

rows = []
for name, tr, pr in T.JOBS:
    coef, n = T4.fit_adjustment(hist, *tr)
    coef_log[name] = dict(train=list(tr), coef=[float(c) for c in coef], n=int(n))
    train = build(tr, P(*tr), coef)
    pred = build(tr, P(*pr), coef).reset_index(drop=True)
    acc = []
    for sd in SEEDS:
        trs = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
        pp = PPNoP(extra).fit_transform_setup(trs)
        Xtr = pp.transform(trs).fillna(-999.0)
        Xp = pp.transform(pred).fillna(-999.0)
        bad = [c for c in Xtr.columns if c.startswith("p_") or c.startswith("pair")]
        assert not bad, bad
        gid = pd.factorize(trs.rid)[0]
        m = T.CatBoostRanker(loss_function="YetiRank", random_seed=sd, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
        m.fit(Xtr, trs.y_rel, group_id=gid)
        acc.append(rp(pred, m.predict(Xp)))
    t = pred[["rid", "date", "layer", "umaban"]].copy()
    t["split"] = name
    t["model"] = "NP_P3_rank_time_bag"
    t["score"] = np.mean(acc, axis=0)
    rows.append(t)
    log(name, "done", "features", Xtr.shape[1])
    pd.concat(rows, ignore_index=True).to_csv(T.OUT / "phase4_time_scores.csv.gz", index=False, compression="gzip")
(T.OUT / "phase4_time_adjustment_coef.json").write_text(json.dumps(coef_log, ensure_ascii=False, indent=1))
log("all done")
