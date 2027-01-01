"""Phase 4: タイム系・減量幅の point-in-time 特徴量
- run_times_2022_2026.csv から、当該レースより前の日付の完走出走だけを使う。
- 補正タイムの係数は呼び出し側が渡す学習期間だけで推定する（fit_adjustment）。
- 減量幅は weight_reduction_marks.csv の当該レースの印（発走前）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

D = "/home/workdir/banma-v2-rebuild/data_ro/"
ZPATH = "/home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl"

TIME_BASE = ["pt_prev_margin", "pt_best3_margin", "pt_prev_time_adj", "pt_best3_time_adj"]
TIME_FEATURES = TIME_BASE + [c + s for c in TIME_BASE for s in ("__z", "__rp")] + ["red_kg", "red_kg__rp"]


def load_history():
    t = pd.read_csv(D + "run_times_2022_2026.csv")
    Z = pd.read_pickle(ZPATH)[["rid", "umaban", "moisture", "sled"]]
    t = t.merge(Z, on=["rid", "umaban"], how="left")
    t["race_no"] = t.rid.str[-2:].astype(int)
    return t


def fit_adjustment(hist: pd.DataFrame, start: str, end: str):
    h = hist[(hist.date >= start) & (hist.date <= end) & hist.time_sec.notna() & hist.moisture.notna() & hist.sled.notna()]
    A = np.c_[np.ones(len(h)), h.moisture.astype(float), h.sled.astype(float)]
    coef, *_ = np.linalg.lstsq(A, h.time_sec.astype(float), rcond=None)
    return coef, len(h)


def history_features(targets: pd.DataFrame, hist: pd.DataFrame, coef) -> pd.DataFrame:
    """targets: rid, date, horse。各行について date より前の完走出走から特徴を作る。"""
    h = hist[hist.time_sec.notna()].copy()
    h["adj"] = h.time_sec - (coef[1] * h.moisture.fillna(h.moisture.mean()) + coef[2] * h.sled.fillna(h.sled.mean()))
    h = h.sort_values(["horse", "date", "race_no"])
    by_horse = {k: g for k, g in h.groupby("horse")}
    out = []
    for rid, date, horse in zip(targets.rid, targets.date, targets.horse):
        g = by_horse.get(horse)
        if g is None:
            out.append((np.nan,) * 4)
            continue
        past = g[g.date < date]
        if len(past) == 0:
            out.append((np.nan,) * 4)
            continue
        last3 = past.tail(3)
        out.append((past.margin_sec.iloc[-1], last3.margin_sec.min(), past.adj.iloc[-1], last3.adj.min()))
    res = pd.DataFrame(out, columns=TIME_BASE, index=targets.index)
    return res


def add_relative(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("rid")
    for c in TIME_BASE:
        x = df[c].astype(float)
        mu = g[c].transform("mean")
        sd = g[c].transform("std")
        df[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        df[c + "__rp"] = g[c].rank(pct=True)
    df["red_kg__rp"] = g["red_kg"].rank(pct=True)
    return df


def reduction_table():
    w = pd.read_csv(D + "weight_reduction_marks.csv")
    return w[["rid", "umaban", "reduction_kg"]].rename(columns={"reduction_kg": "red_kg"})
