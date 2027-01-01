#!/usr/bin/env python3
# 全敗日・0頭絡み密集日のクラスター分析（読み取り専用。出力は本フォルダのみ）
import json, hashlib
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.metrics import silhouette_score, roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

BASE = "/home/workdir/banma-hyo/validations"
SRC = f"{BASE}/miss_deep_dive_2023_2026/race_level_miss_deep_dive.csv"
OUT = f"{BASE}/zero_hit_day_cluster_20261227"
PROT = [f"{BASE}/pred_20261228_draft/prod_snapshot/frontend/src/data/{f}" for f in
        ["learned_model.json", "learned_model_y_signals_p9.json", "learned_model_rain.json"]]
MLOG = f"{BASE}/pred_20261228_draft/prod_snapshot/frontend/public/moisture_prediction_log.json"
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
before = {p: sha(p) for p in PROT + [MLOG, SRC]}

rng = np.random.default_rng(20261227)
NSIM = 20000
R = {}  # results for report

d = pd.read_csv(SRC, parse_dates=["date"])
d = d.sort_values(["date", "race_no"]).reset_index(drop=True)
d["k0"] = (d["cat"] == "0頭絡み").astype(int)
d["year"] = d.date.dt.year
d["month"] = d.date.dt.month

# ---------- race-level null probabilities ----------
p_glob = d.hit.mean()
p0_glob = d.k0.mean()
d["p_hit_yl"] = d.groupby(["year", "layer"]).hit.transform("mean")
d["p_k0_yl"] = d.groupby(["year", "layer"]).k0.transform("mean")
d["p_hit_l"] = d.groupby("layer").hit.transform("mean")
d["p_k0_l"] = d.groupby("layer").k0.transform("mean")
d["p_hit_g"] = p_glob
d["p_k0_g"] = p0_glob

# ---------- daily ----------
def agg(g):
    m = g.moisture
    return pd.Series(dict(
        n=len(g), hits=int(g.hit.sum()), k0=int(g.k0.sum()),
        n_le3=int((g.layer == "≤3歳").sum()), n_ge4=int((g.layer == "≥4歳平場").sum()), n_graded=int((g.layer == "重賞").sum()),
        moist_mean=m.mean(), moist_max=m.max(), moist_min=m.min(), moist_n=int(m.notna().sum()),
        yhat=g.yhat_prevday.dropna().iloc[0] if g.yhat_prevday.notna().any() else np.nan,
        field_mean=g.field.mean(), gap14_mean=g.score_gap14_sd.mean(),
        E_allmiss_global=float(np.prod(1 - g.p_hit_g)), E_allmiss_layer=float(np.prod(1 - g.p_hit_l)),
        E_allmiss_yearlayer=float(np.prod(1 - g.p_hit_yl)),
        E_k0_global=float(g.p_k0_g.sum()), E_k0_layer=float(g.p_k0_l.sum()), E_k0_yearlayer=float(g.p_k0_yl.sum()),
        V_k0_yearlayer=float((g.p_k0_yl * (1 - g.p_k0_yl)).sum()),
        V_hits_yearlayer=float((g.p_hit_yl * (1 - g.p_hit_yl)).sum()),
        E_hits_yearlayer=float(g.p_hit_yl.sum()),
    ))
D = d.groupby("date").apply(agg).reset_index()
for c in D.columns[1:]:
    D[c] = D[c].astype(float)
D["allmiss"] = (D.hits == 0).astype(int)
D["moist_range"] = D.moist_max - D.moist_min
D["share_le3"] = D.n_le3 / D.n
D["share_ge4"] = D.n_ge4 / D.n
D["has_graded"] = (D.n_graded > 0).astype(int)
D["year"] = D.date.dt.year
D["month"] = D.date.dt.month
D["dow"] = D.date.dt.day_name().map({"Monday": "月", "Tuesday": "火", "Wednesday": "水", "Thursday": "木", "Friday": "金", "Saturday": "土", "Sunday": "日"})
def season(m):
    return {12: "冬(12〜2月)", 1: "冬(12〜2月)", 2: "冬(12〜2月)", 3: "春(3〜5月)", 4: "春(3〜5月)", 5: "春(3〜5月)",
            6: "夏(6〜8月)", 7: "夏(6〜8月)", 8: "夏(6〜8月)", 9: "秋(9〜11月)", 10: "秋(9〜11月)", 11: "秋(9〜11月)"}[m]
D["season"] = D.month.map(season)
# meeting blocks: consecutive calendar days
gap = D.date.diff().dt.days
D["meeting_id"] = (gap != 1).cumsum()
D["day_in_meeting"] = D.groupby("meeting_id").cumcount() + 1
D["meeting_len"] = D.groupby("meeting_id").date.transform("size")
D["prev_meeting_moist"] = D.moist_mean.shift(1)
D["moist_change_prev"] = D.moist_mean - D.prev_meeting_moist
D["yhat_minus_prev_moist"] = D.yhat - D.prev_meeting_moist
D["prev_day_allmiss"] = D.allmiss.shift(1)
D["prev_day_k0"] = D.k0.shift(1)

