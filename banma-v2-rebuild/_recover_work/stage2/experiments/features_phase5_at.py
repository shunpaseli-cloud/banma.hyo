"""Phase 5 第5ラウンド補完: 能力検査（公式PDF, data_scraped/ability_test/ability_test_results_v3.csv）由来の発走前特徴
結合: 馬名（学習データの馬名は重複なし）。当該レース日より前に行われた検査だけを使う。
代表検査 = レース前の初合格の回。未合格なら、レース前の受検のうちタイム最良の回（タイムがなければ最後の受検）。
受検回数は取消（発走せず）を数えない。除外・中止・失格は数える。
"""
import numpy as np
import pandas as pd
import unicodedata
from pathlib import Path

AT = Path("/home/workdir/banma-v2-rebuild/data_scraped/ability_test/ability_test_results_v3.csv")
HIST = Path("/home/workdir/banma-v2-rebuild/data_scraped/history_2019_2021.csv")
RT = Path("/home/workdir/banma-v2-rebuild/data_ro/run_times_2022_2026.csv")

AT_BASE = ["at_has", "at_passed", "at_time", "at_time_sess_rp", "at_time_sess_z", "at_moist", "at_moist_sess_dev",
           "at_moist_sess_rp", "at_attempts", "at_days_pass_to_debut", "at_best_time", "at_n_tests"]
AT_REL = ["at_time__rp", "at_time__z", "at_attempts__rp", "at_days_pass_to_debut__rp"]
AT_FEATURES = AT_BASE + AT_REL


def _norm(s):
    return unicodedata.normalize("NFKC", str(s)).replace(" ", "").replace("\u3000", "")


def load_at():
    a = pd.read_csv(AT)
    a["name_n"] = a.name.map(_norm)
    # 水分が PDF 上で空欄の検査競走（令和7年度第5回 第6競走）は同じ回の他競走の値で補う
    a["test_moist"] = a.groupby(["fy", "kai"]).test_moist.transform(lambda s: s.fillna(s.median()))
    a["started"] = (a.status != "取消").astype(int)
    g = a.groupby(["fy", "kai"])
    a["time_sess_rp"] = g.time_sec.rank(pct=True)
    a["time_sess_z"] = (a.time_sec - g.time_sec.transform("mean")) / g.time_sec.transform("std").replace(0, np.nan)
    sess_mean = g.test_moist.transform("mean")
    a["moist_sess_dev"] = a.test_moist - sess_mean
    a["moist_sess_rp"] = g.test_moist.rank(pct=True)
    return a


def debut_dates(df):
    """馬ごとの初出走日（2019〜2021年の成績、2022年以降の走破タイム、学習データ本体を合わせた最小日）"""
    parts = []
    h = pd.read_csv(HIST, encoding="utf-8-sig")
    parts.append(pd.DataFrame({"name": h.horse.map(_norm), "d": h.date}))
    r = pd.read_csv(RT, encoding="utf-8-sig")
    parts.append(pd.DataFrame({"name": r.horse.map(_norm), "d": r.date}))
    parts.append(pd.DataFrame({"name": df.horse_key.str.split("|").str[0].map(_norm), "d": df.date}))
    p = pd.concat(parts).dropna()
    return p.groupby("name").d.min()


