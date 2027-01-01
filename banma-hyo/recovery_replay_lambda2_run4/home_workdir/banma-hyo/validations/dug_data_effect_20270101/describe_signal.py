#!/usr/bin/env python3
"""単独識別力: 年別AUC、本番スコアとの偏相関、4〜7位の見分け。"""
import pandas as pd, numpy as np
OUT = "/home/workdir/banma-hyo/validations/dug_data_effect_20270101/"
m = pd.read_pickle(OUT + "horse_features.pkl")
m["date"] = m["date"] if "date" in m.columns else m["date_x"]
m["year"] = m.date.astype(str).str[:4].astype(int)
m["placed"] = (m.finish <= 3).astype(float)
# horses without finish are not placed; keep them as 0? DNF is not top3. finish na -> placed 0 already? 
print("finish na", m.finish.isna().sum(), "placed na", m.placed.isna().sum())
m.loc[m.finish.isna(), "placed"] = 0

FEATS = {
 "career_top3_rate": "career",
 "career_win_rate": "career",
 "career_starts": "career",
 "career_top3_count": "career",
 "hist_top3_rate": "hist2019_2022",
 "hist_win_rate": "hist2019_2022",
 "hist_starts": "hist2019_2022",
 "hist_best_time": "hist2019_2022",
 "hist_last_time": "hist2019_2022",
 "hist_mean_time": "hist2019_2022",
 "jockey_top3_rate": "jockey",
 "jockey_win_rate": "jockey",
 "jockey_rides": "jockey",
 "sire_top3_rate": "pedigree",
 "dam_top3_rate": "pedigree",
 "damsire_top3_rate": "pedigree",
 "breeder_top3_rate": "pedigree",
 "owner_top3_rate": "connections",
 "trainer_top3_rate": "connections",
 "apt_rh": "weather",
 "apt_wind": "weather",
 "apt_pressure": "weather",
 "pt_prev_time": "reference_prev_time",
 "score": "production_score",
}

def race_z(s, rid):
    g = s.groupby(rid)
    mu = g.transform("mean")
    sd = g.transform("std")
    z = (s - mu) / sd
    z = z.where(sd > 0, 0.0)
    return z