ND = len(D); NZ = int(D.allmiss.sum())
R["n_days"] = ND; R["n_allmiss"] = NZ; R["races"] = len(d); R["hits"] = int(d.hit.sum()); R["p_hit"] = p_glob; R["p_k0"] = p0_glob
R["k0_total"] = int(d.k0.sum())

# ---------- 1. expected all-miss days ----------
exp = {}
for key in ["global", "layer", "yearlayer"]:
    q = D[f"E_allmiss_{key}"].values
    e = q.sum(); v = (q * (1 - q)).sum()
    z = (NZ - e) / np.sqrt(v)
    exp[key] = dict(expected=e, sd=np.sqrt(v), obs=NZ, z=z, p_two=2 * stats.norm.sf(abs(z)), ratio=NZ / e)
# 12R homogeneous reference
exp["ref_12R"] = (1 - p_glob) ** 12
exp["by_n"] = D.groupby("n").agg(days=("allmiss", "size"), obs=("allmiss", "sum"), exp_global=("E_allmiss_global", "sum"), exp_yl=("E_allmiss_yearlayer", "sum")).reset_index().to_dict("records")
R["exp"] = exp

# daily hit-count distribution vs Poisson-binomial (simulated, year×layer probs)
dates_idx = d.date.map({dt: i for i, dt in enumerate(D.date)}).values
ph = d.p_hit_yl.values; pk = d.p_k0_yl.values
def sim_daily(probs, ndays):
    H = np.zeros((NSIM, ndays))
    draws = rng.random((NSIM, len(probs))) < probs
    for j in range(ndays):
        H[:, j] = draws[:, dates_idx == j].sum(1)
    return H
simH = sim_daily(ph, ND)
simK = sim_daily(pk, ND)
obs_hitdist = D.hits.value_counts().sort_index()
R["hitdist_obs"] = obs_hitdist.to_dict()
hd_sim = {int(k): float((simH == k).sum(1).mean()) for k in range(0, int(max(D.hits.max(), simH.max())) + 1)}
R["hitdist_sim"] = hd_sim
# variance of daily hits
R["var_hits_obs"] = float(D.hits.var(ddof=1)); R["var_hits_sim_mean"] = float(simH.var(1, ddof=1).mean())
vh = D.hits.var(ddof=1); R["p_var_hits"] = float((simH.var(1, ddof=1) >= vh).mean())
# Pearson dispersion for all-miss indicator
q = D.E_allmiss_yearlayer.values
X2 = float((((D.allmiss - q) ** 2) / (q * (1 - q))).sum())
R["allmiss_pearson_X2"] = X2; R["allmiss_pearson_df"] = ND

# year / season / month
def grp_table(col, order=None):
    t = D.groupby(col).agg(days=("allmiss", "size"), allmiss=("allmiss", "sum"), exp_global=("E_allmiss_global", "sum"),
                           exp_yl=("E_allmiss_yearlayer", "sum"), races=("n", "sum"), hits=("hits", "sum"), k0=("k0", "sum"),
                           moist=("moist_mean", "mean"), share_le3=("share_le3", "mean")).reset_index()
    t["rate"] = t.allmiss / t.days
    t["hit_rate"] = t.hits / t.races
    if order: t = t.set_index(col).loc[order].reset_index()
    return t
def chi2_vs_expected(t, ecol):
    # compare obs allmiss vs not, expected from ecol (sum of day probs); GOF with df=k-1 (approx, since expectation not fitted... global is not fitted on groups)
    o = t.allmiss.values; e = t[ecol].values; n = t.days.values
    stat = (((o - e) ** 2) / e + (((n - o) - (n - e)) ** 2) / (n - e)).sum()
    return float(stat), len(t) - 1, float(stats.chi2.sf(stat, len(t) - 1))
def chi2_homog(t):
    tab = np.vstack([t.allmiss.values, t.days.values - t.allmiss.values])
    c, p, dof, _ = stats.chi2_contingency(tab)
    return float(c), int(dof), float(p)
tabs = {}
for col, order in [("year", None), ("season", ["冬(12〜2月)", "春(3〜5月)", "夏(6〜8月)", "秋(9〜11月)"]), ("month", None)]:
    t = grp_table(col, order)
    tabs[col] = dict(table=t, homog=chi2_homog(t), vs_global=chi2_vs_expected(t, "exp_global"), vs_yl=chi2_vs_expected(t, "exp_yl"))
R["tabs"] = tabs
# year x month? skip
# year-season? check season within year to see if season effect is year effect
ys = D.groupby(["year", "season"]).agg(days=("allmiss", "size"), allmiss=("allmiss", "sum")).reset_index()
ys["rate"] = ys.allmiss / ys.days
R["year_season"] = ys

