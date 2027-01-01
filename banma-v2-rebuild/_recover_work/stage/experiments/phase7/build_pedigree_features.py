"""Phase 7: 血統特徴量（父・母父・母＝きょうだい）を、そのレースの日付より前の出走だけで集計する。
出力（新規）: experiments/phase7/feat_pedigree.pkl, pedigree_feature_audit.json, pedigree_features_rows.csv.gz
"""
import json, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
ROOT = "/home/workdir/banma-v2-rebuild/"
P7 = ROOT + "experiments/phase7/"
A_SIRE = 20.0   # 父・母父の縮約の強さ（出走数換算）
A_DAM = 5.0     # 母（きょうだい）の縮約の強さ

base = pd.read_pickle(ROOT + "experiments/phase6/feat_base_noext.pkl")
hist = pd.read_csv(ROOT + "experiments/phase6/hist_starts_2019_2022_v2.csv", encoding="utf-8-sig")
ped = pd.read_csv(ROOT + "data_scraped/pedigree_clean.csv", encoding="utf-8-sig")
ped = ped[["horse", "sire", "dam", "dams_sire"]].drop_duplicates("horse")

cols = ["rid", "date", "horse", "umaban", "age", "top3", "win", "fin_score", "status"]
H = pd.concat([hist[cols].assign(src="hist"), base[cols].assign(src="base")], ignore_index=True)
assert H.duplicated(["rid", "umaban"]).sum() == 0
H = H.merge(ped, on="horse", how="left")
H["date"] = H["date"].astype(str)
H["top3"] = H.top3.astype(float); H["win"] = H.win.astype(float); H["fin_score"] = H.fin_score.astype(float)

# 日付ごとの全体平均（その日より前の全出走）= 縮約の事前平均
day = H.groupby("date")[["top3", "win", "fin_score"]].agg(["sum", "count"])
day.columns = ["t_s", "t_c", "w_s", "w_c", "f_s", "f_c"]
day = day.sort_index()
cum = day.cumsum().shift(1)
prior = pd.DataFrame({
    "pr_top3": cum.t_s / cum.t_c, "pr_win": cum.w_s / cum.w_c, "pr_fin": cum.f_s / cum.f_c}).reset_index()
# 2019年の最初の日は事前がない → 全体平均は使えないので NaN のまま（対象行は2023年以降なので影響なし）

def cum_before(df, keys, prefix):
    """keys ごとの、その日より前の出走数・3着内数・勝数・fin_score合計"""
    g = df.dropna(subset=keys).groupby(keys + ["date"]).agg(n=("top3", "size"), t=("top3", "sum"), w=("win", "sum"), f=("fin_score", "sum")).reset_index()
    g = g.sort_values(keys + ["date"])
    for c in ["n", "t", "w", "f"]:
        g[prefix + c] = g.groupby(keys)[c].cumsum() - g[c]
    return g[keys + ["date"] + [prefix + c for c in ["n", "t", "w", "f"]]]

def attach(T, keys, prefix, sub=None):
    src = H if sub is None else H[sub]
    c = cum_before(src, keys, prefix)
    # 対象行の日付以前で最後の集計日: merge_asof（同日を含む＝その日の最初の状態＝前日まで）
    left = T[keys + ["date", "_i"]].copy()
    miss = left[keys].isna().any(axis=1)
    left = left[~miss].sort_values("date")
    c = c.sort_values("date")
    left["_d"] = pd.to_datetime(left.date); c["_d"] = pd.to_datetime(c.date)
    m = pd.merge_asof(left.drop(columns="date"), c.drop(columns="date"), on="_d", by=keys, direction="backward")
    out = T[["_i"]].merge(m[["_i"] + [prefix + x for x in ["n", "t", "w", "f"]]], on="_i", how="left")
    for x in ["n", "t", "w", "f"]:
        out[prefix + x] = out[prefix + x].fillna(0.0) if True else out[prefix + x]
    # 血統不明の行は NaN
    bad = T.set_index("_i")[keys].isna().any(axis=1)
    for x in ["n", "t", "w", "f"]:
        out.loc[out._i.map(bad).values, prefix + x] = np.nan
    return out

T = base[["rid", "date", "horse", "umaban", "age", "layer"]].copy()
T["date"] = T.date.astype(str)
T = T.merge(ped, on="horse", how="left")
T["_i"] = np.arange(len(T))
T = T.merge(prior, on="date", how="left")

for key, pfx in [("sire", "s_"), ("dams_sire", "ds_"), ("dam", "dm_")]:
    T = T.merge(attach(T, [key], pfx), on="_i", how="left")
    for ag, lab in [(2, "a2"), (3, "a3")]:
        T = T.merge(attach(T, [key, "age"], pfx + lab + "_", sub=(H.age == ag)), on="_i", how="left")
