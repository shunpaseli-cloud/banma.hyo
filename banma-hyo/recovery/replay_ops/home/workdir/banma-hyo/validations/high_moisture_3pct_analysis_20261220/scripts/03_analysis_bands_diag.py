#!/usr/bin/env python3
"""Analyses 1 & 2: moisture-band performance of current production, yhat vs official divergence, >=3% diagnostics. Read-only."""
import json
import numpy as np, pandas as pd
MY = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220"
rt = pd.read_csv(f"{MY}/work/race_table.csv")
PERIODS = [("sel", "選定 2023-24"), ("con", "確認 2025-26(〜11/07)"), ("recent", "参考 直近 2026-11-08〜12-20")]
LAYERS = ["Y", "O_normal", "O_graded", "ALL"]
LJ = {"Y": "≤3歳", "O_normal": "≥4歳平場", "O_graded": "重賞", "ALL": "合計"}
BANDS = [("<1.8%", lambda s: s < 1.8), ("1.8〜3.0%未満", lambda s: (s >= 1.8) & (s < 3.0)),
         ("3.0〜4.0%未満", lambda s: (s >= 3.0) & (s < 4.0)), ("4.0%以上", lambda s: s >= 4.0),
         ("3.0%以上(合計)", lambda s: s >= 3.0), ("全レース", lambda s: pd.Series(True, index=s.index)),
         ("水分欠損", lambda s: s.isna())]

def perf(q, hit="hit_prod", pay="pay_prod"):
    n = len(q); h = int(q[hit].fillna(0).sum()); p = float(q[pay].fillna(0).sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 2) if n else None,
                payout_yen=int(p), roi_pct=round(p / (n * 600) * 100, 2) if n else None)

rows = []
for src, col in (("official", "official"), ("yhat", "yhat")):
    for pk, pj in PERIODS:
        d = rt[rt.period == pk]
        for bname, fn in BANDS:
            m = fn(d[col])
            if bname == "水分欠損": m = d[col].isna()
            elif bname != "全レース": m = m & d[col].notna()
            for L in LAYERS:
                q = d[m] if L == "ALL" else d[m & (d.layer == L)]
                rows.append(dict(moisture_source=src, period=pk, period_ja=pj, band=bname, layer=L, layer_ja=LJ[L], **perf(q)))
bands = pd.DataFrame(rows)
bands.to_csv(f"{MY}/outputs/a1_band_performance.csv", index=False)

# divergence official vs yhat
rows = []
for pk, pj in PERIODS:
    d = rt[rt.period == pk]
    for L in LAYERS:
        q = d if L == "ALL" else d[d.layer == L]
        q = q[q.official.notna() & q.yhat.notna()]
        o3 = q.official >= 3.0; y3 = q.yhat >= 3.0; y27 = q.yhat >= 2.7; y25 = q.yhat >= 2.5
        rows.append(dict(period=pk, layer=L, layer_ja=LJ[L], races=len(q),
                         official_ge3=int(o3.sum()), yhat_ge3=int(y3.sum()), both_ge3=int((o3 & y3).sum()),
                         recall_yhat_ge3_of_official_ge3=round(float((o3 & y3).sum() / o3.sum()), 3) if o3.sum() else None,
                         precision_official_ge3_given_yhat_ge3=round(float((o3 & y3).sum() / y3.sum()), 3) if y3.sum() else None,
                         yhat_ge2_7=int(y27.sum()), official_ge3_and_yhat_ge2_7=int((o3 & y27).sum()),
                         recall_yhat_ge2_7=round(float((o3 & y27).sum() / o3.sum()), 3) if o3.sum() else None,
                         yhat_ge2_5=int(y25.sum()), official_ge3_and_yhat_ge2_5=int((o3 & y25).sum()),
                         recall_yhat_ge2_5=round(float((o3 & y25).sum() / o3.sum()), 3) if o3.sum() else None,
                         corr_official_yhat=round(float(q.official.corr(q.yhat)), 3) if len(q) > 2 else None,
                         mean_yhat_when_official_ge3=round(float(q[o3].yhat.mean()), 3) if o3.sum() else None,
                         mean_official_when_official_ge3=round(float(q[o3].official.mean()), 3) if o3.sum() else None,
                         mae_yhat_vs_official=round(float((q.yhat - q.official).abs().mean()), 3) if len(q) else None))
div = pd.DataFrame(rows)
div.to_csv(f"{MY}/outputs/a1_divergence_official_vs_yhat.csv", index=False)

