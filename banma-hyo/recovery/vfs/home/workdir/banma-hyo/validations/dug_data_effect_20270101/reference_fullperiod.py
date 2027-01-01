#!/usr/bin/env python3
"""全期間を見て選ぶ参考値。前向き判定には使わない。"""
import pandas as pd, numpy as np, json, os
OUT = "/home/workdir/banma-hyo/validations/dug_data_effect_20270101/"
m = pd.read_pickle(OUT + "horse_features.pkl")
if "date" not in m.columns:
    m["date"] = m["date_x"]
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
m["placed"] = (m.finish <= 3).astype(int)
m.loc[m.finish.isna(), "placed"] = 0

def race_z(s):
    g = s.groupby(m.rid)
    mu = g.transform("mean"); sd = g.transform("std")
    z = (s - mu) / sd
    return z.where(sd > 0, 0.0).fillna(0.0)

def pct_rank(s):
    r = s.groupby(m.rid).rank(method="average", ascending=True)
    n = s.groupby(m.rid).transform(lambda x: x.notna().sum())
    pct = (r - 1) / (n - 1)
    pct = pct.where(n > 1, 0.5)
    return pct

def auc_score(y, x):
    mask = np.isfinite(x) & np.isfinite(y)
    y = y[mask]; x = x[mask]
    n1 = y.sum(); n0 = len(y) - n1
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    rr = np.empty(len(x)); i = 0
    while i < len(x):
        j = i
        while j+1 < len(x) and xs[j+1] == xs[i]:
            j += 1
        rr[i:j+1] = (i + j) / 2 + 1
        i = j + 1
    ranks = np.empty(len(x)); ranks[order] = rr
    return float((ranks[y==1].sum() - n1*(n1+1)/2) / (n1*n0))

pays = {}
for r in race.itertuples():
    pays[r.rid] = {frozenset(int(x) for x in combo): float(p) for combo, p in r.pays_l}
placed_sets = m[m.placed==1].groupby("rid").umaban.apply(lambda s: set(int(x) for x in s)).to_dict()
base_box = m[m.in_box==1].groupby("rid").umaban.apply(lambda s: frozenset(int(x) for x in s)).to_dict()

m = m.sort_values(["rid","model_rank","umaban"]).reset_index(drop=True)
m["score_z"] = race_z(m.score)
groups = {}
for i, rid in enumerate(m.rid.to_numpy()):
    groups.setdefault(rid, []).append(i)
race_ids = list(groups)
meta = race.set_index("rid")

def eval_boxes(boxmap):
    rows=[]
    for rid in race_ids:
        bs = boxmap[rid]
        pay = pays[rid].get(bs, 0.0)
        hit = int(pay>0)
        zero = int(len(set(bs) & placed_sets.get(rid, set()))==0)
        rows.append((rid, hit, pay, zero, meta.loc[rid,"layer"], meta.loc[rid,"band_prerace"], meta.loc[rid,"half"]))
    return pd.DataFrame(rows, columns=["rid","hit","pay","zero","layer","band_prerace","half"])

def boxes_from_score(adj):
    uma = m.umaban.to_numpy(int); rank = m.model_rank.to_numpy(int)
    out={}
    for rid, idx in groups.items():
        idx=np.array(idx)
        order=np.lexsort((uma[idx], rank[idx], -adj[idx]))
        top=idx[order[:3]]
        out[rid]=frozenset(int(uma[i]) for i in top)
    return out

base = eval_boxes(base_box)
rows=[]
layer_rows=[]
for f in FEATS:
    auc = auc_score(m.placed.to_numpy(float), race_z(m[f]).to_numpy(float))
    direction = 1 if auc >= 0.5 else -1
    p = pct_rank(m[f]).to_numpy(float)
    p = np.where(np.isfinite(p), p, 0.5)
    signed = p if direction>0 else (1-p)
    for w in WEIGHTS:
        if w==0:
            out=base
        else:
            adj = m.score_z.to_numpy(float) + w*(signed-0.5)
            out = eval_boxes(boxes_from_score(adj))
        n=len(out)
        rows.append(dict(feature=f, weight=w, direction=direction, races=n, hits=int(out.hit.sum()),
                         hit_rate=round(out.hit.mean()*100,2), roi=round(out.pay.sum()/(600*n)*100,2),
                         zero=int(out.zero.sum()), pay=float(out.pay.sum())))
        for layer, sub in out.groupby("layer"):
            nn=len(sub)
            layer_rows.append(dict(feature=f, weight=w, layer=layer, races=nn, hits=int(sub.hit.sum()),
                                   roi=round(sub.pay.sum()/(600*nn)*100,2), zero=int(sub.zero.sum())))
ref=pd.DataFrame(rows)
path=OUT+"reference_fullperiod_grid.csv"
assert not os.path.exists(path)
ref.to_csv(path, index=False)
pd.DataFrame(layer_rows).to_csv(OUT+"reference_fullperiod_by_layer.csv", index=False)
# best by hits then roi per feature
best=[]
for f, d in ref.groupby("feature"):
    d=d.sort_values(["hits","roi","weight"], ascending=[False, False, True])
    best.append(d.iloc[0])
bb=pd.DataFrame(best).sort_values("hits", ascending=False)
print(bb.to_string(index=False))
print("--- base", int(base.hit.sum()), round(base.pay.sum()/(600*len(base))*100,2), int(base.zero.sum()))