def add_at_features(df: pd.DataFrame) -> pd.DataFrame:
    a = load_at()
    deb = debut_dates(df)
    key = df[["rid", "umaban", "horse_key", "date"]].copy()
    key["name_n"] = key.horse_key.str.split("|").str[0].map(_norm)
    cols = ["name_n", "date", "fy", "kai", "started", "passed", "time_sec", "time_sess_rp", "time_sess_z",
            "test_moist", "moist_sess_dev", "moist_sess_rp"]
    m = key.merge(a[cols].rename(columns={"date": "tdate"}), on="name_n", how="left")
    m = m[m.tdate.notna() & (m.tdate < m.date)].sort_values(["rid", "umaban", "tdate", "fy", "kai"])
    m["started_cum"] = m.groupby(["rid", "umaban"]).started.cumsum()
    idx = key.set_index(["rid", "umaban"]).index
    R = pd.DataFrame(index=idx)
    grp = m.groupby(["rid", "umaban"])
    R["at_n_tests"] = grp.started.sum().reindex(idx)
    R["at_has"] = np.where(R.index.isin(grp.size().index), 1.0, 0.0)
    fp = m[(m.passed == 1)].groupby(["rid", "umaban"]).head(1).set_index(["rid", "umaban"])
    R["at_passed"] = np.where(R.index.isin(fp.index), 1.0, 0.0)
    # 未合格馬の代表検査: タイム最良、なければ最後
    ms = m.sort_values(["rid", "umaban", "time_sec", "tdate"], na_position="last")
    best = ms.groupby(["rid", "umaban"]).head(1).set_index(["rid", "umaban"])
    rep = best.copy()
    common = fp.index
    rep = rep.drop(index=rep.index.intersection(common))
    rep = pd.concat([rep, fp])
    for src, dst in [("time_sec", "at_time"), ("time_sess_rp", "at_time_sess_rp"), ("time_sess_z", "at_time_sess_z"),
                     ("test_moist", "at_moist"), ("moist_sess_dev", "at_moist_sess_dev"), ("moist_sess_rp", "at_moist_sess_rp")]:
        R[dst] = rep[src].reindex(idx)
    R["at_best_time"] = grp.time_sec.min().reindex(idx)
    # 合格までの受検回数（初合格の時点までの発走した受検数）。未合格はレース前の受検数
    R["at_attempts"] = grp.started.sum().reindex(idx)
    R.loc[R.index.isin(fp.index), "at_attempts"] = fp.started_cum.reindex(idx[R.index.isin(fp.index)])
    # 初合格から初出走までの日数（初出走が当該レースなら当該レース日）
    nm = key.set_index(["rid", "umaban"]).name_n
    dbt = pd.to_datetime(nm.map(deb))
    cur = pd.to_datetime(key.set_index(["rid", "umaban"]).date)
    debut_eff = pd.concat([dbt, cur], axis=1).min(axis=1)
    fpd = pd.to_datetime(fp.tdate.reindex(idx))
    R["at_days_pass_to_debut"] = (debut_eff - fpd).dt.days.values
    R = R.reset_index()
    gr = R.groupby("rid")
    for c in ["at_time", "at_attempts", "at_days_pass_to_debut"]:
        R[c + "__rp"] = gr[c].rank(pct=True)
    R["at_time__z"] = (R["at_time"] - gr["at_time"].transform("mean")) / gr["at_time"].transform("std").replace(0, np.nan)
    return df.drop(columns=[c for c in AT_FEATURES if c in df.columns]).merge(R, on=["rid", "umaban"], how="left")


if __name__ == "__main__":
    import warnings; warnings.filterwarnings("ignore")
    import features_phase3 as F3
    df = add_at_features(F3.load_phase3_table())
    df["by"] = pd.to_numeric(df.horse_key.str.split("|").str[1].str[:4], errors="coerce")
    df["age2race"] = df.groupby("rid").age.transform("max") <= 2
    df["age3race"] = df.groupby("rid").age.transform(lambda s: (s == 3).all())
    for nm, x in [("全体", df), ("≤3歳", df[df.layer == "≤3歳"]), ("2歳のみ", df[df.age2race]), ("3歳のみ", df[df.age3race])]:
        cov = x[x.by.between(2020, 2024)]
        print(nm, "行", len(x), "2020-24生", len(cov), "検査記録あり", round(cov.at_has.mean(), 4), "合格", round(cov.at_passed.mean(), 4))
    y = df[df.layer == "≤3歳"]
    for c in AT_FEATURES:
        v = y[c].astype(float)
        ok = v.notna()
        print(c, "非欠損", round(ok.mean(), 3), "corr_top3", round(np.corrcoef(v[ok], y.y_top3[ok])[0, 1], 3) if ok.sum() > 10 else None)
    print("days<0", int((df.at_days_pass_to_debut < 0).sum()), df.at_days_pass_to_debut.describe().round(1).to_dict())
    print(df[df.layer == "≤3歳"].groupby(df.date.str[:4]).at_has.mean().round(3).to_dict())
