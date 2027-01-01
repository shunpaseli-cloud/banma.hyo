"""Phase 5 (≤3歳) 盲点特徴量: すべて既存の発走前列からの派生（当該レースの結果・オッズ・人気・当日体重・当該レース水分は不使用）"""
import numpy as np
import pandas as pd

BS_BASE = ["bs_form_minus_prev", "bs_last5_minus_prev", "bs_best_vs_prev", "bs_rankgap", "bs_jc_badprev",
           "bs_layoff_form", "bs_sled_growth", "bs_classup_form"]
BS_FEATURES = BS_BASE + ["bs_form_minus_prev__z", "bs_best_vs_prev__z", "bs_form_minus_prev__rp"]
SOURCE_COLS = ["career_fs_mean", "prev_fs", "last5_fs_mean", "prev_finish", "p25_best_fin", "career_fs_mean__rp", "prev_fs__rp",
               "jockey_change", "prev_finish_ratio", "layoff60", "sled_vs_first", "prior_starts_in_data", "layer_change"]


def add_bs_features(df: pd.DataFrame) -> pd.DataFrame:
    n = {}
    n["bs_form_minus_prev"] = df.career_fs_mean - df.prev_fs
    n["bs_last5_minus_prev"] = df.last5_fs_mean - df.prev_fs
    n["bs_best_vs_prev"] = df.prev_finish - df.p25_best_fin
    n["bs_rankgap"] = df["career_fs_mean__rp"] - df["prev_fs__rp"]
    n["bs_jc_badprev"] = (df.jockey_change * (df.prev_finish_ratio > 0.5)).where(df.prev_finish_ratio.notna() & df.jockey_change.notna())
    n["bs_layoff_form"] = df.layoff60 * df.career_fs_mean
    n["bs_sled_growth"] = df.sled_vs_first / df.prior_starts_in_data.clip(lower=1)
    n["bs_classup_form"] = df.layer_change * df.career_fs_mean
    N = pd.DataFrame(n, index=df.index)
    g = N.groupby(df.rid.values)
    for c in ["bs_form_minus_prev", "bs_best_vs_prev"]:
        N[c + "__z"] = (N[c] - g[c].transform("mean")) / g[c].transform("std").replace(0, np.nan)
    N["bs_form_minus_prev__rp"] = g["bs_form_minus_prev"].rank(pct=True)
    return pd.concat([df.drop(columns=[c for c in N.columns if c in df.columns]), N], axis=1)