# ---------- 2. streaks ----------
Z = D.allmiss.values
def run_stats(z):
    runs = []
    cur = 0
    for v in z:
        if v == 1: cur += 1
        else:
            if cur: runs.append(cur)
            cur = 0
    if cur: runs.append(cur)
    runs = np.array(runs)
    out = dict(n_runs=len(runs), max_run=int(runs.max()) if len(runs) else 0)
    for k in [1, 2, 3, 4]:
        out[f"runs_eq{k}"] = int((runs == k).sum())
    out["runs_ge5"] = int((runs >= 5).sum())
    for k in [2, 3, 4, 5]:
        out[f"windows_ge{k}"] = int(sum(1 for i in range(len(z) - k + 1) if z[i:i + k].all()))
    # lag1 autocorr
    a = z[:-1].astype(float); b = z[1:].astype(float)
    out["lag1"] = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else np.nan
    out["pairs_11"] = int(((z[:-1] == 1) & (z[1:] == 1)).sum())
    return out
obs_runs = run_stats(Z)
def perm_test(z, groups=None, nsim=NSIM):
    sims = []
    idx_groups = [np.arange(len(z))] if groups is None else [np.where(groups == g)[0] for g in np.unique(groups)]
    for _ in range(nsim):
        zp = z.copy()
        for ix in idx_groups:
            zp[ix] = rng.permutation(z[ix])
        sims.append(run_stats(zp))
    return pd.DataFrame(sims)
perm_all = perm_test(Z)
perm_year = perm_test(Z, D.year.values)
perm_meet = None
streak = {}
for name, P in [("全体順列", perm_all), ("年内順列", perm_year)]:
    rows = []
    for k in obs_runs:
        o = obs_runs[k]; s = P[k].values
        if k in ("lag1", "max_run", "runs_ge5", "windows_ge5", "windows_ge4", "pairs_11"):
            p_hi = float((s >= o).mean()); p_lo = float((s <= o).mean())
        else:
            p_hi = float((s >= o).mean()); p_lo = float((s <= o).mean())
        rows.append(dict(stat=k, obs=o, exp=float(np.nanmean(s)), sd=float(np.nanstd(s)), p_ge=p_hi, p_le=p_lo))
    streak[name] = pd.DataFrame(rows)
# Wald-Wolfowitz runs test (all runs of both types)
n1 = NZ; n0 = ND - NZ
allruns = 1 + int((Z[1:] != Z[:-1]).sum())
mu = 2 * n1 * n0 / ND + 1
var = 2 * n1 * n0 * (2 * n1 * n0 - ND) / (ND ** 2 * (ND - 1))
zw = (allruns - mu) / np.sqrt(var)
R["wald"] = dict(runs=allruns, exp=mu, z=zw, p=2 * stats.norm.sf(abs(zw)))
R["streak"] = streak; R["obs_runs"] = obs_runs
# list long streaks >=4
long = []
i = 0
while i < ND:
    if Z[i] == 1:
        j = i
        while j + 1 < ND and Z[j + 1] == 1: j += 1
        if j - i + 1 >= 4:
            long.append(dict(start=str(D.date[i].date()), end=str(D.date[j].date()), length=j - i + 1,
                             moist=float(D.moist_mean[i:j + 1].mean()), share_le3=float(D.share_le3[i:j + 1].mean())))
        i = j + 1
    else:
        i += 1
R["long_streaks"] = long
# streak lengths distribution
runs_list = []
i = 0
while i < ND:
    if Z[i] == 1:
        j = i
        while j + 1 < ND and Z[j + 1] == 1: j += 1
        runs_list.append(j - i + 1); i = j + 1
    else: i += 1
R["run_len_dist"] = pd.Series(runs_list).value_counts().sort_index().to_dict()

# day in meeting / weekday
tabs["day_in_meeting"] = dict(table=grp_table("day_in_meeting"))
tabs["day_in_meeting"]["homog"] = chi2_homog(tabs["day_in_meeting"]["table"])
tabs["day_in_meeting"]["vs_yl"] = chi2_vs_expected(tabs["day_in_meeting"]["table"], "exp_yl")
tabs["dow"] = dict(table=grp_table("dow", ["金", "土", "日", "月", "火", "水", "木"]))
tabs["dow"]["homog"] = chi2_homog(tabs["dow"]["table"])
tabs["dow"]["vs_yl"] = chi2_vs_expected(tabs["dow"]["table"], "exp_yl")
# 3-day meetings all three all-miss
M = D.groupby("meeting_id").agg(length=("date", "size"), start=("date", "min"), end=("date", "max"), allmiss=("allmiss", "sum"),
                                E_prod_yl=("E_allmiss_yearlayer", lambda s: float(np.prod(s))),
                                E_prod_g=("E_allmiss_global", lambda s: float(np.prod(s))),
                                k0=("k0", "sum"), hits=("hits", "sum"), moist=("moist_mean", "mean"), share_le3=("share_le3", "mean"),
                                yhat=("yhat", "mean")).reset_index()
