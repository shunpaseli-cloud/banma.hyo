"""Phase 4: タイム系・減量幅候補の層別ルール（事前登録追記の手順）"""
import json
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
np_ = pd.read_csv(OUT / "phase4_nop_scores.csv.gz")
tm = pd.read_csv(OUT / "phase4_time_scores.csv.gz")
for d in (np_, tm):
    d["rp"] = d.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = pd.concat([np_, tm], ignore_index=True).pivot_table(
    index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
wide["P4_basebag+P3rank_time"] = (wide["NP_P2_base_bag"] + wide["NP_P3_rank_time_bag"]) / 2
gate = json.loads((OUT / "phase4_gate_choices.json").read_text())
SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}

def met(split, col, layer=None):
    g = wide[wide.split == split]
    if layer is not None:
        g = g[g.layer == layer]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)

log, out = {}, []
for sname, (sel, tests) in SEL.items():
    ref = gate[sname]["chosen"]
    choice = {}
    log[sname] = dict(sel_split=sel, ref=ref, layers={})
    for L in E.LAYERS:
        rh, rhit, rret = met(sel, ref, L)
        kh, khit, kret = met(sel, "P4_basebag+P3rank_time", L)
        use = khit > rhit and kret > rret
        choice[L] = "P4_basebag+P3rank_time" if use else ref
        log[sname]["layers"][L] = dict(ref=[rh, round(rhit, 3), round(rret, 3)], cand=[kh, round(khit, 3), round(kret, 3)], chosen=choice[L])
    print(sname, ref, choice)
    for tl in tests:
        g = wide[wide.split == tl]
        for model, col in [("NP_P3_rank_time_bag", "NP_P3_rank_time_bag"), ("P4_basebag+P3rank_time", "P4_basebag+P3rank_time")]:
            o = g[["rid", "date", "layer", "umaban"]].copy()
            o["score"] = g[col]
            o["split"] = tl
            o["model"] = model
            out.append(o)
        o = g[["rid", "date", "layer", "umaban"]].copy()
        o["score"] = [row[choice[row.layer]] for _, row in g.iterrows()]
        o["split"] = tl
        o["model"] = "P4_layer_rule_time"
        out.append(o)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase4_time_rule_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase4_time_rule_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
