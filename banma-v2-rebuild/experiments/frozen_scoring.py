"""固定候補 P4_layer_rule（前向き期間は全層 NP_blend）の採点共通部"""

import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRanker

warnings.filterwarnings("ignore")
ROOT = Path("/home/workdir/banma-v2-rebuild")
EXP = ROOT / "experiments"
sys.path.insert(0, str(EXP))
import __main__  # noqa: E402
import train_phase2 as T  # noqa: E402

FR = EXP / "frozen_candidate"
SEEDS = [42, 7, 123, 2024, 99]
DROP = ["p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j"] + \
       [c + s for c in ["p_top3_sh", "p_win_sh", "pair_n"] for s in ("__z", "__rp", "__dm", "__gap")]


class PPNoP(T.PP):
    def transform(self, d):
        X = super().transform(d)
        return X.drop(columns=[c for c in DROP if c in X.columns])


__main__.PPNoP = PPNoP   # 固定候補の前処理 pickle は __main__.PPNoP として保存されている
_MODELS = {}


def _load(name):
    if name not in _MODELS:
        with open(FR / f"{name}_preprocessor.pkl", "rb") as f:
            obj = pickle.load(f)
        ms = []
        for sd in SEEDS:
            m = CatBoostClassifier() if name == "NP_P2_base_bag" else CatBoostRanker()
            m.load_model(str(FR / f"{name}_seed{sd}.cbm"))
            ms.append(m)
        _MODELS[name] = (obj, ms)
    return _MODELS[name]


def score_model(name, df):
    obj, ms = _load(name)
    df = df.copy()
    for c in DROP + ["p_dfin_j"]:
        if c not in df.columns:
            df[c] = np.nan   # 棄却済みペア列（transform 後に除去される）
    X = obj["pp"].transform(df).fillna(-999.0)
    assert list(X.columns) == obj["columns"], "列の並びが学習時と違います"
    acc = []
    for m in ms:
        s = m.predict_proba(X, thread_count=2)[:, 1] if name == "NP_P2_base_bag" else m.predict(X, thread_count=2)
        acc.append(pd.Series(s).groupby(df.rid.values).rank(pct=True).values)
    return np.mean(acc, axis=0)


def blend_score(df):
    """NP_blend = 2つのバッグ平均を、それぞれレース内順位百分位にしてから等重み平均（phase2_gate_bag.py と同じ）。"""
    a = pd.Series(score_model("NP_P2_base_bag", df)).groupby(df.rid.values).rank(pct=True).values
    b = pd.Series(score_model("NP_P2_rank_feat_bag", df)).groupby(df.rid.values).rank(pct=True).values
    return (a + b) / 2


def boxes(df, col="score"):
    d = df.sort_values(["rid", col, "umaban"], ascending=[True, False, True]).copy()
    d["rank"] = d.groupby("rid").cumcount() + 1
    bx = d[d["rank"] <= 3].groupby("rid").umaban.apply(lambda s: "-".join(map(str, sorted(int(x) for x in s))))
    return d, bx.rename("box").reset_index()
