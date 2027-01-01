#!/usr/bin/env python3
"""Summary tables: layer x period hits / hit rate / ROI, official>=3.0 capture by each gate input."""
import pickle, json, numpy as np, pandas as pd
MY = "/home/workdir/banma-hyo/validations/gate_lag_s2_20261220"
D = pickle.load(open(f"{MY}/work/detail.pkl", "rb"))
rt = pd.read_csv(f"{MY}/work/race_table_with_s2raw.csv").set_index("rid")
res = pd.read_csv(f"{MY}/outputs/backtest_variants.csv")
fin = lambda v: v is not None and np.isfinite(v)

# ---- long table
rows = []
for v, d in D.items():
    d = d.set_index("rid")
    for per in ("sel", "con"):
        for L in ("Y", "O_normal", "O_graded", "ALL"):
            q = d[d.period == per]
            if L != "ALL": q = q[q.layer == L]
            h = q[q.official >= 3.0]
            rows.append(dict(variant=v, period=per, layer=L, n=len(q), hits=int(q.hit.sum()), hit_rate=round(q.hit.mean() * 100, 2),
                             roi=round(q.pay.sum() / len(q) / 6, 2), ge3_n=len(h), ge3_hits=int(h.hit.sum()),
                             ge3_roi=round(h.pay.sum() / len(h) / 6, 2) if len(h) else None,
                             box_changed=int((q.box != q.box_prod).sum()),
                             gained=int(((q.hit == 1) & (d.loc[q.index, "hit"] == 1) & (q.box != q.box_prod) & (D["a3:prod"].set_index("rid").loc[q.index, "hit"] == 0)).sum()),
                             lost=int(((q.hit == 0) & (q.box != q.box_prod) & (D["a3:prod"].set_index("rid").loc[q.index, "hit"] == 1)).sum())))
long = pd.DataFrame(rows)
long.to_csv(f"{MY}/outputs/backtest_by_layer.csv", index=False)

# ---- capture of official>=3.0 by gate inputs (race level)
def first(*vals):
    for v in vals:
        if fin(v): return float(v)
    return np.nan
def mx(*vals):
    xs = [float(v) for v in vals if fin(v)]
    return max(xs) if xs else np.nan
cap = []
q0 = rt[rt.period.isin(["sel", "con", "recent"])]
for per in ("sel", "con", "recent"):
    for L in ("Y", "O_normal", "O_graded", "ALL"):
        q = q0[q0.period == per]
        if L != "ALL": q = q[q.layer == L]
        h = q[q.official >= 3.0]
        if not len(h): continue
        sig = {
            "yhat": h.yhat,
            "LAG": h.LAG,
            "S2_raw": h.S2_raw,
            "S2_eff(LAG補完)": h.S2_eff,
            "A: LAG>S2>yhat": h.apply(lambda r: first(r.LAG, r.S2_raw, r.yhat), axis=1),
            "B: S2>yhat": h.apply(lambda r: first(r.S2_raw, r.yhat), axis=1),
            "max(yhat,S2)": h.apply(lambda r: mx(r.yhat, r.S2_raw), axis=1),
            "max(yhat,LAG,S2)": h.apply(lambda r: mx(r.yhat, r.LAG, r.S2_raw), axis=1),
        }
        row = dict(period=per, layer=L, official_ge3=len(h))
        for k, s in sig.items():
            row[f"{k}>=3.0"] = int((s >= 3.0).sum()); row[f"{k}>=2.7"] = int((s >= 2.7).sum())
        # all races flagged >=3 by each signal (precision denominator)
        for k, f in {"yhat": lambda r: r.yhat, "LAG": lambda r: r.LAG, "S2_raw": lambda r: r.S2_raw}.items():
            s = q.apply(f, axis=1); fl = q[s >= 3.0]
            row[f"{k}>=3.0_flagged_all"] = len(fl); row[f"{k}>=3.0_precision"] = round((fl.official >= 3.0).mean(), 3) if len(fl) else None
        cap.append(row)
capdf = pd.DataFrame(cap)
capdf.to_csv(f"{MY}/outputs/capture_official_ge3.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_colwidth", 60)
print(capdf.to_string())

# ---- key variants table
keys = ["a3:prod", "a3:A_LAG>S2>yhat", "a4:A_LAG>S2>yhat", "a3+a4:A_LAG>S2>yhat", "y:A_single_LAG>S2>yhat", "a3+a4:A_LAG>S2>yhat | y:A_single_LAG>S2>yhat",
        "a3:B_S2>yhat", "a4:B_S2>yhat", "a3+a4:B_S2>yhat", "y:B_single_S2>yhat", "a3+a4:B_S2>yhat | y:B_single_S2>yhat",
        "a4:C_max(yhat,S2)", "a4:C_max(yhat,LAG,S2)", "a4:C_hi3.0_LAG>S2", "a4:C_hi3.0_S2only", "a4:C_hi2.7_LAG>S2", "a4:C_hi2.7_S2only", "a4:C_hi2.7_LAGonly",
        "y:C_heavy_add_LAG>=3.0", "y:C_single_max(yhat,LAG,S2)"]
k = long[long.variant.isin(keys) & (long.layer == "ALL")]
print(k[["variant", "period", "hits", "hit_rate", "roi", "ge3_hits", "box_changed", "gained", "lost"]].sort_values(["variant", "period"]).to_string())
print(res[res.con_total >= 261][["variant", "sel_total", "con_total", "con_roi", "sel_box_changed", "con_box_changed"]].to_string())