M3 = M[M.length == 3].copy()
M3["all3"] = (M3.allmiss == 3).astype(int)
obs3 = int(M3.all3.sum())
e3_yl = float(M3.E_prod_yl.sum()); e3_g = float(M3.E_prod_g.sum())
v3 = float((M3.E_prod_yl * (1 - M3.E_prod_yl)).sum())
# distribution of allmiss count per 3-day meeting
R["meetings"] = dict(n_meetings=len(M), len_dist=M.length.value_counts().sort_index().to_dict(), n3=len(M3), obs_all3=obs3,
                     exp_all3_global=e3_g, exp_all3_yl=e3_yl, z=(obs3 - e3_yl) / np.sqrt(v3),
                     p=2 * stats.norm.sf(abs((obs3 - e3_yl) / np.sqrt(v3))),
                     dist3=M3.allmiss.value_counts().sort_index().to_dict(),
                     all3_list=M3[M3.all3 == 1][["start", "end", "k0", "moist", "share_le3", "yhat"]].assign(start=lambda x: x.start.dt.date.astype(str), end=lambda x: x.end.dt.date.astype(str)).to_dict("records"))
# expected dist of number of allmiss days per meeting via simulation of independent days with yl probs is approximate (days not independent if within-day ok). Use Poisson-binomial over days with q.
# simulate meeting-level counts
qs = D.E_allmiss_yearlayer.values
simZ = rng.random((NSIM, ND)) < qs
mid = D.meeting_id.values
m3ids = M3.meeting_id.values
sim_counts = []
for m in m3ids:
    sim_counts.append(simZ[:, mid == m].sum(1))
sim_counts = np.array(sim_counts).T
R["meetings"]["dist3_sim"] = {int(k): float((sim_counts == k).sum(1).mean()) for k in range(4)}
# meetings with all days allmiss for length 5
M5 = M[M.length == 5]
R["meetings"]["len5"] = M5[["start", "length", "allmiss"]].assign(start=lambda x: x.start.dt.date.astype(str)).to_dict("records")

# ---------- 3. moisture × layer ----------
def band(x, edges, labels):
    return pd.cut(x, bins=edges, labels=labels, right=False)
mb_edges = [-np.inf, 1.0, 1.5, 2.0, 2.5, 3.0, np.inf]
mb_labels = ["<1.0%", "1.0〜<1.5%", "1.5〜<2.0%", "2.0〜<2.5%", "2.5〜<3.0%", "≥3.0%"]
D["moist_mean_band"] = band(D.moist_mean, mb_edges, mb_labels).astype(object).fillna("公式水分なし")
D["moist_max_band"] = band(D.moist_max, [-np.inf, 1.5, 2.0, 2.5, 3.0, np.inf], ["<1.5%", "1.5〜<2.0%", "2.0〜<2.5%", "2.5〜<3.0%", "≥3.0%"]).astype(object).fillna("公式水分なし")
D["moist_range_band"] = band(D.moist_range, [-np.inf, 0.05, 0.15, 0.25, np.inf], ["0%", "0.1%", "0.2%", "≥0.3%"]).astype(object).fillna("公式水分なし")
D["yhat_band"] = band(D.yhat, mb_edges, mb_labels).astype(object).fillna("yhatなし")
D["moist_change_band"] = band(D.moist_change_prev, [-np.inf, -0.5, -0.2, 0.2, 0.5, np.inf], ["≤−0.5", "−0.5〜<−0.2", "−0.2〜<+0.2", "+0.2〜<+0.5", "≥+0.5"]).astype(object).fillna("不明")
D["share_le3_band"] = band(D.share_le3, [-np.inf, 0.5, 0.6, np.inf], ["≤50%", "50〜60%", ">60%"]).astype(object)
D["share_ge4_band"] = band(D.share_ge4, [-np.inf, 0.34, 0.5, np.inf], ["<34%", "34〜50%", ">50%"]).astype(object)
D["graded_band"] = D.has_graded.map({0: "重賞なし", 1: "重賞あり"})
btabs = {}
for col in ["moist_mean_band", "moist_max_band", "moist_range_band", "yhat_band", "moist_change_band", "share_le3_band", "share_ge4_band", "graded_band"]:
    t = grp_table(col)
    btabs[col] = dict(table=t, homog=chi2_homog(t), vs_yl=chi2_vs_expected(t, "exp_yl"))
# cross moisture mean band x share_le3 band
cx = D.groupby(["moist_mean_band", "share_le3_band"]).agg(days=("allmiss", "size"), allmiss=("allmiss", "sum"), exp_yl=("E_allmiss_yearlayer", "sum"), k0=("k0", "sum"), races=("n", "sum")).reset_index()
cx["rate"] = cx.allmiss / cx.days
R["cross"] = cx
R["btabs"] = btabs

# clustering of all-miss days
feat = ["moist_mean", "moist_range", "share_le3", "field_mean", "gap14_mean"]
Z_days = D[D.allmiss == 1].copy()
imp = {}
for f in feat:
    med = D[f].median(); imp[f] = float(med)
    Z_days[f + "_imp"] = Z_days[f].fillna(med)
Xf = Z_days[[f + "_imp" for f in feat]].values
Xs = StandardScaler().fit_transform(Xf)
clust_info = {}
for k in [2, 3, 4, 5]:
    km = KMeans(n_clusters=k, n_init=50, random_state=20261227).fit(Xs)
    hc = AgglomerativeClustering(n_clusters=k, linkage="ward").fit(Xs)
    clust_info[k] = dict(km_sil=float(silhouette_score(Xs, km.labels_)), hc_sil=float(silhouette_score(Xs, hc.labels_)),
                         km_sizes=np.bincount(km.labels_).tolist(), inertia=float(km.inertia_))
