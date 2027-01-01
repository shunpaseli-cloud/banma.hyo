#!/usr/bin/env python3
"""BOXへの加点の前向き試算。選択ルールは preregistered_rule.md に固定済み。"""
import pandas as pd, numpy as np, json
OUT = "/home/workdir/banma-hyo/validations/dug_data_effect_20270101/"
m = pd.read_pickle(OUT + "horse_features.pkl")
if "date" not in m.columns:
    m["date"] = m["date_x"]
m["date"] = m.date.astype(str)
race = pd.read_csv("/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv")
race["pays_l"] = race.pays.map(json.loads)

FEATS = [
 "career_top3_rate","career_win_rate","career_starts","career_top3_count",
 "hist_top3_rate","hist_win_rate","hist_starts","hist_best_time","hist_last_time","hist_mean_time",
 "jockey_top3_rate","jockey_win_rate","jockey_rides",
 "sire_top3_rate","dam_top3_rate","damsire_top3_rate","breeder_top3_rate","owner_top3_rate","trainer_top3_rate",
 "apt_rh","apt_wind","apt_pressure",
]
WEIGHTS = [0.0, 0.05, 0.10, 0.20, 0.40]
HALVES = ["2023前半","2023後半","2024前半","2024後半","2025前半","2025後半","2026前半","2026後半"]
TEST = HALVES[2:]

m["placed"] = (m.finish <= 3).astype(int)
m.loc[m.finish.isna(), "placed"] = 0

def race_z(s):
    g = s.groupby(m.rid)
    mu = g.transform("mean")
    sd = g.transform("std")
    z = (s - mu) / sd
    return z.where(sd > 0, 0.0).fillna(0.0)

m["score_z"] = race_z(m.score)

def pct_rank(s):
    # percentile in [0,1], average ties, missing stays nan
    r = s.groupby(m.rid).rank(method="average", ascending=True)
    n = s.groupby(m.rid).transform(lambda x: x.notna().sum())
    pct = (r - 1) / (n - 1)
    pct = pct.where(n > 1, 0.5)
    return pct

# pays lookup
pays = {}
for r in race.itertuples():
    d = {}
    for combo, p in r.pays_l:
        d[frozenset(int(x) for x in combo)] = float(p)
    pays[r.rid] = d

placed_sets = m[m.placed == 1].groupby("rid").umaban.apply(lambda s: set(int(x) for x in s)).to_dict()
base_box = m[m.in_box == 1].groupby("rid").umaban.apply(lambda s: frozenset(int(x) for x in s)).to_dict()

def eval_box(rid, bs):
    pay = pays[rid].get(bs, 0.0)
    hit = int(pay > 0)
    inv = len(set(bs) & placed_sets.get(rid, set()))
    return hit, pay, int(inv == 0)

# baseline reproduction
bh = bp = bz = 0
for rid, bs in base_box.items():
    hit, pay, zero = eval_box(rid, bs)
    bh += hit; bp += pay; bz += zero
print("baseline hits", bh, "pay", bp, "roi", bp/(600*len(base_box)), "zero_recount", bz, "races", len(base_box))
assert bh == 456

# horse order arrays
m = m.sort_values(["rid","model_rank","umaban"]).reset_index(drop=True)
rid_arr = m.rid.to_numpy()
uma_arr = m.umaban.to_numpy(int)
rank_arr = m.model_rank.to_numpy(int)
score_z = m.score_z.to_numpy(float)
half_arr = m.half.to_numpy()

# race index groups
from collections import OrderedDict
groups = OrderedDict()
for i, rid in enumerate(rid_arr):
    groups.setdefault(rid, []).append(i)
race_ids = list(groups.keys())
race_slices = [np.array(groups[r]) for r in race_ids]
race_half = {r: race.set_index("rid").loc[r, "half"] for r in race_ids}
race_meta = race.set_index("rid")

def boxes_from_score(adj):
    out = {}
    for rid, idx in zip(race_ids, race_slices):
        sc = adj[idx]
        # sort by score desc, model_rank asc, umaban asc
        order = np.lexsort((uma_arr[idx], rank_arr[idx], -sc))
        top = idx[order[:3]]
        out[rid] = frozenset(int(uma_arr[i]) for i in top)
    return out

def outcomes(boxmap):
    rows = []
    for rid in race_ids:
        hit, pay, zero = eval_box(rid, boxmap[rid])
        rows.append((rid, hit, pay, zero))
    return pd.DataFrame(rows, columns=["rid","hit","pay","zero"])

