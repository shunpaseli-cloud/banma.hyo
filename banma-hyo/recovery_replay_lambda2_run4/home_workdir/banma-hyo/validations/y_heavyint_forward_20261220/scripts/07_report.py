#!/usr/bin/env python3
"""Final report / summary / chart for Y heavy-int top-10 forward validation. Read-only."""
import json, hashlib, subprocess, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "Noto Serif CJK JP"

MY = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
O = f"{MY}/outputs"
TOP10 = ["#625", "#628", "#651", "#656", "#657", "#658", "#678", "#679", "#688", "#689"]
BASES = ["v3", "SEL_PICK", "SEL_PICK_nos2", "v3_nos2"]
PER = {"selection": ("2023-01-01", "2024-12-31"), "confirmation": ("2025-01-01", "2026-11-07"),
       "recent_1108_1214": ("2026-11-08", "2026-12-14"), "recent_1121_1214": ("2026-11-21", "2026-12-14"),
       "new_1219": ("2026-12-19", "2026-12-19")}
STAKE = 600
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

d = pd.read_csv(f"{O}/per_race_all_candidates.csv", dtype=str)
d["box"] = d.box.fillna("")           # graded races without stored box -> treat as equal
d["hit"] = d.hit.astype(int); d["pay"] = d.pay.astype(int)
tab = pd.read_csv(f"{O}/candidates_table.csv")
pre = json.load(open(f"{O}/preregistration_selection.json"))
det_res = json.load(open(f"{MY}/work/detailed_results.json"))
leak = json.load(open(f"{O}/leak_check.json"))
fwd = json.load(open(f"{O}/forward_picks_20261220_1221.json"))
det19 = json.load(open(f"{O}/detail_20261219.json"))
trials = pd.read_csv("/home/workdir/banma-hyo/validations/v3_weight_sweep_20261213/outputs/all_trials_REFERENCE_con_included.csv")
yh = trials[trials.family == "F4_coef_OAT_Y_H"].copy(); yh["p"] = yh.params.apply(json.loads)
params = {f"#{int(t.order)}": dict(feat=t.p["feat"], k=int(t.p["k"]), m=float(t.p["m"])) for _, t in yh.iterrows()}

def stats(df):
    n = len(df); h = int(df.hit.sum()); p = int(df.pay.sum()); roi = p / (n * STAKE) * 100
    pays = sorted(df.pay[df.pay > 0].tolist(), reverse=True)
    return dict(races=n, hits=h, pay=p, roi_pct=round(roi, 4),
                roi_excl_top1_pct=round((p - sum(pays[:1])) / (n * STAKE) * 100, 4),
                roi_excl_top3_pct=round((p - sum(pays[:3])) / (n * STAKE) * 100, 4),
                composite=round(h + 0.5 * roi, 4),
                layers={L: int(df[df.layer == L].hit.sum()) for L in ("Y", "O_normal", "O_graded")},
                layer_races={L: int((df.layer == L).sum()) for L in ("Y", "O_normal", "O_graded")})

summary = dict(title="Y heavy-int 上位10案（#625ほか）前向き検証", generated_jst=pd.Timestamp.now().strftime("%Y-%m-%d %H:%M JST"),
               read_only=True, top10={c: params[c] for c in TOP10}, bases={})
for base in BASES:
    s = d[d.base == base]
    B0 = s[s.cand == "BASE"].set_index("rid")
    ent = {}
    for c in ["BASE"] + TOP10:
        g = s[s.cand == c].set_index("rid")
        e = {}
        for nm, (a, b) in PER.items():
            gg = g[(g.date >= a) & (g.date <= b)]; bb = B0[(B0.date >= a) & (B0.date <= b)]
            st = stats(gg.reset_index())
            ch = gg[gg.box != bb.box]
            st["box_changed_vs_base"] = int(len(ch))
            st["hits_gained_vs_base"] = int(((ch.hit == 1) & (bb.loc[ch.index, "hit"] == 0)).sum())
            st["hits_lost_vs_base"] = int(((ch.hit == 0) & (bb.loc[ch.index, "hit"] == 1)).sum())
            st["changed_races"] = [dict(rid=r, box=ch.loc[r, "box"], base_box=bb.loc[r, "box"], hit=int(ch.loc[r, "hit"]),
                                        base_hit=int(bb.loc[r, "hit"]), pay=int(ch.loc[r, "pay"]), base_pay=int(bb.loc[r, "pay"])) for r in ch.index]
            if c != "BASE":
                dr = det_res["results"][base][c][nm].get("bootstrap_vs_base")
                if dr: st["bootstrap_vs_base"] = dr
            e[nm] = st
        ent[c] = e
    # all 144 candidates identical to base? (nan-aware)
    piv = s.pivot(index="rid", columns="cand", values="box")
    same_all = {c: bool((piv[c] == piv["BASE"]).all()) for c in piv.columns if c != "BASE"}
    tb = tab[tab.base == base]
    summary["bases"][base] = dict(candidates=ent,
        n_candidates_144=len(same_all), n_candidates_identical_to_base_all_periods=int(sum(same_all.values())),
        preregistration=pre["preregistration"][base])