R["clust_info"] = clust_info
K = 4
km = KMeans(n_clusters=K, n_init=50, random_state=20261227).fit(Xs)
hc = AgglomerativeClustering(n_clusters=K, linkage="ward").fit(Xs)
# order clusters by size desc
order = np.argsort(-np.bincount(km.labels_))
remap = {old: new + 1 for new, old in enumerate(order)}
Z_days["cluster_kmeans"] = [remap[c] for c in km.labels_]
Z_days["cluster_ward"] = hc.labels_ + 1
km3 = KMeans(n_clusters=3, n_init=50, random_state=20261227).fit(Xs)
order3 = np.argsort(-np.bincount(km3.labels_))
remap3 = {old: new + 1 for new, old in enumerate(order3)}
Z_days["cluster_kmeans3"] = [remap3[c] for c in km3.labels_]
# agreement kmeans vs ward
from sklearn.metrics import adjusted_rand_score
R["ari_km_ward4"] = float(adjusted_rand_score(km.labels_, hc.labels_))
# assign ALL days to nearest centroid to see all-miss rate by region of feature space
scaler = StandardScaler().fit(Xf)
Dall = D.copy()
for f in feat:
    Dall[f + "_imp"] = Dall[f].fillna(imp[f])
Xall = scaler.transform(Dall[[f + "_imp" for f in feat]].values)
Dall["region_k4"] = [remap[c] for c in km.predict(Xall)]
Dall["region_k3"] = [remap3[c] for c in km3.predict(Xall)]
D["region_k4"] = Dall["region_k4"].values
D["region_k3"] = Dall["region_k3"].values
def prof(df, col):
    t = df.groupby(col).agg(days=("allmiss", "size"), moist_mean=("moist_mean", "mean"), moist_range=("moist_range", "mean"),
                            share_le3=("share_le3", "mean"), field_mean=("field_mean", "mean"), gap14_mean=("gap14_mean", "mean"),
                            yhat=("yhat", "mean"), k0_mean=("k0", "mean"), dense3=("k0", lambda s: float((s >= 3).mean()))).reset_index()
    return t
R["prof4"] = prof(Z_days, "cluster_kmeans")
R["prof3"] = prof(Z_days, "cluster_kmeans3")
R["prof4_ward"] = prof(Z_days, "cluster_ward")
reg = D.groupby("region_k4").agg(days=("allmiss", "size"), allmiss=("allmiss", "sum"), exp_yl=("E_allmiss_yearlayer", "sum"),
                                 moist_mean=("moist_mean", "mean"), share_le3=("share_le3", "mean"), gap14_mean=("gap14_mean", "mean"),
                                 field_mean=("field_mean", "mean"), k0_mean=("k0", "mean")).reset_index()
reg["rate"] = reg.allmiss / reg.days
R["region4"] = reg
reg3 = D.groupby("region_k3").agg(days=("allmiss", "size"), allmiss=("allmiss", "sum"), exp_yl=("E_allmiss_yearlayer", "sum"),
                                  moist_mean=("moist_mean", "mean"), share_le3=("share_le3", "mean"), gap14_mean=("gap14_mean", "mean"),
                                  field_mean=("field_mean", "mean")).reset_index()
reg3["rate"] = reg3.allmiss / reg3.days
R["region3"] = reg3
R["region4_homog"] = chi2_homog(reg)
# cluster profile by year
R["prof4_year"] = pd.crosstab(Z_days.cluster_kmeans, Z_days.year)
# non-allmiss profile for comparison
R["nonmiss_profile"] = D[D.allmiss == 0][feat + ["yhat", "k0"]].mean().to_dict()
R["miss_profile"] = D[D.allmiss == 1][feat + ["yhat", "k0"]].mean().to_dict()
# feature differences allmiss vs not, Mann-Whitney
mw = {}
for f in feat + ["yhat", "moist_max", "moist_change_prev", "share_ge4", "n_graded"]:
    a = D.loc[D.allmiss == 1, f].dropna(); b = D.loc[D.allmiss == 0, f].dropna()
    u, p = stats.mannwhitneyu(a, b)
    auc = u / (len(a) * len(b))  # P(allmiss day feature > non)
    mw[f] = dict(mean_miss=float(a.mean()), mean_non=float(b.mean()), p=float(p), auc_miss_higher=float(auc), n_miss=len(a), n_non=len(b))
R["mw"] = mw

