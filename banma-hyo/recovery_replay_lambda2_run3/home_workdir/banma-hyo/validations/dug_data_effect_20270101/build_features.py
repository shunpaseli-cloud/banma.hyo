#!/usr/bin/env python3
"""発掘データの単独識別力。学習なし。発走前情報のみ。"""
import pandas as pd, numpy as np, json, os
OUT = "/home/workdir/banma-hyo/validations/dug_data_effect_20270101/"
DIG = "/home/workdir/banma-hyo/data_dig_lambda2/outputs/"

h = pd.read_pickle("/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/horse_dataset.pkl")
race = pd.read_csv("/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv")
b = pd.read_csv(DIG + "b_runner_prerace_attrs_2019_2026_v2.csv", low_memory=False)
a = pd.read_csv(DIG + "a_history_2019_2022_v2.csv", low_memory=False)
w = pd.read_csv(DIG + "w1_race_weather_prerace_jma10min_v3.csv")

cols = ["rid","date","umaban","horse_key","pre_sire","pre_dam","pre_damsire","pre_breeder","pre_owner","pre_trainer",
        "pre_career_1st","pre_career_2nd","pre_career_3rd","pre_career_unplaced","pre_career_starts",
        "pre_jockey_record_1st","pre_jockey_record_2nd","pre_jockey_record_3rd","pre_jockey_record_unplaced","pre_jockey_record_rides",
        "pre_jockey","pre_age"]
m = h.merge(b[cols], on=["rid","umaban"], how="left", validate="one_to_one")
assert m.horse_key.notna().all()

# ---- career ----
cs = m.pre_career_starts.replace(0, np.nan)
m["career_top3_rate"] = (m.pre_career_1st + m.pre_career_2nd + m.pre_career_3rd) / cs
m["career_win_rate"] = m.pre_career_1st / cs
m["career_starts"] = m.pre_career_starts
m["career_top3_count"] = m.pre_career_1st + m.pre_career_2nd + m.pre_career_3rd

# ---- jockey ----
jr = m.pre_jockey_record_rides.replace(0, np.nan)
m["jockey_top3_rate"] = (m.pre_jockey_record_1st + m.pre_jockey_record_2nd + m.pre_jockey_record_3rd) / jr
m["jockey_win_rate"] = m.pre_jockey_record_1st / jr
m["jockey_rides"] = m.pre_jockey_record_rides

# ---- 2019-2022 history by horse_key, strictly before current date (all history is <=2022 so always before 2023+) ----
a = a.copy()
a["fin"] = pd.to_numeric(a.post_finish, errors="coerce")
a["started"] = a.fin.notna()
hist = a[a.started].groupby("horse_key").agg(
    hist_starts=("fin","size"),
    hist_top3=("fin", lambda s: (s<=3).sum()),
    hist_win=("fin", lambda s: (s==1).sum()),
    hist_best_time=("post_time_sec","min"),
    hist_mean_time=("post_time_sec","mean"),
).reset_index()
# last time: latest date with a time
at = a[a.post_time_sec.notna()].sort_values(["horse_key","date","race_no"])
last = at.groupby("horse_key").tail(1)[["horse_key","post_time_sec"]].rename(columns={"post_time_sec":"hist_last_time"})
hist = hist.merge(last, on="horse_key", how="left")
hist["hist_top3_rate"] = hist.hist_top3 / hist.hist_starts
hist["hist_win_rate"] = hist.hist_win / hist.hist_starts
m = m.merge(hist, on="horse_key", how="left")
m["hist_has"] = m.hist_starts.notna().astype(int)
m["hist_starts"] = m.hist_starts.fillna(0)

# ---- pedigree / connections: expanding top3 rate using only earlier dates ----
# Build runner history with attributes and finish.
b_all = b[["rid","date","umaban","horse_key","pre_sire","pre_dam","pre_damsire","pre_breeder","pre_owner","pre_trainer"]].copy()
# finishes: 2019-2022 from a, 2023-2026 from horse dataset (and any later not needed)
fin_a = a[["rid","umaban","fin"]].copy()
fin_h = h[["rid","umaban","finish"]].rename(columns={"finish":"fin"})
fin = pd.concat([fin_a, fin_h], ignore_index=True)
fin = fin.drop_duplicates(["rid","umaban"])
hist_all = b_all.merge(fin, on=["rid","umaban"], how="left")
hist_all = hist_all[hist_all.fin.notna()].copy()
hist_all["placed"] = (hist_all.fin <= 3).astype(int)
hist_all["date"] = hist_all.date.astype(str)

