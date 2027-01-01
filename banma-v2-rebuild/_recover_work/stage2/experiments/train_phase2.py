"""Phase 2: 候補モデルの学習（全3分割）
候補:
  P2_base        : Phase1 M5a と同一（CatBoost top3, d4, Phase1特徴）— 再現確認用
  P2_feat        : CatBoost top3, d4, Phase1特徴 + 追加特徴
  P2_rank_feat   : CatBoost YetiRank, d4, Phase1特徴 + 追加特徴
  P2_layer_base  : 層別分離学習（≤3歳 / ≥4歳平場 / 重賞 ごとに CatBoost top3, d4, Phase1特徴）
  P2_layer_feat  : 層別分離学習（追加特徴込み）
  P2_layerchoice : 層ごとに {base, feat, rank_feat, layer_base, layer_feat} から選別期間の成績で選択（的中率→回収率）
予測対象期間（テストを覗かない設計）:
  Split1: 学習2023〜2024 → 2025予測（選別） / 学習2023〜2025 → 2026予測
  Split2: 学習2023〜2025 → 2026前半予測（選別） / 学習2023〜2026年6月30日 → 2026後半予測
  Split3 FoldY: 学習〜Y-1 → Y予測
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRanker

import features as F
import features_phase2 as F2
import eval_harness as E

warnings.filterwarnings("ignore")
OUT = E.OUT
SEED = 42
THREADS = 2  # CatBoost はスレッド数で結果が変わるため Phase1 と同じ2に固定
CFG = dict(depth=4, learning_rate=0.05, iterations=800, l2_leaf_reg=5.0)
t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:7.1f}s]", *a, flush=True)


DF = F2.load_phase2_table()
NEW = [c for c in F2.NEW_FEATURES if not c.startswith("p_")]  # ペア差分は別候補扱いせず除外（騎手×馬相性は棄却済み）
LAYERS = E.LAYERS


class PP(F.FoldPreprocessor):
    def __init__(self, extra):
        super().__init__()
        self.extra = list(extra)

    def _base(self, d):
        X = super()._base(d)
        for c in self.extra:
            X[c] = d[c].astype(float).values
        return X


def fit_pred(kind, train, pred, extra):
    tr = train.sort_values(["rid", "umaban"]).reset_index(drop=True)
    pp = PP(extra).fit_transform_setup(tr)
    Xtr = pp.transform(tr).fillna(-999.0)
    Xp = pp.transform(pred).fillna(-999.0)
    if kind == "top3":
        m = CatBoostClassifier(random_seed=SEED, verbose=0, thread_count=THREADS, allow_writing_files=False, **CFG)
        m.fit(Xtr, tr.y_top3)
        return m.predict_proba(Xp)[:, 1]
    gid = pd.factorize(tr.rid)[0]
    m = CatBoostRanker(loss_function="YetiRank", random_seed=SEED, verbose=0, thread_count=THREADS, allow_writing_files=False, **CFG)
    m.fit(Xtr, tr.y_rel, group_id=gid)
    return m.predict(Xp)


def layer_fit_pred(kind, train, pred, extra):
    out = np.full(len(pred), np.nan)
    pred = pred.reset_index(drop=True)
    for L in LAYERS:
        trL = train[train.layer == L]
        idx = np.where(pred.layer.values == L)[0]
        if len(idx) == 0:
            continue
        if trL.rid.nunique() < 50:
            out[idx] = fit_pred(kind, train, pred.iloc[idx], extra)
        else:
            out[idx] = fit_pred(kind, trL, pred.iloc[idx], extra)
    return out


def P(s, e):
    return DF[(DF.date >= s) & (DF.date <= e)]


CANDS = ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"]


def run_candidates(train, pred):
    res = {}
    res["P2_base"] = fit_pred("top3", train, pred, [])
    res["P2_feat"] = fit_pred("top3", train, pred, NEW)
    res["P2_rank_feat"] = fit_pred("rank", train, pred, NEW)
    res["P2_layer_base"] = layer_fit_pred("top3", train, pred, [])
    res["P2_layer_feat"] = layer_fit_pred("top3", train, pred, NEW)
    return res


JOBS = [
    ("Split1_sel2025", ("2023-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31")),
    ("Split1_test2026", ("2023-01-01", "2025-12-31"), ("2026-01-01", "2026-12-21")),
    ("Split2_sel2026H1", ("2023-01-01", "2025-12-31"), ("2026-01-01", "2026-06-30")),
    ("Split2_test2026H2", ("2023-01-01", "2026-06-30"), ("2026-07-01", "2026-12-21")),
    ("Split3_Fold2024", ("2023-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31")),
    ("Split3_Fold2024_innerSel2023H2", ("2023-01-01", "2023-06-30"), ("2023-07-01", "2023-12-31")),
    ("Split3_Fold2025", ("2023-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31")),
    ("Split3_Fold2026", ("2023-01-01", "2025-12-31"), ("2026-01-01", "2026-12-21")),
]


def main():
    rows = []
    for name, tr, pr in JOBS:
        train, pred = P(*tr), P(*pr)
        res = run_candidates(train, pred)
        for c, s in res.items():
            t = pred[["rid", "date", "layer", "umaban"]].copy()
            t["split"] = name
            t["model"] = c
            t["score"] = s
            rows.append(t)
        log(name, "done", "train rows", len(train), "pred rows", len(pred))
    pd.concat(rows, ignore_index=True).to_csv(OUT / "phase2_horse_scores.csv.gz", index=False, compression="gzip")
    (OUT / "phase2_new_features.json").write_text(json.dumps(NEW, ensure_ascii=False, indent=1))
    log("all done")


if __name__ == "__main__":
    main()
