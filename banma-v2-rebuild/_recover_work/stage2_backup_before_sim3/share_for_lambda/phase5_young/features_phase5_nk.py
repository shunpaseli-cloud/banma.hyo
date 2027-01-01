"""能力検査（公式PDF, data_scraped/nouryoku_kensa）由来の発走前特徴
結合: 馬名 + 生年（受検年度−2）。当該レース日より前に行われた検査だけを使う。
対象世代: 2021〜2024年生（令和5〜8年度の検査）。2020年生以前は令和4年度の第1〜6回が未取得のため全て欠損扱い。
"""
import numpy as np
import pandas as pd
from pathlib import Path

NK = Path("/home/workdir/banma-v2-rebuild/data_scraped/nouryoku_kensa/nouryoku_kensa_results.csv")
NK_BASE = ["nk_has", "nk_pass_time", "nk_pass_pos", "nk_pass_moist", "nk_pass_sled", "nk_attempts", "nk_best_time", "nk_fail_before", "nk_days_since_pass", "nk_recheck"]
NK_FEATURES = NK_BASE + ["nk_pass_time__rp", "nk_pass_time__z", "nk_attempts__rp", "nk_best_time__rp"]
COVERED_BIRTH = (2021, 2022, 2023, 2024)


def add_nk_features(df: pd.DataFrame) -> pd.DataFrame:
    nk = pd.read_csv(NK)
    nk["birth_year"] = nk.fy - 2
    nk["pos_n"] = pd.to_numeric(nk.pos, errors="coerce")
    key = df[["rid", "umaban", "horse_key", "date"]].copy()
    key["name"] = key.horse_key.str.split("|").str[0]
    key["birth_year"] = pd.to_numeric(key.horse_key.str.split("|").str[1].str[:4], errors="coerce")
    m = key.merge(nk[["name", "birth_year", "date", "passed", "pos_n", "time_sec", "test_moist", "sled", "recheck"]].rename(columns={"date": "tdate"}),
                  on=["name", "birth_year"], how="left")
    m = m[m.tdate.notna() & (m.tdate < m.date)]
    m = m.sort_values(["rid", "umaban", "tdate"])
    out = {}
    g = m.groupby(["rid", "umaban"])
    first_pass = m[m.passed == 1].groupby(["rid", "umaban"]).head(1).set_index(["rid", "umaban"])
    att = g.size()
    # 初合格までの受検回数
    m["_cum"] = g.cumcount() + 1
    fp_att = m[m.passed == 1].groupby(["rid", "umaban"])._cum.first()
    R = pd.DataFrame(index=key.set_index(["rid", "umaban"]).index)
    R["nk_has"] = 0.0
    R.loc[R.index.isin(att.index), "nk_has"] = 1.0
    R["nk_pass_time"] = first_pass.time_sec.reindex(R.index)
    R["nk_pass_pos"] = first_pass.pos_n.reindex(R.index)
    R["nk_pass_moist"] = first_pass.test_moist.reindex(R.index)
    R["nk_pass_sled"] = first_pass.sled.reindex(R.index)
    R["nk_recheck"] = first_pass.recheck.reindex(R.index)
    R["nk_attempts"] = fp_att.reindex(R.index)
    R["nk_best_time"] = g.time_sec.min().reindex(R.index)
    R["nk_fail_before"] = R.nk_attempts - 1
    d = pd.to_datetime(key.set_index(["rid", "umaban"]).date)
    R["nk_days_since_pass"] = (d - pd.to_datetime(first_pass.index.to_frame().join(first_pass[["date"]]).date if False else first_pass.reindex(R.index).index.map(lambda i: None))).dt.days if False else np.nan
    fpd = m[m.passed == 1].groupby(["rid", "umaban"]).tdate.first().reindex(R.index)
    R["nk_days_since_pass"] = (d - pd.to_datetime(fpd)).dt.days.values
    # 対象外世代は全て欠損
    by = key.set_index(["rid", "umaban"]).birth_year
    R.loc[~by.isin(COVERED_BIRTH).values, NK_BASE] = np.nan
    R = R.reset_index()
    gr = R.groupby("rid")
    for c in ["nk_pass_time", "nk_attempts", "nk_best_time"]:
        R[c + "__rp"] = gr[c].rank(pct=True)
    R["nk_pass_time__z"] = (R.nk_pass_time - gr.nk_pass_time.transform("mean")) / gr.nk_pass_time.transform("std").replace(0, np.nan)
    return df.drop(columns=[c for c in NK_FEATURES if c in df.columns]).merge(R, on=["rid", "umaban"], how="left")


if __name__ == "__main__":
    import warnings; warnings.filterwarnings("ignore")
    import features_phase3 as F3
    df = add_nk_features(F3.load_phase3_table())
    df["by"] = pd.to_numeric(df.horse_key.str.split("|").str[1].str[:4], errors="coerce")
    df["age2race"] = df.groupby("rid").age.transform("max") <= 2
    for nm, x in [("2歳のみレース", df[df.age2race]), ("≤3歳層", df[df.layer == "≤3歳"]), ("全体", df)]:
        cov = x[x.by.isin(COVERED_BIRTH)]
        print(nm, "行", len(x), "対象世代", len(cov), "検査記録あり", round(cov.nk_has.mean(), 3), "合格タイムあり", round(cov.nk_pass_time.notna().mean(), 3))
    y = df[df.age2race]
    for c in NK_FEATURES:
        v = y[c].astype(float)
        print(c, round(v.notna().mean(), 3), round(np.corrcoef(v.fillna(v.median()), y.y_top3)[0, 1], 3))
    print("by year 2歳のみ", df[df.age2race].groupby(df.date.str[:4]).nk_has.mean().round(3).to_dict())