# ---------- 4. k0 dense ----------
k0dist_obs = D.k0.clip(upper=4).value_counts().sort_index().to_dict()
k0dist_sim = {int(k): float((np.clip(simK, 0, 4) == k).sum(1).mean()) for k in range(5)}
# also global-prob simulation
R["k0dist_obs"] = k0dist_obs; R["k0dist_sim_yl"] = k0dist_sim
simK_g = sim_daily(d.p_k0_g.values, ND)
R["k0dist_sim_global"] = {int(k): float((np.clip(simK_g, 0, 4) == k).sum(1).mean()) for k in range(5)}
# chi-square GOF on categories using mean simulated expected (simulated p via counts)
cats_obs = np.array([k0dist_obs.get(k, 0) for k in range(5)], float)
cats_exp = np.array([k0dist_sim[k] for k in range(5)])
gof = float((((cats_obs - cats_exp) ** 2) / cats_exp).sum())
# simulated GOF distribution
sim_gof = []
for s in range(2000):
    c = np.array([(np.clip(simK[s], 0, 4) == k).sum() for k in range(5)], float)
    sim_gof.append((((c - cats_exp) ** 2) / cats_exp).sum())
R["k0_gof"] = dict(stat=gof, p_mc=float((np.array(sim_gof) >= gof).mean()), exp=cats_exp.tolist(), obs=cats_obs.tolist())
# dispersion: Pearson statistic sum (k0 - E)^2 / V
E = D.E_k0_yearlayer.values; V = D.V_k0_yearlayer.values
pear = float((((D.k0 - E) ** 2) / V).sum())
disp = pear / ND
sim_pear = (((simK - E) ** 2) / V).sum(1)
R["k0_dispersion"] = dict(pearson=pear, df=ND, dispersion=disp, var_obs=float(D.k0.var(ddof=1)), var_sim=float(simK.var(1, ddof=1).mean()),
                          p_mc=float((sim_pear >= pear).mean()), mean_obs=float(D.k0.mean()), mean_exp=float(E.mean()))
# global version
Eg = D.E_k0_global.values
# variance under global binomial per day: n*p0*(1-p0)
Vg = D.n.values * p0_glob * (1 - p0_glob)
pear_g = float((((D.k0 - Eg) ** 2) / Vg).sum())
R["k0_dispersion_global"] = dict(pearson=pear_g, dispersion=pear_g / ND)
dense = {}
for thr in [2, 3, 4]:
    o = int((D.k0 >= thr).sum())
    s = (simK >= thr).sum(1)
    sg = (simK_g >= thr).sum(1)
    dense[thr] = dict(obs=o, exp_yl=float(s.mean()), p_ge=float((s >= o).mean()), exp_global=float(sg.mean()), p_ge_global=float((sg >= o).mean()))
R["dense"] = dense
D["dense3"] = (D.k0 >= 3).astype(int)
D["dense4"] = (D.k0 >= 4).astype(int)
# dense day features
def cmp_dense(flag):
    a = D[D[flag] == 1]; b = D[D[flag] == 0]
    rows = []
    for f in ["moist_mean", "moist_max", "moist_range", "yhat", "share_le3", "field_mean", "gap14_mean", "moist_change_prev", "n"]:
        x = a[f].dropna(); y = b[f].dropna()
        u, p = stats.mannwhitneyu(x, y)
        rows.append(dict(feature=f, dense_mean=float(x.mean()), other_mean=float(y.mean()), p=float(p), n_dense=len(x)))
    return pd.DataFrame(rows)
R["dense3_feat"] = cmp_dense("dense3")
R["dense4_feat"] = cmp_dense("dense4")
dtabs = {}
for col in ["moist_mean_band", "yhat_band", "share_le3_band", "season", "year", "graded_band"]:
    t = D.groupby(col).agg(days=("dense3", "size"), dense3=("dense3", "sum"), dense4=("dense4", "sum"), k0=("k0", "sum"), races=("n", "sum"), allmiss=("allmiss", "sum")).reset_index()
    t["dense3_rate"] = t.dense3 / t.days
    t["k0_rate"] = t.k0 / t.races
    tab = np.vstack([t.dense3.values, t.days.values - t.dense3.values])
    try:
        c, p, dof, _ = stats.chi2_contingency(tab)
    except Exception:
        c, p, dof = np.nan, np.nan, np.nan
    dtabs[col] = dict(table=t, chi=(float(c), int(dof), float(p)))
R["dtabs"] = dtabs
# overlap
R["overlap"] = dict(dense3=int(D.dense3.sum()), dense3_allmiss=int(((D.dense3 == 1) & (D.allmiss == 1)).sum()),
                    dense4=int(D.dense4.sum()), dense4_allmiss=int(((D.dense4 == 1) & (D.allmiss == 1)).sum()),
                    allmiss=NZ, allmiss_with_k0ge1=int(((D.allmiss == 1) & (D.k0 >= 1)).sum()),
                    allmiss_k0_dist=D[D.allmiss == 1].k0.value_counts().sort_index().to_dict(),
                    nonallmiss_dense3=int(((D.dense3 == 1) & (D.allmiss == 0)).sum()))
top = D.sort_values(["k0", "date"], ascending=[False, True]).head(12)
R["top_k0"] = top[["date", "n", "hits", "k0", "allmiss", "moist_mean", "moist_max", "yhat", "share_le3", "n_graded", "field_mean", "gap14_mean", "dow", "day_in_meeting"]].assign(date=lambda x: x.date.dt.date.astype(str)).to_dict("records")
# k0 serial clustering: lag1 autocorr of daily k0
def ac1(x):
    return float(np.corrcoef(x[:-1], x[1:])[0, 1])
