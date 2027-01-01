"""Phase 2: 追加特徴量（発走前情報のみ）と point-in-time 監査
追加候補（許可ファイル内・Phase 1 未使用）:
- 馬×橇条件の過去成績: abs_n, abs_win_sh, abs_fin_sh, abs_dtop3, abs_dfin, rel_win_sh, rel_fin_sh, rel_dtop3, rel_dfin,
  abs_other_top3_sh, rel_other_top3_sh（_starts_features。abs_b は当該レースの橇重量帯、rel_b は当該レースの相対橇（橇−レース平均橇）帯で、
  いずれも出走表で決まる発走前情報。成績は当該馬の同一帯の過去出走のみ）
- 橇の自己比較: h_sled_mean_prior（過去平均橇）, sled_vs_prior（当該橇 − 過去平均橇）
- ペア差分: p_dfin_h, p_dfin_j, p_dwin_h, p_other_top3_sh, p_logn（馬×騎手ペア。騎手×馬「相性」指標としての採用は棄却済みだが、
  Phase 1 で既にペア成績 p_top3_sh 等を使用しているため、差分表現の追加効果のみ確認する）
- 休養の非線形: rentou（間隔<=7日）, layoff60（>=60日）, second_after_layoff（前走が休み明け（前走間隔>=60日）の次走＝叩き2戦目）
- 前走からの馬場水分変化（当該レース水分を使わない）: prev_moist_vs_prevrace = 同日1つ前レース水分 − 前走水分,
  prev_moist_vs_prevday = 前開催日平均水分 − 前走水分
- 相手弱化の層別: opp_diff × is_le3, opp_diff × is_ge4（opp_diff 自体と相対化は Phase 1 で使用済み）
- 前走DNF（prev_dnf）は Phase 1 で使用済み
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

import features as F
from pathlib import Path
E_ROOT = Path("/home/workdir/banma-v2-rebuild")

F_STARTS = F.BASE / "jockey_and_sled_affinity_20261228/_starts_features.pkl"

NEW_STARTS = ["abs_n", "abs_win_sh", "abs_fin_sh", "abs_dtop3", "abs_dfin", "rel_win_sh", "rel_fin_sh", "rel_dtop3", "rel_dfin",
              "abs_other_top3_sh", "rel_other_top3_sh", "h_sled_mean_prior",
              "p_dfin_h", "p_dfin_j", "p_dwin_h", "p_other_top3_sh", "p_logn"]
NEW_DERIVED = ["sled_vs_prior", "rentou", "layoff60", "second_after_layoff", "prev_moist_vs_prevrace", "prev_moist_vs_prevday",
               "opp_diff_le3", "opp_diff_ge4"]
NEW_REL_BASE = ["abs_dtop3", "rel_dtop3", "sled_vs_prior", "prev_moist_vs_prevrace", "p_dfin_j"]


def load_phase2_table():
    df = F.load_horse_table()
    S = pd.read_pickle(F_STARTS)
    df = df.merge(S[["rid", "umaban", "abs_b", "rel_b"] + NEW_STARTS], on=["rid", "umaban"], how="left")
    df["sled_vs_prior"] = df.sled - df.h_sled_mean_prior
    df["rentou"] = (df.days_since <= 7).astype(float).where(df.days_since.notna())
    df["layoff60"] = (df.days_since >= 60).astype(float).where(df.days_since.notna())
    # 前走の間隔（前走とその1つ前の間隔）
    Z = pd.read_pickle(F.F_ZB)[["rid", "umaban", "horse_key", "date", "race_no", "days_since"]]
    Zs = Z.sort_values(["horse_key", "date", "race_no"]).copy()
    Zs["prev_days_since"] = Zs.groupby("horse_key").days_since.shift(1)
    df = df.merge(Zs[["rid", "umaban", "prev_days_since"]], on=["rid", "umaban"], how="left")
    df["second_after_layoff"] = (df.prev_days_since >= 60).astype(float).where(df.prev_days_since.notna())
    known = df.moist_prev_race_same_day.fillna(df.moist_prevday_mean)
    df["prev_moist_vs_prevrace"] = known - df.prev_moisture
    df["prev_moist_vs_prevday"] = df.moist_prevday_mean - df.prev_moisture
    df["opp_diff_le3"] = df.opp_diff * df.is_le3
    df["opp_diff_ge4"] = df.opp_diff * (1 - df.is_le3) * (1 - df.is_graded)
    g = df.groupby("rid")
    for c in NEW_REL_BASE:
        x = df[c].astype(float)
        mu = g[c].transform("mean")
        sd = g[c].transform("std")
        df[c + "__z"] = (x - mu) / sd.replace(0, np.nan)
        df[c + "__rp"] = g[c].rank(pct=True, ascending=True)
    return df


NEW_FEATURES = NEW_STARTS + NEW_DERIVED + [c + s for c in NEW_REL_BASE for s in ("__z", "__rp")]


def audit():
    df = load_phase2_table()
    S = pd.read_pickle(F_STARTS)[["rid", "umaban", "horse_key", "date", "race_no", "finish", "abs_b", "rel_b", "abs_n", "abs_top3", "rel_n", "rel_top3", "sled", "h_sled_mean_prior"]]
    S = S.sort_values(["horse_key", "date", "race_no"]).copy()
    S["t3"] = (S.finish <= 3).astype(float).where(S.finish.notna(), 0.0)
    res = {}
    for col, n, r in [("abs_b", "abs_n", "abs_top3"), ("rel_b", "rel_n", "rel_top3")]:
        cnt = S.groupby(["horse_key", col]).cumcount()
        prior_rate = S.groupby(["horse_key", col]).t3.transform(lambda s: s.shift(1).expanding().mean())
        incl_rate = S.groupby(["horse_key", col]).t3.transform(lambda s: s.expanding().mean())
        res[f"{n} == 同一{col}での過去出走数"] = float((S[n] == cnt).mean())
        res[f"{r} と前走まで同一帯複勝率の平均絶対差"] = float((S[r] - prior_rate).abs().mean())
        res[f"{r} と当該レース含む同一帯複勝率の平均絶対差"] = float((S[r] - incl_rate).abs().mean())
    prior_sled = S.groupby("horse_key").sled.transform(lambda s: s.shift(1).expanding().mean())
    res["h_sled_mean_prior == 過去平均橇"] = float(np.isclose(S.h_sled_mean_prior.fillna(-1), prior_sled.fillna(-1)).mean())
    # second_after_layoff: 前走の days_since が前走時点の情報か
    res["second_after_layoff 非欠損率"] = float(df.second_after_layoff.notna().mean())
    res["rentou 件数"] = int((df.rentou == 1).sum())
    res["layoff60 件数"] = int((df.layoff60 == 1).sum())
    res["second_after_layoff 件数"] = int((df.second_after_layoff == 1).sum())
    res["追加特徴の欠損率"] = {c: round(float(df[c].isna().mean()), 4) for c in NEW_FEATURES}
    res["追加特徴数"] = len(NEW_FEATURES)
    return res, df


if __name__ == "__main__":
    res, df = audit()
    print(json.dumps(res, ensure_ascii=False, indent=1))
    (E_ROOT / "experiments" / "outputs" / "phase2_feature_audit.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