# direction per feature per test half, from prior data only, using within-race z AUC
def auc_score(y, x):
    mask = np.isfinite(x) & np.isfinite(y)
    y = y[mask]; x = x[mask]
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    r = np.empty(len(x))
    i = 0
    while i < len(x):
        j = i
        while j+1 < len(x) and xs[j+1] == xs[i]:
            j += 1
        r[i:j+1] = (i + j) / 2 + 1
        i = j + 1
    ranks = np.empty(len(x)); ranks[order] = r
    return float((ranks[y==1].sum() - n1*(n1+1)/2) / (n1*n0))

# Precompute percentile (ascending raw). Direction flips it.
pct = {}
for f in FEATS:
    pct[f] = pct_rank(m[f]).to_numpy(float)
    pct[f] = np.where(np.isfinite(pct[f]), pct[f], 0.5)

base_out = outcomes(base_box)
base_out["half"] = base_out.rid.map(race_half)

# candidate outcomes: key (feature, test_half_for_direction, weight) 
# Direction depends on training window, so recompute per test half.
all_rows = []
sel_rows = []
direction_rows = []

# cache candidate race outcomes for each (feature, direction, weight)
cache = {}

def candidate_outcomes(f, direction, w):
    key = (f, direction, w)
    if key in cache:
        return cache[key]
    if w == 0:
        out = base_out.copy()
    else:
        p = pct[f]
        signed = p if direction > 0 else (1 - p)
        adj = score_z + w * (signed - 0.5)
        out = outcomes(boxes_from_score(adj))
        out["half"] = out.rid.map(race_half)
    cache[key] = out
    return out

for th in TEST:
    prior = HALVES[:HALVES.index(th)]
    train_mask_h = m.half.isin(prior)
    for f in FEATS:
        z = race_z(m[f]).to_numpy(float)
        auc = auc_score(m.loc[train_mask_h, "placed"].to_numpy(float), z[train_mask_h.to_numpy()])
        direction = 1 if (auc >= 0.5 or not np.isfinite(auc)) else -1
        direction_rows.append(dict(test_half=th, feature=f, train_auc=auc, direction=direction))
        for w in WEIGHTS:
            out = candidate_outcomes(f, direction, w)
            tr = out[out.half.isin(prior)]
            te = out[out.half == th]
            all_rows.append(dict(test_half=th, feature=f, weight=w, direction=direction,
                                 train_races=len(tr), train_hits=int(tr.hit.sum()), train_pay=float(tr.pay.sum()),
                                 test_races=len(te), test_hits=int(te.hit.sum()), test_pay=float(te.pay.sum()), test_zero=int(te.zero.sum())))

cand = pd.DataFrame(all_rows)
cand.to_csv(OUT + "forward_train_candidate_metrics.csv", index=False)
pd.DataFrame(direction_rows).to_csv(OUT + "forward_directions.csv", index=False)

def pick(df):
    d = df.copy()
    d["abs_w"] = d.weight.abs()
    d["is_zero"] = (d.weight == 0).astype(int)
    d = d.sort_values(["train_hits","train_pay","abs_w","is_zero"], ascending=[False, False, True, False])
    return d.iloc[0]

# per feature selection
selections = []
for th in TEST:
    sub = cand[cand.test_half == th]
    for f in FEATS:
        row = pick(sub[sub.feature == f])
        selections.append(dict(scope="feature", test_half=th, feature=row.feature, weight=float(row.weight), direction=int(row.direction),
                               train_hits=int(row.train_hits), train_pay=float(row.train_pay)))
    row = pick(sub)
    selections.append(dict(scope="global", test_half=th, feature=row.feature, weight=float(row.weight), direction=int(row.direction),
                           train_hits=int(row.train_hits), train_pay=float(row.train_pay)))
sel = pd.DataFrame(selections)
sel.to_csv(OUT + "forward_selections.csv", index=False)
print(sel.to_string(index=False))

# build forward race-level for each feature and global
fwd_parts = []
for scope, feats in [("feature", FEATS), ("global", ["__global__"])]:
    for f in feats:
        for th in TEST:
            s = sel[(sel.scope == scope) & (sel.feature == f if scope=="feature" else sel.scope == scope) & (sel.test_half == th)]
            if scope == "global":
                s = sel[(sel.scope == "global") & (sel.test_half == th)]
            else:
                s = sel[(sel.scope == "feature") & (sel.feature == f) & (sel.test_half == th)]
            row = s.iloc[0]
            out = candidate_outcomes(row.feature, int(row.direction), float(row.weight))
            te = out[out.half == th].copy()
            te["scope"] = scope
            te["selected_feature"] = row.feature
            te["eval_feature"] = f if scope == "feature" else "GLOBAL"
            te["weight"] = float(row.weight)
            te["direction"] = int(row.direction)
            fwd_parts.append(te)