obs_ac = ac1(D.k0.values)
sim_ac = np.array([ac1(simK[s]) for s in range(5000)])
# permutation within year
perm_ac = []
for s in range(5000):
    xp = D.k0.values.copy().astype(float)
    for y in D.year.unique():
        ix = np.where(D.year.values == y)[0]
        xp[ix] = rng.permutation(xp[ix])
    perm_ac.append(ac1(xp))
R["k0_ac1"] = dict(obs=obs_ac, sim_indep_mean=float(sim_ac.mean()), p_sim=float((sim_ac >= obs_ac).mean()),
                   perm_year_mean=float(np.mean(perm_ac)), p_perm=float((np.array(perm_ac) >= obs_ac).mean()))
obs_acd = ac1(D.dense3.values.astype(float))
perm_acd = []
for s in range(5000):
    xp = D.dense3.values.copy().astype(float)
    for y in D.year.unique():
        ix = np.where(D.year.values == y)[0]
        xp[ix] = rng.permutation(xp[ix])
    perm_acd.append(ac1(xp))
R["dense3_ac1"] = dict(obs=obs_acd, perm_year_mean=float(np.mean(perm_acd)), p_perm=float((np.array(perm_acd) >= obs_acd).mean()))

# ---------- 5. point-in-time discrimination ----------
# features known by morning: yhat, prev meeting moisture, yhat - prev moisture, share_le3, has_graded, field_mean, gap14_mean (model scores computable pre-race), dow, day_in_meeting, month, prev day allmiss/k0 (previous meeting day results known)
P = D.copy()
P["is_train"] = P.year <= 2025
feat_sets = {
    "朝情報のみ(前日帯yhat・前開催日水分・層構成・頭数・gap・曜日・日目・季節)": ["yhat", "prev_meeting_moist", "yhat_minus_prev_moist", "share_le3", "has_graded", "field_mean", "gap14_mean", "day_in_meeting"],
    "朝情報＋前開催日の結果(全敗・0頭絡み数)": ["yhat", "prev_meeting_moist", "yhat_minus_prev_moist", "share_le3", "has_graded", "field_mean", "gap14_mean", "day_in_meeting", "prev_day_allmiss", "prev_day_k0"],
    "参考: 当日公式水分込み(朝には未確定)": ["yhat", "moist_mean", "moist_range", "share_le3", "has_graded", "field_mean", "gap14_mean", "day_in_meeting"],
}
def fit_eval(target, feats):
    tr = P[P.is_train].copy(); te = P[~P.is_train].copy()
    meds = tr[feats].median()
    Xtr = tr[feats].fillna(meds).values; Xte = te[feats].fillna(meds).values
    sc = StandardScaler().fit(Xtr)
    m = LogisticRegression(C=1.0, max_iter=1000).fit(sc.transform(Xtr), tr[target])
    ptr = m.predict_proba(sc.transform(Xtr))[:, 1]; pte = m.predict_proba(sc.transform(Xte))[:, 1]
    auc_tr = roc_auc_score(tr[target], ptr); auc_te = roc_auc_score(te[target], pte)
    # bootstrap CI for test AUC
    bs = []
    yte = te[target].values
    for _ in range(2000):
        ix = rng.integers(0, len(yte), len(yte))
        if yte[ix].min() == yte[ix].max(): continue
        bs.append(roc_auc_score(yte[ix], pte[ix]))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    # top/bottom tercile by predicted risk on test, thresholds from train
    q1, q2 = np.quantile(ptr, [1 / 3, 2 / 3])
    hi_mask = pte >= q2; lo_mask = pte <= q1
    return dict(auc_train=auc_tr, auc_test=auc_te, ci=(float(lo), float(hi)),
                test_high_rate=float(yte[hi_mask].mean()) if hi_mask.any() else np.nan, test_high_n=int(hi_mask.sum()),
                test_low_rate=float(yte[lo_mask].mean()) if lo_mask.any() else np.nan, test_low_n=int(lo_mask.sum()),
                test_base=float(yte.mean()), test_n=len(yte),
                coef=dict(zip(feats, m.coef_[0].round(3).tolist())))
disc = {}
for tgt in ["allmiss", "dense3"]:
    for name, fs in feat_sets.items():
        disc[(tgt, name)] = fit_eval(tgt, fs)
R["disc"] = disc
# univariate test AUC (2026) for each morning feature, direction chosen on train
uni = []
for f in ["yhat", "prev_meeting_moist", "yhat_minus_prev_moist", "share_le3", "has_graded", "field_mean", "gap14_mean", "prev_day_allmiss", "prev_day_k0", "moist_mean", "moist_range", "day_in_meeting"]:
    row = dict(feature=f)
    for tgt in ["allmiss", "dense3"]:
        tr = P[P.is_train & P[f].notna()]; te = P[~P.is_train & P[f].notna()]
        a_tr = roc_auc_score(tr[tgt], tr[f]); sign = 1 if a_tr >= 0.5 else -1
        row[f"auc_train_{tgt}"] = max(a_tr, 1 - a_tr)
        row[f"auc_test_{tgt}"] = roc_auc_score(te[tgt], sign * te[f])
        row[f"dir_{tgt}"] = "高いほどリスク" if sign == 1 else "低いほどリスク"
    uni.append(row)
