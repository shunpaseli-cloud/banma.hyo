"""Phase 1: ゼロベース特徴量ベース（発走前情報のみ）
- 入力: _zb_horses.pkl（馬単位の発走前特徴）, _race_features.pkl（前レース/前開催日の水分のみ）, _baseline_horse_scores.csv（出走馬の母集団キーのみ）
- 禁止列（当日オッズ・人気・当日計量馬体重・発走後情報・現行本番スコア/順位/オーバーレイ）は一切使わない。
- 当該レースの馬場水分とそれに依存する列は「要注意」として除外し、前レース（同日）・前開催日の水分のみ使う。
- 欠損補完・標準化・騎手ターゲットエンコードは各Foldの学習期間のみで fit する（FoldPreprocessor）。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/workdir/banma-hyo/validations")
F_HSCORE = BASE / "one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv"
F_RFEAT = BASE / "miss_deep_dive_20261228/_race_features.pkl"
F_ZB = BASE / "zero_base_raw_features_20261228/_zb_horses.pkl"

SAFE_NUM = [
    # 出走表・レース条件
    "age", "umaban", "umaban_rel", "n_runners", "race_no", "sled", "rel_sled_calc", "race_mean_sled",
    "sex_male", "sex_gelding", "is_le3", "is_graded",
    # 馬の過去成績
    "career_starts", "career_n_hist", "career_top3", "career_win", "career_mean_fin", "career_fs_mean",
    "h_top3_sh", "h_win_sh", "h_fin_sh", "past_form",
    "last5_n", "last5_fs_mean", "last5_fs_std", "prev25_fs_mean", "win_streak", "top3_streak", "win_rate_10", "form_slope",
    "p25_n", "p25_top3", "p25_win", "p25_mean_fin", "p25_best_fin", "before_prev_n", "before_prev_top3",
    # 前走
    "has_prev", "no_prev", "prev_finish", "prev_fin_eff", "prev_finish_ratio", "prev_fs", "prev_field", "prev_dnf", "prev_bad",
    "days_since", "prev_sled", "prev_rel_sled", "sled_diff", "rel_sled_diff", "sled_last3_mean", "sled_change_vs_last3",
    "prev_moisture", "band_n_prev", "band_top3_prev", "prev_extreme_dry", "prev_extreme_heavy", "prev_extreme",
    "layer_change", "prev_opp_strength", "opp_diff",
    # 前走公式馬体重
    "prev_bw", "bw_before_prev", "prev_bw_change", "prev_bw_rel",
    # 騎手・ペア
    "j_n", "j_win_sh", "j_top3_sh", "j_fin_sh", "same_prev_jockey", "jockey_change", "jockey_upgrade", "prev_j_top3_sh",
    "p_n", "pair_n", "p_top3_sh", "p_win_sh", "p_fin_sh", "p_dtop3_h", "p_dtop3_j",
    # 相手関係（同レース他馬の過去成績）
    "opp_strength",
    # 馬×条件の過去成績
    "rel_n", "rel_top3_sh", "abs_top3_sh",
]
RACE_MOIST = ["moist_prev_race_same_day", "moist_prevday_mean"]

REL_BASE = [
    "past_form", "career_fs_mean", "last5_fs_mean", "prev_fs", "career_top3", "career_win", "win_rate_10", "form_slope",
    "p25_best_fin", "opp_strength", "prev_opp_strength", "opp_diff", "j_top3_sh", "j_win_sh", "p_top3_sh", "p_win_sh",
    "pair_n", "sled", "rel_sled_calc", "sled_diff", "prev_bw", "prev_bw_rel", "prev_bw_change", "age", "career_starts",
    "days_since", "jockey_upgrade", "prev_finish_ratio", "top3_streak",
]

FORBIDDEN_CHECK = ["score", "model_rank", "rank", "mem", "mem_s", "in_box", "lowj", "bw_today", "bw_today_ref", "finish",
                   "status", "top3", "win", "moisture", "band", "archetype", "placed", "cat", "sd_race"]


def load_horse_table() -> pd.DataFrame:
    Z = pd.read_pickle(F_ZB)
    RF = pd.read_pickle(F_RFEAT)
    pop = pd.read_csv(F_HSCORE)[["rid", "date", "layer", "umaban"]]
    cols = ["rid", "umaban", "horse_key", "jockey", "prev_layer", "finish"] + SAFE_NUM
    cols = list(dict.fromkeys(cols))
    df = pop.merge(Z[cols], on=["rid", "umaban"], how="left")
    df = df.merge(RF[["rid"] + RACE_MOIST], on="rid", how="left")
    df["year"] = df.date.str[:4].astype(int)
    df["month"] = df.date.str[5:7].astype(int)
    # ラベル（学習・評価専用。特徴量には使わない）
    df["y_top3"] = (df.finish <= 3).astype(int)
    df["y_top2"] = (df.finish <= 2).astype(int)
    df["y_win"] = (df.finish == 1).astype(int)
    rel = {1.0: 3, 2.0: 2, 3.0: 1}
    df["y_rel"] = df.finish.map(rel).fillna(0).astype(int)
    df["sex_missing"] = df.sex_male.isna().astype(int)
    df["prev_bw_missing"] = df.prev_bw.isna().astype(int)
    df["feat_missing_row"] = df.horse_key.isna().astype(int)
    # レース内相対化（同一レース内のみ。時間方向のリークなし）
    g = df.groupby("rid")
    for c in REL_BASE:
        x = df[c].astype(float)
        mu = g[c].transform("mean")
        sd = g[c].transform("std")
        df[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        df[c + "__rp"] = g[c].rank(pct=True, ascending=True)
        df[c + "__dm"] = x - mu
        best = g[c].transform("max")
        df[c + "__gap"] = best - x
    df["jockey"] = df.jockey.fillna("__NA__").astype(str)
    df["prev_layer"] = df.prev_layer.fillna("__NA__").astype(str)
    return df


BASE_FEATURES = SAFE_NUM + RACE_MOIST + ["month", "sex_missing", "prev_bw_missing"]
REL_FEATURES = [c + s for c in REL_BASE for s in ("__z", "__rp", "__dm", "__gap")]
CAT_FEATURES = ["jockey", "prev_layer"]


class FoldPreprocessor:
    """学習期間のみで fit：prev_bw は学習平均で補完、騎手/前走層はスムージング付きターゲット平均、線形用に中央値補完＋標準化。"""

    def __init__(self, te_cols=("jockey",), smooth=20.0):
        self.te_cols = te_cols
        self.smooth = smooth

    def fit(self, tr: pd.DataFrame):
        self.prev_bw_mean_ = float(tr.prev_bw.mean())
        self.te_maps_ = {}
        self.prior_ = float(tr.y_top3.mean())
        for c in self.te_cols:
            st = tr.groupby(c).y_top3.agg(["sum", "count"])
            self.te_maps_[c] = ((st["sum"] + self.smooth * self.prior_) / (st["count"] + self.smooth)).to_dict()
        X = self._base(tr)
        self.med_ = X.median()
        Xf = X.fillna(self.med_).fillna(0.0)
        self.mu_ = Xf.mean()
        self.sd_ = Xf.std().replace(0, 1.0)
        self.columns_ = list(X.columns)
        return self

    def _base(self, d: pd.DataFrame) -> pd.DataFrame:
        X = d[BASE_FEATURES + REL_FEATURES].astype(float).copy()
        X["prev_bw"] = X["prev_bw"].fillna(self.prev_bw_mean_)
        for c in self.te_cols:
            X[c + "_te"] = d[c].map(self.te_maps_[c]).fillna(self.prior_).astype(float)
        pl = pd.get_dummies(d.prev_layer, prefix="prevlayer").astype(float)
        for c in getattr(self, "pl_cols_", list(pl.columns)):
            X[c] = pl[c] if c in pl else 0.0
        return X

    def fit_transform_setup(self, tr):
        self.pl_cols_ = list(pd.get_dummies(tr.prev_layer, prefix="prevlayer").columns)
        return self.fit(tr)

    def transform(self, d: pd.DataFrame) -> pd.DataFrame:
        return self._base(d)[self.columns_]

    def transform_linear(self, d: pd.DataFrame) -> np.ndarray:
        X = self.transform(d).fillna(self.med_).fillna(0.0)
        return ((X - self.mu_) / self.sd_).values


def feature_names_for_report():
    return {"base": BASE_FEATURES, "relative": REL_FEATURES, "categorical": CAT_FEATURES}