fwd = pd.concat(fwd_parts, ignore_index=True)
# attach meta and baseline
meta = race[["rid","date","layer","half","band_prerace","band_official","hit","pay","zero"]].rename(columns={"hit":"base_hit","pay":"base_pay","zero":"base_zero"})
# baseline zero from file is 691 definition. recompute recount
base_re = base_out.rename(columns={"hit":"base_hit_re","pay":"base_pay_re","zero":"base_zero_re"})[["rid","base_hit_re","base_pay_re","base_zero_re"]]
fwd = fwd.merge(meta, on="rid", how="left").merge(base_re, on="rid", how="left")
fwd.to_csv(OUT + "forward_race_level.csv", index=False)

def summarize(d, label):
    n = len(d)
    return dict(label=label, races=n,
                hits=int(d.hit.sum()), hit_rate=d.hit.mean()*100,
                roi=d.pay.sum()/(600*n)*100,
                zero=int(d.zero.sum()),
                base_hits=int(d.base_hit_re.sum()), base_hit_rate=d.base_hit_re.mean()*100,
                base_roi=d.base_pay_re.sum()/(600*n)*100,
                base_zero=int(d.base_zero_re.sum()),
                d_hits=int(d.hit.sum()-d.base_hit_re.sum()),
                d_roi=d.pay.sum()/(600*n)*100 - d.base_pay_re.sum()/(600*n)*100,
                d_zero=int(d.zero.sum()-d.base_zero_re.sum()))

summ = []
for (scope, ef), d in fwd.groupby(["scope","eval_feature"]):
    rec = summarize(d, "forward")
    rec.update(scope=scope, feature=ef)
    summ.append(rec)
S = pd.DataFrame(summ)
S.to_csv(OUT + "forward_summary.csv", index=False)
print(S.sort_values("d_hits", ascending=False).to_string(index=False))

# breakdown
br = []
for (scope, ef), d in fwd.groupby(["scope","eval_feature"]):
    for col, scope_name in [("layer","層"), ("band_prerace","水分帯_発走前"), ("half","半期")]:
        for g, sub in d.groupby(col):
            rec = summarize(sub, scope_name)
            rec.update(scope=scope, feature=ef, slice=g)
            br.append(rec)
pd.DataFrame(br).to_csv(OUT + "forward_breakdown.csv", index=False)

# bootstrap by meeting day on forward period
rng = np.random.default_rng(20270101)
boot_rows = []
for (scope, ef), d in fwd.groupby(["scope","eval_feature"]):
    days = d.date.unique()
    by = {day: sub for day, sub in d.groupby("date")}
    d_hits = []
    d_roi = []
    d_zero = []
    for b in range(1000):
        samp = rng.choice(days, size=len(days), replace=True)
        parts = [by[x] for x in samp]
        ss = pd.concat(parts, ignore_index=True)
        n = len(ss)
        d_hits.append(ss.hit.sum() - ss.base_hit_re.sum())
        d_roi.append(ss.pay.sum()/(600*n)*100 - ss.base_pay_re.sum()/(600*n)*100)
        d_zero.append(ss.zero.sum() - ss.base_zero_re.sum())
    d_hits = np.array(d_hits); d_roi = np.array(d_roi); d_zero = np.array(d_zero)
    boot_rows.append(dict(scope=scope, feature=ef,
                          d_hits_mean=d_hits.mean(), d_hits_p025=np.quantile(d_hits, 0.025), d_hits_p975=np.quantile(d_hits, 0.975),
                          p_hits_gt0=float((d_hits > 0).mean()),
                          d_roi_mean=d_roi.mean(), d_roi_p025=np.quantile(d_roi, 0.025), d_roi_p975=np.quantile(d_roi, 0.975),
                          p_roi_gt0=float((d_roi > 0).mean()),
                          d_zero_mean=d_zero.mean(), d_zero_p025=np.quantile(d_zero, 0.025), d_zero_p975=np.quantile(d_zero, 0.975),
                          p_zero_lt0=float((d_zero < 0).mean())))
B = pd.DataFrame(boot_rows)
B.to_csv(OUT + "bootstrap_by_meeting_day.csv", index=False)
print(B.to_string(index=False))

# full-period reference: best weight per feature on all data, using direction from all data. Label as reference.
ref_rows = []
for f in FEATS:
    z = race_z(m[f]).to_numpy(float)
    auc = auc_score(m.placed.to_numpy(float), z)
    direction = 1 if auc >= 0.5 else -1
    for w in WEIGHTS:
        out = candidate_outcomes(f, direction, w)
        ref_rows.append(dict(feature=f, weight=w, direction=direction, races=len(out), hits=int(out.hit.sum()),
                             hit_rate=out.hit.mean()*100, roi=out.pay.sum()/(600*len(out))*100, zero=int(out.zero.sum()),
                             pay=float(out.pay.sum())))
ref = pd.DataFrame(ref_rows)
ref.to_csv(OUT + "reference_fullperiod_grid.csv", index=False)
print("done")
