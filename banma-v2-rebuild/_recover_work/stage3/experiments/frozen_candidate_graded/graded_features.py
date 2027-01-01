"""重賞用候補 P4_basebag+P3rank 用の Phase 3 追加特徴量を、前向き特徴量に point-in-time で付ける。

Phase 3 の定義（features_phase3.load_phase3_table）をそのまま使う:
- 直接対決 h2h_n / h2h_beat / h2h_cover: 当該レースより前（日付・レース番号順）の同走結果のみ。finish 欠損・同着は除外。
- sled_per_bw = sled / prev_bw（prev_bw は前走公式馬体重）
- sled_vs_first = sled − データ内初出走時の橇、sled_vs_prior_max = sled − 当該レースより前の最大橇
- sled_per_age = sled / age
- レース内相対 __z / __rp
履歴は許可ファイル _zb_horses.pkl（2023年1月2日〜2026年12月21日）＋ forward_features.csv.gz のうち対象日より前の開催日。
対象日当日の結果は一切使わない（当日の行は finish を欠損にして連結する）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXP = Path("/home/workdir/banma-v2-rebuild/experiments")
sys.path.insert(0, str(EXP))
import features as F  # noqa: E402
import features_phase3 as F3  # noqa: E402

FWD = EXP / "outputs" / "forward_features.csv.gz"
HIST_END = "2026-12-21"
KEYS = ["rid", "umaban", "horse_key", "date", "race_no", "finish", "sled"]


def history_zb() -> pd.DataFrame:
    Z = pd.read_pickle(F.F_ZB)[KEYS].copy()
    Z["date"] = pd.to_datetime(Z["date"])
    return Z


def load_forward() -> pd.DataFrame:
    f = pd.read_csv(FWD, dtype={"jockey": str, "prev_layer": str})
    f["jockey"] = f.jockey.fillna("__NA__")
    f["prev_layer"] = f.prev_layer.fillna("__NA__")
    f["date"] = pd.to_datetime(f["date"])
    return f


def add_p3_forward(fwd_all: pd.DataFrame, target_date) -> pd.DataFrame:
    """fwd_all: forward_features 全体。target_date の行に P3 特徴量を付けて返す。"""
    target_date = pd.to_datetime(target_date)
    H = history_zb()
    prev = fwd_all[(fwd_all.date > pd.to_datetime(HIST_END)) & (fwd_all.date < target_date)][KEYS].copy()
    cur = fwd_all[fwd_all.date == target_date].copy()
    cur_k = cur[KEYS].copy()
    cur_k["finish"] = np.nan  # 当日の結果は使わない
    Z = pd.concat([H, prev[KEYS], cur_k], ignore_index=True)
    if Z.duplicated(["rid", "umaban"]).any():
        raise RuntimeError("履歴と前向き特徴量に重複行があります")
    hh = F3.head_to_head(Z)
    Zs = Z.sort_values(["horse_key", "date", "race_no"]).copy()
    Zs["first_sled"] = Zs.groupby("horse_key").sled.transform("first")
    Zs["prior_max_sled"] = Zs.groupby("horse_key").sled.transform(lambda s: s.shift(1).cummax())
    Zs["sled_vs_first"] = Zs.sled - Zs.first_sled
    Zs["sled_vs_prior_max"] = Zs.sled - Zs.prior_max_sled
    cur = cur.merge(hh, on=["rid", "umaban"], how="left")
    cur = cur.merge(Zs[["rid", "umaban", "sled_vs_first", "sled_vs_prior_max"]], on=["rid", "umaban"], how="left")
    cur["sled_per_bw"] = cur.sled / cur.prev_bw
    cur["sled_per_age"] = cur.sled / cur.age
    g = cur.groupby("rid")
    for c in F3.REL:
        x = cur[c].astype(float)
        mu = g[c].transform("mean")
        sd = g[c].transform("std")
        cur[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        cur[c + "__rp"] = g[c].rank(pct=True, ascending=True)
    return cur.sort_values(["rid", "umaban"]).reset_index(drop=True)


def check_history_reproduction() -> dict:
    """履歴期間について、同じ手順で作り直した P3 特徴量が Phase 3 の学習テーブルと一致するか確かめる。"""
    D = F3.load_phase3_table()
    Z = history_zb()
    hh = F3.head_to_head(Z)
    Zs = Z.sort_values(["horse_key", "date", "race_no"]).copy()
    Zs["first_sled"] = Zs.groupby("horse_key").sled.transform("first")
    Zs["prior_max_sled"] = Zs.groupby("horse_key").sled.transform(lambda s: s.shift(1).cummax())
    Zs["sled_vs_first"] = Zs.sled - Zs.first_sled
    Zs["sled_vs_prior_max"] = Zs.sled - Zs.prior_max_sled
    R = D[["rid", "umaban", "sled", "prev_bw", "age"]].merge(hh, on=["rid", "umaban"], how="left")
    R = R.merge(Zs[["rid", "umaban", "sled_vs_first", "sled_vs_prior_max"]], on=["rid", "umaban"], how="left")
    R["sled_per_bw"] = R.sled / R.prev_bw
    R["sled_per_age"] = R.sled / R.age
    out = {}
    for c in F3.P3_BASE:
        a, b = D[c].astype(float).values, R[c].astype(float).values
        both_nan = np.isnan(a) & np.isnan(b)
        eq = both_nan | np.isclose(a, b, rtol=0, atol=1e-9)
        out[c] = float(eq.mean())
    return out


if __name__ == "__main__":
    print(check_history_reproduction())