# confirmation: dependence on 2026-06-08 R02
dep = {}
for base in ("v3", "SEL_PICK"):
    s = d[d.base == base]
    a, b = PER["confirmation"]
    rows = {}
    for c in ["BASE"] + TOP10:
        g = s[(s.cand == c) & (s.date >= a) & (s.date <= b)]
        gx = g[g.rid != "20260608-R02"]
        rows[c] = dict(full=stats(g), excl_20260608_R02=stats(gx))
    dep[base] = rows
summary["confirmation_dependence_20260608_R02"] = dep

# 12/19 detail check
summary["detail_20261219"] = dict(rows=det19, all_candidates_equal_base=all(x[f"{b}|{c}"] == x[b] for x in det19 for b in ("v3", "SEL_PICK", "SEL_PICK_nos2") for c in TOP10),
    note="既存 detail_20261219.json は全396セルが '1-8-10' になっていたため、per_race_all_candidates.csv を dtype=str で読み直して再生成。旧ファイルは work/detail_20261219_before_regen.json に退避。")

# forward
fw = {}
for key, sc in fwd["scenarios"].items():
    fw[key] = {base: sc[base]["changed_vs_base"] for base in ("v3", "SEL_PICK", "SEL_PICK_nos2")}
    if "base_check_vs_k_top3mass" in sc: fw[key]["base_check_vs_k_top3mass"] = sc["base_check_vs_k_top3mass"]
summary["forward_20261220_1221"] = dict(changed_races_vs_base=fw, races=fwd["races"], s2_status=fwd["s2_status"], production_note=fwd["production_note"],
    boxes={key: {base: dict(base=fwd["scenarios"][key][base]["base_boxes"], **fwd["scenarios"][key][base]["cand_boxes"]) for base in ("SEL_PICK", "SEL_PICK_nos2")} for key in fwd["scenarios"]})
summary["leak_check"] = leak
summary["reproduction_vs_sweep"] = pre["reproduction_vs_sweep"]

# protected
pb = open(f"{O}/protected_before.txt").read().splitlines()
chk = []
for line in pb:
    h, p = line.split(None, 1)
    now = sha(p.strip())
    chk.append(dict(path=p.strip(), before=h, now=now, match=h == now))
open(f"{O}/protected_after.txt", "w").write("".join(f"{c['now']}  {c['path']}\n" for c in chk))
summary["protected_files"] = dict(all_match=all(c["match"] for c in chk), files=chk)
summary["outputs_sha256"] = {f: sha(f"{O}/{f}") for f in sorted(os.listdir(O)) if f not in ("summary.json",) and os.path.isfile(f"{O}/{f}")}

json.dump(summary, open(f"{O}/summary.json", "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(dict(protected=summary["protected_files"]["all_match"], detail19_equal=summary["detail_20261219"]["all_candidates_equal_base"],
     nos2_identical={b: summary["bases"][b]["n_candidates_identical_to_base_all_periods"] for b in BASES}), ensure_ascii=False))
for base in ("SEL_PICK", "v3"):
    for c in ["BASE"] + TOP10:
        e = summary["bases"][base]["candidates"][c]
        print(base, c, " | ".join(f"{nm}:{e[nm]['hits']} {e[nm]['roi_pct']} t1={e[nm]['roi_excl_top1_pct']} chg={e[nm]['box_changed_vs_base']}" for nm in PER))
    for c in ["BASE", "#625"]:
        x = dep[base][c]; print(base, c, "excl0608", x["excl_20260608_R02"]["hits"], x["excl_20260608_R02"]["roi_pct"])
