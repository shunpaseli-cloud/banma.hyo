#!/usr/bin/env python3
"""前向き結果の内訳、ブートストラップ、全期間参考。既存ファイルは上書きしない。"""
import pandas as pd, numpy as np, os
OUT = "/home/workdir/banma-hyo/validations/dug_data_effect_20270101/"
fwd = pd.read_csv(OUT + "forward_race_level.csv")
print("cols", list(fwd.columns))
print(fwd.groupby(["scope","eval_feature"]).size().head())

def summarize(d):
    n = len(d)
    return dict(races=n,
                hits=int(d.hit.sum()), hit_rate=round(d.hit.mean()*100, 2),
                roi=round(d.pay.sum()/(600*n)*100, 2),
                zero=int(d.zero.sum()),
                base_hits=int(d.base_hit_re.sum()), base_hit_rate=round(d.base_hit_re.mean()*100, 2),
                base_roi=round(d.base_pay_re.sum()/(600*n)*100, 2),
                base_zero=int(d.base_zero_re.sum()),
                d_hits=int(d.hit.sum()-d.base_hit_re.sum()),
                d_roi=round(d.pay.sum()/(600*n)*100 - d.base_pay_re.sum()/(600*n)*100, 2),
                d_zero=int(d.zero.sum()-d.base_zero_re.sum()))

br = []
half_col = "half_x" if "half_x" in fwd.columns else "half"
for (scope, ef), d in fwd.groupby(["scope","eval_feature"]):
    for col, name in [("layer","層"), ("band_prerace","水分帯_発走前"), (half_col,"半期"), ("year","年")]:
        if col not in d.columns:
            continue
        for g, sub in d.groupby(col):
            rec = summarize(sub)
            rec.update(scope=scope, feature=ef, slice_type=name, slice=g)
            br.append(rec)
B = pd.DataFrame(br)
path = OUT + "forward_breakdown.csv"
assert not os.path.exists(path)
B.to_csv(path, index=False)

# show slices where d_hits>0 or d_roi>0
pos = B[(B.d_hits > 0) | (B.d_roi > 0.5)]
print("positive slices", len(pos))
print(pos.sort_values(["d_hits","d_roi"], ascending=False).head(60).to_string(index=False))

# bootstrap
rng = np.random.default_rng(20270101)
boot_rows = []
for (scope, ef), d in fwd.groupby(["scope","eval_feature"]):
    days = d.date.unique()
    by = {day: sub for day, sub in d.groupby("date")}
    dh, dr, dz = [], [], []
    for b in range(1000):
        samp = rng.choice(days, size=len(days), replace=True)
        ss = pd.concat([by[x] for x in samp], ignore_index=True)
        n = len(ss)
        dh.append(ss.hit.sum() - ss.base_hit_re.sum())
        dr.append(ss.pay.sum()/(600*n)*100 - ss.base_pay_re.sum()/(600*n)*100)
        dz.append(ss.zero.sum() - ss.base_zero_re.sum())
    dh, dr, dz = map(np.array, (dh, dr, dz))
    boot_rows.append(dict(scope=scope, feature=ef,
        d_hits_mean=round(dh.mean(),2), d_hits_p025=np.quantile(dh,0.025), d_hits_p975=np.quantile(dh,0.975), p_hits_gt0=round(float((dh>0).mean()),3),
        d_roi_mean=round(dr.mean(),2), d_roi_p025=round(float(np.quantile(dr,0.025)),2), d_roi_p975=round(float(np.quantile(dr,0.975)),2), p_roi_gt0=round(float((dr>0).mean()),3),
        d_zero_mean=round(dz.mean(),2), d_zero_p025=np.quantile(dz,0.025), d_zero_p975=np.quantile(dz,0.975), p_zero_lt0=round(float((dz<0).mean()),3)))
boot = pd.DataFrame(boot_rows)
path = OUT + "bootstrap_by_meeting_day.csv"
assert not os.path.exists(path)
boot.to_csv(path, index=False)
print(boot.sort_values("d_hits_mean", ascending=False).to_string(index=False))

sel = pd.read_csv(OUT + "forward_selections.csv")
print("---weights---")
print(sel.pivot_table(index=["scope","feature"], columns="test_half", values="weight", aggfunc="first").to_string())
