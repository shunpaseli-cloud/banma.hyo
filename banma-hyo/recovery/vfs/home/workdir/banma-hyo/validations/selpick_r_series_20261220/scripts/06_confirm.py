#!/usr/bin/env python3
"""Confirmation / recent evaluation of all grid models, bootstrap, top-k exclusion, post-hoc best."""
import sys, json
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
from lib import *
import pandas as pd
MY = "/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs"
df = pd.read_csv(f"{MY}/per_race_all.csv")
S = json.load(open(f"{MY}/selection.json"))
WIN = {"selection": lambda d: d.date <= "2024-12-31",
       "confirmation": lambda d: (d.date >= "2025-01-01") & (d.date <= "2026-11-07"),
       "recent_1108_1214": lambda d: d.date >= "2026-11-08",
       "recent_1121_1214": lambda d: d.date >= "2026-11-21"}
def st(sub):
    out = {}
    for L in ("Y", "O_normal", "O_graded", "ALL"):
        s = sub if L == "ALL" else sub[sub.layer == L]
        n = len(s); h = int(s.hit.sum()); p = int(s.pay.sum()); roi = p / (n * STAKE) * 100 if n else 0.0
        out[L] = dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 3) if n else 0.0, pay=p, roi_pct=round(roi, 3), composite=round(h + 0.5 * roi, 3))
    pays = sorted(sub.pay[sub.pay > 0].tolist(), reverse=True); n = len(sub); tot = sum(pays)
    out["ALL"]["roi_excl_top1_pct"] = round((tot - sum(pays[:1])) / (n * STAKE) * 100, 3)
    out["ALL"]["roi_excl_top3_pct"] = round((tot - sum(pays[:3])) / (n * STAKE) * 100, 3)
    out["ALL"]["top_payouts"] = pays[:3]
    hp = [x for x in pays]; out["ALL"]["median_hit_payout"] = float(np.median(hp)) if hp else 0.0
    return out
res = {}
for s2, key in ((True, "S2on"), (False, "S2off")):
    d = df[df.s2 == s2]
    base = d[d.model == "base+O_base"]
    res[key] = {}
    for m in sorted(d.model.unique()):
        dm = d[d.model == m]; res[key][m] = {}
        for w, f in WIN.items():
            sub = dm[f(dm)]; b = base[f(base)]
            sub = sub.sort_values("rid"); b = b.sort_values("rid")
            assert (sub.rid.values == b.rid.values).all()
            r = st(sub)
            r["box_changed_vs_base"] = int((sub.box.fillna("") != b.box.fillna("")).sum())
            if m != "base+O_base":
                r["bootstrap_vs_base"] = block_bootstrap(sub.date.tolist(), b.hit.tolist(), sub.hit.tolist(), b.pay.tolist(), sub.pay.tolist())
            res[key][m][w] = r
# post-hoc best on confirmation (reference only)
posthoc = {}
for key in res:
    c = {m: v["confirmation"]["ALL"] for m, v in res[key].items()}
    posthoc[key] = dict(max_hits=max(c, key=lambda m: (c[m]["hits"], c[m]["roi_pct"])),
                        max_roi=max(c, key=lambda m: c[m]["roi_pct"]),
                        max_composite=max(c, key=lambda m: c[m]["composite"]),
                        n_models_confirm_hits_ge_262=sum(v["hits"] >= 262 for v in c.values()),
                        models_confirm_hits_ge_262=[m for m, v in c.items() if v["hits"] >= 262])
# adoption
adopt = {}
for key in res:
    adopt[key] = {}
    for ax, wv in S["winners"][key].items():
        for kind in ("combo", "overall_best"):
            m = wv[kind]; h = res[key][m]["confirmation"]["ALL"]["hits"]
            adopt[key][f"{ax}:{kind}:{m}"] = dict(confirm_hits=h, passes=bool(h >= 262))
json.dump(dict(results=res, posthoc_reference=posthoc, adoption=adopt, winners=S["winners"]), open(f"{MY}/eval_results.json", "w"), indent=1, ensure_ascii=False)
for key in res:
    print("=====", key)
    for m, v in res[key].items():
        c = v["confirmation"]; r1 = v["recent_1108_1214"]["ALL"]; r2 = v["recent_1121_1214"]["ALL"]
        bs = c["ALL"].get("bootstrap_vs_base")
        print(f"{m:34s} con {c['ALL']['hits']:3d} ({c['Y']['hits']}/{c['O_normal']['hits']}/{c['O_graded']['hits']}) roi={c['ALL']['roi_pct']:6.2f} ex1={c['ALL']['roi_excl_top1_pct']:6.2f} ex3={c['ALL']['roi_excl_top3_pct']:6.2f} comp={c['ALL']['composite']:7.3f} chg={c['ALL']['box_changed_vs_base']:4d} | r1 {r1['hits']}/{r1['races']} {r1['roi_pct']:6.2f} | r2 {r2['hits']} {r2['roi_pct']:6.2f}" + (f" | dH={bs['diff_hits']} {bs['diff_hits_ci95']} dROI={bs['diff_roi_pt']} {bs['diff_roi_ci95']}" if bs else ""))
print(json.dumps(posthoc, ensure_ascii=False)); print(json.dumps(adopt, ensure_ascii=False))
