#!/usr/bin/env python3
"""Supplementary: capture of official>=3.0 by pre-race signals (LAG/S2), class_up/class_down composition of top3 horses. Read-only."""
import numpy as np, pandas as pd
MY = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220"
rt = pd.read_csv(f"{MY}/work/race_table.csv")
rows = []
for pk in ("sel", "con", "recent"):
    d = rt[(rt.period == pk) & rt.official.notna()]
    for L in ("Y", "O_normal", "O_graded", "ALL"):
        q = d if L == "ALL" else d[d.layer == L]
        o3 = q.official >= 3
        r = dict(period=pk, layer=L, races=len(q), official_ge3=int(o3.sum()))
        for nm, s in (("LAG", q.LAG), ("S2_eff", q.S2_eff), ("yhat", q.yhat)):
            for thr in ((3.0,) if nm != "yhat" else (2.5, 2.7, 3.0)):
                sig = s >= thr
                r[f"{nm}>={thr}_races"] = int(sig.sum())
                r[f"{nm}>={thr}_recall_of_official_ge3"] = round(float((sig & o3).sum() / o3.sum()), 3) if o3.sum() else None
                r[f"{nm}>={thr}_precision"] = round(float((sig & o3).sum() / sig.sum()), 3) if sig.sum() else None
        rows.append(r)
pd.DataFrame(rows).to_csv(f"{MY}/outputs/a1_capture_by_prerace_signals.csv", index=False)

h = pd.read_csv(f"{MY}/work/horse_features.csv", low_memory=False)
h = h[h.period.isin(["sel", "con"])].copy()
h["wet"] = np.where(h.official >= 3.0, ">=3.0", "<3.0")
rows = []
for pk in ("sel", "con"):
    for L in ("Y", "O_normal"):
        for w in (">=3.0", "<3.0"):
            d = h[(h.period == pk) & (h.layer == L) & (h.wet == w)]
            for cu in (0.0, 1.0):
                s = d[d.class_up == cu]
                rows.append(dict(period=pk, layer=L, official=w, group=f"class_up={int(cu)}", horses=len(s),
                                 top3_rate=round(float(s.top3.mean()), 4) if len(s) else None,
                                 win_rate=round(float(s.win.mean()), 4) if len(s) else None,
                                 share_in_model_top3=round(float((s.prod_rank <= 3).mean()), 4) if len(s) else None))
            for cd in (1.0,):
                s = d[d.class_down == cd]
                rows.append(dict(period=pk, layer=L, official=w, group="class_down=1", horses=len(s),
                                 top3_rate=round(float(s.top3.mean()), 4) if len(s) else None,
                                 win_rate=round(float(s.win.mean()), 4) if len(s) else None,
                                 share_in_model_top3=round(float((s.prod_rank <= 3).mean()), 4) if len(s) else None))
            # missed top3 composition
            m = d[(d.top3 == 1) & (d.prod_rank >= 4)]
            c = d[(d.top3 == 1) & (d.prod_rank <= 3)]
            rows.append(dict(period=pk, layer=L, official=w, group="missed_top3(rank>=4): class_up share / class_down share", horses=len(m),
                             top3_rate=round(float(m.class_up.mean()), 4) if len(m) else None, win_rate=round(float(m.class_down.mean()), 4) if len(m) else None))
            rows.append(dict(period=pk, layer=L, official=w, group="captured_top3(rank<=3): class_up share / class_down share", horses=len(c),
                             top3_rate=round(float(c.class_up.mean()), 4) if len(c) else None, win_rate=round(float(c.class_down.mean()), 4) if len(c) else None))
pd.DataFrame(rows).to_csv(f"{MY}/outputs/a3_class_change_composition.csv", index=False)
print(pd.read_csv(f"{MY}/outputs/a1_capture_by_prerace_signals.csv").to_string())
print(pd.read_csv(f"{MY}/outputs/a3_class_change_composition.csv").to_string())
