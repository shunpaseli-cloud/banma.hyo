"""Phase 5 (≤3歳): 払戻重み付き top3 CatBoost（P5_payw_bag）と盲点特徴量追加版（P5_paywbs_bag）
事前登録: reports/phase5_preregistration.md
第4ラウンド: 2歳のみレースだけで学習する P5_age2_bag（重みなし、192列）
出力: outputs/phase5y_age2_scores.csv.gz
"""
import time
import numpy as np
import pandas as pd
import train_phase2 as T
import features_phase3 as F3
import eval_harness as E
import features_phase5_young as F5

SEEDS = [42, 7, 123, 2024, 99]
t0 = time.time()

def log(*a):
    print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

RECENT = ["prev_finish", "prev_fin_eff", "prev_finish_ratio", "prev_fs", "prev_bad", "prev_dnf", "last5_n", "last5_fs_mean",
          "last5_fs_std", "win_streak", "top3_streak", "form_slope", "win_rate_10"] + \
         [c + s for c in ["prev_fs", "last5_fs_mean", "win_rate_10", "form_slope", "prev_finish_ratio", "top3_streak"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

DF = F3.load_phase3_table()
DF["age2race"] = DF.groupby("rid").age.transform("max") <= 2
DF = DF[DF.age2race]
races = E.load_races()
races["tri"] = races.pays_parsed.apply(lambda p: max([v for _, v in p]) if p else np.nan)
TRI = races.set_index("rid").tri

def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]

def weights(tr):
    tri = tr.rid.map(TRI).astype(float)
    med = float(TRI[TRI.index.isin(tr.rid.unique())].median())
    w = np.sqrt(tri / med).clip(0.25, 4.0).fillna(1.0)
    return np.where(tr.y_top3.values == 1, w.values, 1.0)

def fit_pred(train, pred, extra, seed):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PPNoP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    Xp = pp.transform(pred).fillna(-999.0)
    bad = [c for c in Xtr.columns if c.startswith("p_") or c.startswith("pair")]
    assert not bad, bad
    if seed == SEEDS[0]:
        log("n features", Xtr.shape[1])
    m = T.CatBoostClassifier(random_seed=seed, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
    m.fit(Xtr, tr.y_top3)
    return m.predict_proba(Xp)[:, 1]

def rp(pred, s):
    return pd.Series(s).groupby(pred.rid.values).rank(pct=True).values

rows = []
for name, tr, pr in T.JOBS:
    train, pred = P(*tr), P(*pr)
    pred = pred.reset_index(drop=True)
    base = pred[["rid", "date", "layer", "umaban"]].copy()
    base["split"] = name
    if train.rid.nunique() < 50 or len(pred) == 0:
        log(name, "skip", train.rid.nunique(), len(pred)); continue
    log(name, "train races", train.rid.nunique(), "pred races", pred.rid.nunique())
    for c, extra in [("P5_age2_bag", [])]:
        acc = [rp(pred, fit_pred(train, pred, extra, sd)) for sd in SEEDS]
        t = base.copy(); t["model"] = c; t["score"] = np.mean(acc, axis=0); rows.append(t)
    log(name, "done")
    pd.concat(rows, ignore_index=True).to_csv(T.OUT / "phase5y_age2_scores.csv.gz", index=False, compression="gzip")
log("all done")