R["uni"] = pd.DataFrame(uni)
# rule-based: conditions defined descriptively, evaluated train vs test
rules = {
    "前日帯yhat ≥2.5%": P.yhat >= 2.5,
    "前日帯yhat ≥2.0%": P.yhat >= 2.0,
    "前日帯yhat <1.5%": P.yhat < 1.5,
    "≤3歳比率 >60%": P.share_le3 > 0.6,
    "≤3歳比率 ≤50%": P.share_le3 <= 0.5,
    "平均gap1-4 が下位1/3（接戦寄り）": P.gap14_mean <= P.loc[P.is_train, "gap14_mean"].quantile(1 / 3),
    "前開催日が全敗": P.prev_day_allmiss == 1,
    "前日帯yhat ≥2.0% かつ ≤3歳比率 >60%": (P.yhat >= 2.0) & (P.share_le3 > 0.6),
    "参考: 当日平均公式水分 ≥2.5%": P.moist_mean >= 2.5,
}
rule_rows = []
for name, mask in rules.items():
    mask = mask.fillna(False)
    row = dict(rule=name)
    for per, sel in [("train", P.is_train), ("test", ~P.is_train), ("all", pd.Series(True, index=P.index))]:
        m_in = mask & sel; m_out = (~mask) & sel
        row[f"{per}_n_in"] = int(m_in.sum())
        row[f"{per}_allmiss_in"] = float(P.loc[m_in, "allmiss"].mean()) if m_in.any() else np.nan
        row[f"{per}_allmiss_out"] = float(P.loc[m_out, "allmiss"].mean()) if m_out.any() else np.nan
        row[f"{per}_dense3_in"] = float(P.loc[m_in, "dense3"].mean()) if m_in.any() else np.nan
        row[f"{per}_dense3_out"] = float(P.loc[m_out, "dense3"].mean()) if m_out.any() else np.nan
    # fisher all
    a = int(P.loc[mask, "allmiss"].sum()); b = int(mask.sum()) - a
    c = int(P.loc[~mask, "allmiss"].sum()); dd = int((~mask).sum()) - c
    row["fisher_p_all"] = float(stats.fisher_exact([[a, b], [c, dd]])[1])
    rule_rows.append(row)
R["rules"] = pd.DataFrame(rule_rows)

# ---------- outputs ----------
D_out = D.copy()
D_out["date"] = D_out.date.dt.date.astype(str)
cols = ["date", "year", "month", "season", "dow", "meeting_id", "day_in_meeting", "meeting_len", "n", "hits", "allmiss", "k0", "dense3", "dense4",
        "n_le3", "n_ge4", "n_graded", "share_le3", "share_ge4", "has_graded", "moist_mean", "moist_min", "moist_max", "moist_range", "moist_n",
        "yhat", "prev_meeting_moist", "moist_change_prev", "yhat_minus_prev_moist", "field_mean", "gap14_mean",
        "moist_mean_band", "moist_max_band", "moist_range_band", "yhat_band", "moist_change_band", "share_le3_band", "share_ge4_band",
        "E_allmiss_global", "E_allmiss_layer", "E_allmiss_yearlayer", "E_k0_global", "E_k0_yearlayer", "region_k3", "region_k4",
        "prev_day_allmiss", "prev_day_k0"]
D_out[cols].to_csv(f"{OUT}/daily_summary.csv", index=False, encoding="utf-8-sig")
zc = Z_days[["date", "year", "season", "dow", "day_in_meeting", "n", "k0", "moist_mean", "moist_max", "moist_range", "yhat", "share_le3", "share_ge4", "n_graded", "field_mean", "gap14_mean", "cluster_kmeans3", "cluster_kmeans", "cluster_ward"]].copy()
zc["date"] = zc.date.dt.date.astype(str)
zc.to_csv(f"{OUT}/zero_hit_day_clusters.csv", index=False, encoding="utf-8-sig")
dk = D[D.k0 >= 3][["date", "year", "season", "dow", "day_in_meeting", "n", "hits", "allmiss", "k0", "dense4", "moist_mean", "moist_max", "moist_range", "yhat", "share_le3", "n_le3", "n_ge4", "n_graded", "field_mean", "gap14_mean", "region_k4"]].sort_values(["k0", "date"], ascending=[False, True]).copy()
dk["date"] = dk.date.dt.date.astype(str)
dk.to_csv(f"{OUT}/dense_k0_days.csv", index=False, encoding="utf-8-sig")

after = {p: sha(p) for p in PROT + [MLOG, SRC]}
R["integrity"] = {p: dict(before=before[p], after=after[p], same=before[p] == after[p]) for p in before}

import pickle
with open(f"{OUT}/_results.pkl", "wb") as f:
    pickle.dump(R, f)
print("done", ND, NZ)
print(json.dumps({k: R["integrity"][k]["same"] for k in R["integrity"]}, indent=1))
