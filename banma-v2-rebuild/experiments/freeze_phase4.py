"""Phase 4: 固定候補の最終学習（2023年1月2日〜2026年12月21日で学習）と保存
固定候補 P4_layer_rule は、前向き期間に適用する分割（Split 2、選別2026年前半）で全層 NP_blend だったため、
NP_blend = NP_P2_base_bag と NP_P2_rank_feat_bag のレース内順位百分位の等重み平均。
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
import train_phase2 as T
import features_phase3 as F3

OUTD = Path("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate")
OUTD.mkdir(parents=True, exist_ok=True)
SEEDS = [42, 7, 123, 2024, 99]
DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]

class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])

DF = F3.load_phase3_table()
train = DF[(DF.date >= "2023-01-01") & (DF.date <= "2026-12-21")].sort_values(["rid", "umaban"]).reset_index(drop=True)
meta = {"train_start": "2023-01-02", "train_end": "2026-12-21", "seeds": SEEDS, "threads": 2, "cfg": T.CFG, "dropped": DROP, "models": {}}
for name, kind, extra in [("NP_P2_base_bag", "top3", []), ("NP_P2_rank_feat_bag", "rank", list(T.NEW))]:
    pp = PPNoP(extra).fit_transform_setup(train)
    X = pp.transform(train).fillna(-999.0)
    import pickle
    with open(OUTD / f"{name}_preprocessor.pkl", "wb") as f:
        pickle.dump({"pp": pp, "extra": extra, "columns": list(X.columns)}, f)
    for sd in SEEDS:
        if kind == "top3":
            m = T.CatBoostClassifier(random_seed=sd, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
            m.fit(X, train.y_top3)
        else:
            m = T.CatBoostRanker(loss_function="YetiRank", random_seed=sd, verbose=0, thread_count=2, allow_writing_files=False, **T.CFG)
            m.fit(X, train.y_rel, group_id=pd.factorize(train.rid)[0])
        m.save_model(str(OUTD / f"{name}_seed{sd}.cbm"))
    meta["models"][name] = {"kind": kind, "extra": extra, "n_features": int(X.shape[1])}
    print(name, X.shape, flush=True)
(OUTD / "model_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
print("saved")
