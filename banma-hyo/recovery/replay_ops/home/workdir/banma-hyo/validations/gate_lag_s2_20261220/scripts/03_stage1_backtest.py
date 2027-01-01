#!/usr/bin/env python3
"""Stage1-fixed variant: >=4yo flat only, if morning v2 stage1 >= 2.7 then band = stage1 else yhat.
Compare with the previous S2 (stage2 for 2R+, stage1 for 1R) variant. Read-only."""
import json, math, pickle, numpy as np, pandas as pd
from collections import defaultdict
MY = "/home/workdir/banma-hyo/validations/gate_lag_s2_20261220"
SRC = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220/work"
YH = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/work"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"

rt = pd.read_csv(f"{MY}/work/race_table_with_s2raw.csv")
hr = pd.read_csv(f"{SRC}/horse_ranks.csv")
ms = np.load("/workspace/banma_heavy_track/explore_loop_20261201/outputs/moisture_sources.npz", allow_pickle=True)
z = np.load(f"{YH}/y_walk_ext_20261221.npz", allow_pickle=True)
n = len(ms["S2"])
assert np.nanmean(np.isclose(z["S2_raw"][:n], ms["S2"], equal_nan=True)) == 1.0
s1 = pd.DataFrame({"rid": z["rid"][:n], "S1_raw": ms["S1"]}).drop_duplicates("rid")
rt = rt.drop(columns=[c for c in ["S1_raw"] if c in rt]).merge(s1, on="rid", how="left")
round01 = lambda v: np.nan if pd.isna(v) else math.floor(max(.5, min(8, v)) * 10 + .5) / 10
rt["S1_round"] = rt.S1_raw.map(round01)
rt["S2_round"] = rt.S2_raw.map(round01)
rt["no"] = rt.rid.str[-2:].astype(int)

pay = defaultdict(dict)
for _, r in pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv").iterrows():
    cs = frozenset(int(x) for x in str(r["combo_set"]).split("-")); pay[r["rid"]][cs] = pay[r["rid"]].get(cs, 0) + int(r["yen_per_100"])

def boxes_from_rank(col):
    sub = hr.dropna(subset=[col]).sort_values(["rid", col]); out = {}
    for rid, g in sub.groupby("rid", sort=False):
        out[rid] = "-".join(str(int(x)) for x in sorted(g.no.head(3)))
    return out
RB = {c: boxes_from_rank(c) for c in ["rank_w0", "rank_w0.25", "rank_w0.5"]}
fin = lambda v: v is not None and np.isfinite(v)
o_w = lambda m: 0.0 if not fin(m) else (0.5 if m >= 2.5 else (0.25 if m >= 1.8 else 0.0))

def override(col, thr):
    def f(r):
        v = getattr(r, col)
        return float(v) if fin(v) and v >= thr else r.yhat
    return f

V = {
    "prod": lambda r: r.yhat,
    "stage2系_S2raw>=2.7上書き": override("S2_raw", 2.7),
    "stage2系_S2丸め>=2.7上書き": override("S2_round", 2.7),
    "stage1_raw>=2.7上書き": override("S1_raw", 2.7),
    "stage1_丸め>=2.7上書き": override("S1_round", 2.7),
    "stage1_raw>=3.0上書き": override("S1_raw", 3.0),
    "stage1_丸め>=3.0上書き": override("S1_round", 3.0),
    "stage1_丸め>=2.5上書き": override("S1_round", 2.5),
}
detail = {}
rows = []
for name, gf in V.items():
    recs = []
    for r in rt.itertuples():
        if r.period not in ("sel", "con"): continue
        band = gf(r) if r.layer == "O_normal" else np.nan
        if r.layer == "O_normal":
            box = RB[{0.0: "rank_w0", 0.25: "rank_w0.25", 0.5: "rank_w0.5"}[o_w(band)]][r.rid]
        else:
            box = r.box_prod
        b = frozenset(int(x) for x in box.split("-")) if isinstance(box, str) else None
        p = int(pay[r.rid].get(b, 0)) if b else 0
        recs.append(dict(rid=r.rid, period=r.period, layer=r.layer, official=r.official, box=box, hit=int(p > 0), pay=p, box_prod=r.box_prod,
                         band=band, override=bool(r.layer == "O_normal" and fin(band) and (not fin(r.yhat) or abs(band - r.yhat) > 1e-12))))
    d = pd.DataFrame(recs); detail[name] = d
    row = dict(variant=name)
    for per in ("sel", "con"):
        q = d[d.period == per]
        row[f"{per}_total"] = int(q.hit.sum()); row[f"{per}_rate"] = round(q.hit.mean() * 100, 2); row[f"{per}_roi"] = round(q.pay.sum() / len(q) / 6, 2)
        for L in ("Y", "O_normal", "O_graded"):
            ql = q[q.layer == L]; row[f"{per}_{L}"] = int(ql.hit.sum()); row[f"{per}_{L}_n"] = len(ql); row[f"{per}_{L}_roi"] = round(ql.pay.sum() / len(ql) / 6, 2)
        h = q[q.official >= 3.0]; row[f"{per}_ge3_hits"] = int(h.hit.sum()); row[f"{per}_ge3_n"] = len(h)
        row[f"{per}_override_races"] = int(q.override.sum()); row[f"{per}_box_changed"] = int((q.box != q.box_prod).sum())
    rows.append(row)
res = pd.DataFrame(rows)
res.to_csv(f"{MY}/outputs/stage1_backtest_variants.csv", index=False)
pickle.dump(detail, open(f"{MY}/work/stage1_detail.pkl", "wb"))
rt.to_csv(f"{MY}/work/race_table_with_stage1.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 40)
print(res.to_string())

# coverage / capture
cov = []
for per in ("sel", "con"):
    q = rt[rt.period == per]
    for L in ("ALL", "Y", "O_normal", "O_graded"):
        s = q if L == "ALL" else q[q.layer == L]
        h = s[s.official >= 3.0]
        cov.append(dict(period=per, layer=L, n=len(s), stage1_missing=int(s.S1_raw.isna().sum()), stage1_missing_rate=round(s.S1_raw.isna().mean(), 4),
                        s2_missing=int(s.S2_raw.isna().sum()), official_ge3=len(h),
                        stage1_round_ge3=int((h.S1_round >= 3.0).sum()), stage1_round_ge2_7=int((h.S1_round >= 2.7).sum()),
                        s2_raw_ge3=int((h.S2_raw >= 3.0).sum()), s2_raw_ge2_7=int((h.S2_raw >= 2.7).sum()),
                        yhat_ge3=int((h.yhat >= 3.0).sum()), yhat_ge2_7=int((h.yhat >= 2.7).sum()),
                        stage1_round_ge2_7_flagged_all=int((s.S1_round >= 2.7).sum()),
                        stage1_round_ge2_7_precision=round((s[s.S1_round >= 2.7].official >= 3.0).mean(), 3) if (s.S1_round >= 2.7).any() else None,
                        s2_raw_ge2_7_flagged_all=int((s.S2_raw >= 2.7).sum())))
cov = pd.DataFrame(cov); cov.to_csv(f"{MY}/outputs/stage1_coverage_capture.csv", index=False)
print(cov.to_string())
# selection missing breakdown
q = rt[rt.period == "sel"]
print("sel S1 missing by year", q[q.S1_raw.isna()].date.str[:4].value_counts().to_dict())
print("S1_raw max", rt.S1_raw.max(), "S1_round max", rt.S1_round.max())