def auc_score(y, x):
    mask = y.notna() & x.notna()
    y = y[mask].to_numpy()
    x = x[mask].to_numpy()
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan, int(len(y))
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), dtype=float)
    # average ranks for ties
    xs = x[order]
    i = 0
    r = np.empty(len(x))
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j+1] == xs[i]:
            j += 1
        avg = (i + j) / 2 + 1
        r[i:j+1] = avg
        i = j + 1
    ranks[order] = r
    auc = (ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    return float(auc), int(len(y))

rows = []
for f, grp in FEATS.items():
    z = race_z(m[f], m.rid)
    m[f + "_z"] = z
    for year, sub in m.groupby("year"):
        auc, n = auc_score(sub.placed, sub[f + "_z"])
        rows.append(dict(feature=f, group=grp, year=int(year), auc=auc, n=n, coverage=float(sub[f].notna().mean())))
    auc, n = auc_score(m.placed, m[f + "_z"])
    rows.append(dict(feature=f, group=grp, year="all", auc=auc, n=n, coverage=float(m[f].notna().mean())))
auc_df = pd.DataFrame(rows)
auc_df.to_csv(OUT + "auc_by_year.csv", index=False)

# partial correlation: residual of placed and feature z after linear control of score z, pooled
# Also within-race: correlate feature with placed after removing score, using rank residuals.
sz = m["score_z"]
part_rows = []
for f, grp in FEATS.items():
    if f == "score":
        continue
    z = m[f + "_z"]
    ok = z.notna() & sz.notna() & m.placed.notna()
    # partial corr
    def partial(sub):
        zz = sub[f + "_z"].to_numpy(float)
        ss = sub["score_z"].to_numpy(float)
        yy = sub.placed.to_numpy(float)
        # residualize
        def resid(v, x):
            x1 = np.column_stack([np.ones(len(x)), x])
            beta, *_ = np.linalg.lstsq(x1, v, rcond=None)
            return v - x1 @ beta
        rz = resid(zz, ss)
        ry = resid(yy, ss)
        if rz.std() == 0 or ry.std() == 0:
            return np.nan
        return float(np.corrcoef(rz, ry)[0, 1])
    raw = float(np.corrcoef(m.loc[ok, f + "_z"], m.loc[ok, "placed"])[0, 1])
    pc = partial(m.loc[ok])
    corr_score = float(np.corrcoef(m.loc[ok, f + "_z"], m.loc[ok, "score_z"])[0, 1])
    rec = dict(feature=f, group=grp, corr_placed=raw, partial_corr_given_score=pc, corr_with_score=corr_score, n=int(ok.sum()))
    for year, sub in m.loc[ok].groupby("year"):
        rec[f"partial_{year}"] = partial(sub)
    part_rows.append(rec)
part = pd.DataFrame(part_rows)
part.to_csv(OUT + "partial_corr.csv", index=False)

# ranks 4-7
sub47 = m[m.model_rank.between(4, 7)].copy()
print("rank4-7", len(sub47), "placed", sub47.placed.mean())

# reference: previous time top 1-2 within race among rank 4-7
# pt_prev_time: smaller is faster? Check correlation with placed.
print("pt_prev_time z auc", auc_score(m.placed, m.pt_prev_time_z))

ref_rows = []
def top2_rate(df, feat, higher_better):
    # race-internal rank of feature, 1 = best
    x = df[feat]
    if higher_better:
        rk = df.groupby("rid")[feat].rank(ascending=False, method="min")
    else:
        rk = df.groupby("rid")[feat].rank(ascending=True, method="min")
    sel = df[df.model_rank.between(4, 7) & (rk <= 2) & df[feat].notna()]
    return sel

# determine direction of pt_prev_time
auc_pt, _ = auc_score(m.placed, race_z(m.pt_prev_time, m.rid))
print("pt auc", auc_pt)

rank_rows = []
for f, grp in FEATS.items():
    if f == "score":
        continue
    # direction from ALL years descriptive, labeled in-sample
    auc_all = float(auc_df[(auc_df.feature==f) & (auc_df.year=="all")].auc.iloc[0])
    higher_better = auc_all >= 0.5
    if higher_better:
        rk = m.groupby("rid")[f].rank(ascending=False, method="min")
    else:
        rk = m.groupby("rid")[f].rank(ascending=True, method="min")
    base47 = m[m.model_rank.between(4, 7)]
    sel = m[m.model_rank.between(4, 7) & (rk <= 2) & m[f].notna()]
    rec = dict(feature=f, group=grp, direction="higher" if higher_better else "lower",
               n_top2=int(len(sel)), placed_rate_top2=float(sel.placed.mean()) if len(sel) else np.nan,
               n_47=int(len(base47)), placed_rate_47=float(base47.placed.mean()))
    for year in [2023, 2024, 2025, 2026]:
        s = sel[sel.year == year]
        b = base47[base47.year == year]
        rec[f"n_{year}"] = int(len(s))
        rec[f"rate_{year}"] = float(s.placed.mean()) if len(s) else np.nan
        rec[f"base_{year}"] = float(b.placed.mean()) if len(b) else np.nan
    # AUC within rank 4-7 using within-race z of the feature computed on full race
    auc47, n47 = auc_score(base47.placed, base47[f + "_z"] if higher_better else -base47[f + "_z"])
    rec["auc_47_oriented"] = auc47
    rank_rows.append(rec)

# explicit reference using pt_prev_time top 1-2, lower time better
rk = m.groupby("rid")["pt_prev_time"].rank(ascending=True, method="min")
sel = m[m.model_rank.between(4, 7) & (rk <= 2) & m.pt_prev_time.notna()]
print("prev time top2 among 4-7", len(sel), sel.placed.mean())
for year in [2023,2024,2025,2026]:
    s = sel[sel.year==year]
    print(year, len(s), s.placed.mean())

pd.DataFrame(rank_rows).to_csv(OUT + "rank4_7_top2_placed.csv", index=False)
print(auc_df[auc_df.year=="all"].sort_values("auc").to_string(index=False))
print("---partial---")
print(part.sort_values("partial_corr_given_score").to_string(index=False))
print("---47---")
print(pd.DataFrame(rank_rows)[["feature","direction","n_top2","placed_rate_top2","placed_rate_47","auc_47_oriented"]].to_string(index=False))