def expanding_rate(df_hist, key, target_dates_keys):
    """For each target row, rate among hist rows with same key and date < target date.
    Shrink toward global past rate with k=20.
    Returns series aligned to target index.
    """
    k = 20.0
    g = df_hist.groupby([key, "date"]).agg(n=("placed","size"), p=("placed","sum")).reset_index()
    g = g.sort_values([key, "date"])
    g["cn"] = g.groupby(key).n.cumsum()
    g["cp"] = g.groupby(key).p.cumsum()
    # global by date
    gd = df_hist.groupby("date").agg(n=("placed","size"), p=("placed","sum")).reset_index().sort_values("date")
    gd["cn"] = gd.n.cumsum()
    gd["cp"] = gd.p.cumsum()
    dates = gd.date.to_numpy()
    cn = gd.cn.to_numpy()
    cp = gd.cp.to_numpy()

    # map key -> arrays of dates and cumulative AFTER that date (inclusive)
    by = {}
    for kk, sub in g.groupby(key):
        by[kk] = (sub.date.to_numpy(), sub.cn.to_numpy(), sub.cp.to_numpy())

    out = np.full(len(target_dates_keys), np.nan)
    keys = target_dates_keys[key].to_numpy()
    td = target_dates_keys["date"].astype(str).to_numpy()
    for i in range(len(td)):
        d = td[i]
        # global prior: last date < d
        j = np.searchsorted(dates, d, side="left") - 1
        if j < 0:
            prior = 0.3
        else:
            prior = cp[j] / cn[j] if cn[j] else 0.3
        kk = keys[i]
        if pd.isna(kk) or kk not in by:
            out[i] = prior
            continue
        ds, cns, cps = by[kk]
        jj = np.searchsorted(ds, d, side="left") - 1
        if jj < 0:
            n = 0; p = 0
        else:
            n = cns[jj]; p = cps[jj]
        out[i] = (p + k * prior) / (n + k)
    return out

for key, name in [
    ("pre_sire","sire_top3_rate"),
    ("pre_dam","dam_top3_rate"),
    ("pre_damsire","damsire_top3_rate"),
    ("pre_breeder","breeder_top3_rate"),
    ("pre_owner","owner_top3_rate"),
    ("pre_trainer","trainer_top3_rate"),
]:
    print("expanding", name, flush=True)
    m[name] = expanding_rate(hist_all, key, m)

# ---- weather ----
ww = w[["rid","pre_rh_pct","pre_wind_ms","pre_gust_ms","pre_pressure_sea_hpa","pre_pressure_sea_change_60m_hpa","pre_temp_c"]].copy()
m = m.merge(ww, on="rid", how="left")

# horse weather aptitude: past runs of same horse, from 2022 onward where weather exists, date < current
# Use a + later b joined to weather and finish.
past = hist_all[["rid","date","umaban","horse_key","fin","placed"]].merge(ww, on="rid", how="left")
past = past[past.pre_rh_pct.notna()].copy()
print("past with weather", len(past), past.date.min(), past.date.max(), flush=True)

# For aptitude, compute for each target horse:
# correlation is unstable. Use: past top3 rate in races where rh is on the same side of 65 as current? 
# Better: horse's mean rh on placed runs minus mean rh on unplaced runs, then interact with current rh deviation.
# Simpler pre-specified:
# aptitude_rh = horse's historical top3 rate when |past rh - current rh| <= 10, shrunk.
# This varies by horse AND depends on current weather, so within-race order can differ from overall rate.

def weather_aptitude(past, target, col, band):
    """shrunk top3 rate of the horse's prior runs whose weather col is within band of current."""
    k = 8.0
    past = past[past[col].notna() & past.horse_key.notna()].copy()
    groups = {hk: sub.sort_values("date") for hk, sub in past.groupby("horse_key")}
    out = np.full(len(target), np.nan)
    hks = target.horse_key.to_numpy()
    td = target.date.astype(str).to_numpy()
    cur = target[col].to_numpy()
    for i in range(len(target)):
        hk = hks[i]
        if hk not in groups or pd.isna(cur[i]):
            continue
        sub = groups[hk]
        ds = sub.date.to_numpy()
        jj = np.searchsorted(ds, td[i], side="left")
        if jj == 0:
            continue
        prev = sub.iloc[:jj]
        close = prev[(prev[col] - cur[i]).abs() <= band]
        n_all = len(prev)
        p_all = prev.placed.sum()
        prior = (p_all + 2) / (n_all + 6) if n_all else 0.3
        n = len(close)
        p = close.placed.sum()
        out[i] = (p + k * prior) / (n + k)
    return out

print("weather aptitude rh", flush=True)
m["apt_rh"] = weather_aptitude(past, m, "pre_rh_pct", 10)
print("weather aptitude wind", flush=True)
m["apt_wind"] = weather_aptitude(past, m, "pre_wind_ms", 1.5)
print("weather aptitude pressure", flush=True)
m["apt_pressure"] = weather_aptitude(past, m, "pre_pressure_sea_hpa", 5)

m.to_pickle(OUT + "horse_features.pkl")
print("saved", m.shape)
print("hist coverage by year")
m["year"] = m.date.str[:4].astype(int)
print(m.groupby("year").hist_has.mean())
print("apt coverage", m[["apt_rh","apt_wind","apt_pressure"]].notna().mean())