# cross table of bands
rows = []
for pk, pj in PERIODS:
    d = rt[(rt.period == pk) & rt.official.notna() & rt.yhat.notna()]
    ob = pd.cut(d.official, [-1, 1.8, 3, 9], right=False, labels=["off<1.8", "off1.8-3.0", "off>=3.0"])
    yb = pd.cut(d.yhat, [-1, 1.8, 2.5, 2.7, 3.0, 9], right=False, labels=["yhat<1.8", "yhat1.8-2.5", "yhat2.5-2.7", "yhat2.7-3.0", "yhat>=3.0"])
    ct = pd.crosstab(ob, yb)
    for a in ct.index:
        for b in ct.columns:
            rows.append(dict(period=pk, official_band=a, yhat_band=b, races=int(ct.loc[a, b])))
pd.DataFrame(rows).to_csv(f"{MY}/outputs/a1_crosstab_official_yhat_bands.csv", index=False)

# ---------- analysis 2 diagnostics ----------
def diag(d, variants, layer, src):
    rows = []
    for pk, pj in PERIODS:
        q0 = d[(d.period == pk) & (d.layer == layer)]
        for bname, m in (("official>=3.0", q0.official >= 3.0), ("yhat>=3.0", q0.yhat >= 3.0),
                         ("official>=3.0 & yhat<3.0", (q0.official >= 3.0) & ~(q0.yhat >= 3.0)),
                         ("official 3.0-4.0", (q0.official >= 3.0) & (q0.official < 4.0)), ("official>=4.0", q0.official >= 4.0),
                         ("official<3.0", q0.official < 3.0)):
            q = q0[m]
            for vn in variants:
                if f"hit_{vn}" not in q: continue
                r = perf(q, f"hit_{vn}", f"pay_{vn}")
                ch = int((q[f"box_{vn}"] != q["box_prod"]).sum())
                rows.append(dict(period=pk, layer=layer, subset=bname, variant=vn, box_changed_vs_prod=ch, **r))
    return rows

yv = ["prod", "prod_nocu", "nos2_cu", "heavy", "heavy_nocu", "rain", "rain_nocu", "normal", "normal_nocu"]
dy = pd.DataFrame(diag(rt, yv, "Y", None))
dy.to_csv(f"{MY}/outputs/a2_Y_model_diagnosis.csv", index=False)
ov = ["prod", "w0", "w0.25", "w0.5", "w0.75", "w1.0", "rev-0.25", "rev-0.5"]
do = pd.DataFrame(diag(rt, ov, "O_normal", None))
do.to_csv(f"{MY}/outputs/a2_O_normal_classup_diagnosis.csv", index=False)
dg = pd.DataFrame(diag(rt, ["prod"], "O_graded", None))
dg.to_csv(f"{MY}/outputs/a2_O_graded_diagnosis.csv", index=False)

# production component actually used in Y races with official >= 3 (gate behaviour)
rows = []
for pk, pj in PERIODS:
    q0 = rt[(rt.period == pk) & (rt.layer == "Y")]
    for bname, m in (("official>=3.0", q0.official >= 3.0), ("yhat>=3.0", q0.yhat >= 3.0), ("official<3.0", q0.official < 3.0)):
        q = q0[m]
        for comp, qq in q.groupby("prod_component"):
            rows.append(dict(period=pk, subset=bname, prod_component=comp, cu_applied=None, **perf(qq)))
        for cu, qq in q.groupby("prod_cu_applied"):
            rows.append(dict(period=pk, subset=bname, prod_component="(any)", cu_applied=int(cu), **perf(qq)))
pd.DataFrame(rows).to_csv(f"{MY}/outputs/a2_Y_prod_component_breakdown.csv", index=False)

# O prod weight breakdown by official band
rows = []
for pk, pj in PERIODS:
    q0 = rt[(rt.period == pk) & (rt.layer == "O_normal")]
    for bname, m in (("official>=3.0", q0.official >= 3.0), ("yhat>=3.0", q0.yhat >= 3.0), ("official<3.0", q0.official < 3.0)):
        for w, qq in q0[m].groupby("prod_o_w"):
            rows.append(dict(period=pk, subset=bname, prod_o_w=w, **perf(qq)))
pd.DataFrame(rows).to_csv(f"{MY}/outputs/a2_O_prod_weight_breakdown.csv", index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(bands[(bands.period != "recent")].pivot_table(index=["moisture_source", "period", "band"], columns="layer", values="races", aggfunc="sum"))
print(div.to_string())