# 同年齢
for key, pfx in [("sire", "s_"), ("dams_sire", "ds_")]:
    T = T.merge(attach(T, [key, "age"], pfx + "sa_"), on="_i", how="left")
# 自馬自身の過去出走（きょうだいから除くため）
T = T.merge(attach(T, ["horse"], "own_"), on="_i", how="left")

def shr(t, n, pr, a):
    return (t + a * pr) / (n + a)

F = pd.DataFrame(index=T.index)
for pfx, a, nm in [("s_", A_SIRE, "ped_sire"), ("ds_", A_SIRE, "ped_dsire")]:
    F[nm + "_n"] = T[pfx + "n"]
    F[nm + "_top3"] = shr(T[pfx + "t"], T[pfx + "n"], T.pr_top3, a)
    F[nm + "_win"] = shr(T[pfx + "w"], T[pfx + "n"], T.pr_win, a)
    F[nm + "_fin"] = shr(T[pfx + "f"], T[pfx + "n"], T.pr_fin, a)
    for lab in ["a2", "a3", "sa"]:
        F[nm + "_" + lab + "_n"] = T[pfx + lab + "_n"]
        F[nm + "_" + lab + "_top3"] = shr(T[pfx + lab + "_t"], T[pfx + lab + "_n"], T.pr_top3, a)
        F[nm + "_" + lab + "_fin"] = shr(T[pfx + lab + "_f"], T[pfx + lab + "_n"], T.pr_fin, a)
# きょうだい（同じ母の他の産駒。自馬の過去出走は除く）
sn = T.dm_n - T.own_n; st = T.dm_t - T.own_t; sw = T.dm_w - T.own_w; sf = T.dm_f - T.own_f
F["ped_sib_n"] = sn
F["ped_sib_top3"] = shr(st, sn, T.pr_top3, A_DAM)
F["ped_sib_win"] = shr(sw, sn, T.pr_win, A_DAM)
F["ped_sib_fin"] = shr(sf, sn, T.pr_fin, A_DAM)
# 母の産駒のうち2歳時・3歳時（自馬を含む。自馬が2歳・3歳のときの成績も含む）
for lab in ["a2", "a3"]:
    F["ped_dam_" + lab + "_n"] = T["dm_" + lab + "_n"]
    F["ped_dam_" + lab + "_top3"] = shr(T["dm_" + lab + "_t"], T["dm_" + lab + "_n"], T.pr_top3, A_DAM)
F["ped_missing"] = T.sire.isna().astype(float)

PED_FEATURES = list(F.columns)
# レース内相対値（主要4列）
for c in ["ped_sire_top3", "ped_sire_fin", "ped_dsire_top3", "ped_sib_top3"]:
    g = F[c].groupby(T.rid.values)
    F[c + "__rp"] = g.rank(pct=True).values
    F[c + "__dm"] = (F[c] - g.transform("mean")).values
PED_ALL = list(F.columns)

out = pd.concat([T[["rid", "date", "umaban", "horse", "sire", "dam", "dams_sire"]], F], axis=1)
out.to_csv(P7 + "pedigree_features_rows.csv.gz", index=False, compression="gzip")
D = base.merge(F.set_axis(pd.MultiIndex.from_frame(T[["rid", "umaban"]])).reset_index().rename(columns={"index": "x"}).drop(columns="x").assign(rid=T.rid.values, umaban=T.umaban.values),
               on=["rid", "umaban"], how="left", validate="1:1")
assert len(D) == len(base)
D.to_pickle(P7 + "feat_pedigree.pkl")

audit = dict(rows=len(D), n_features=len(PED_ALL), features=PED_ALL,
             pedigree_missing_rows=int(T.sire.isna().sum()),
             pedigree_missing_by_year={y: int(g.sire.isna().sum()) for y, g in T.groupby(T.date.str[:4])},
             missing_rate={c: round(float(F[c].isna().mean()), 4) for c in PED_ALL},
             sib_negative_n=int((sn < 0).sum()),
             describe={c: {k: round(float(v), 4) for k, v in F[c].describe().items()} for c in ["ped_sire_n", "ped_dsire_n", "ped_sib_n", "ped_sire_top3", "ped_dsire_top3", "ped_sib_top3"]})
json.dump(audit, open(P7 + "pedigree_feature_audit.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in audit.items() if k != "describe"}, ensure_ascii=False, indent=1))
print(json.dumps(audit["describe"], ensure_ascii=False))
