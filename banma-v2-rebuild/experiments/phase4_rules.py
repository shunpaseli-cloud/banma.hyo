"""Phase 4: p_* 除去後のゲート再構成と、事前登録した層別ルールの適用
出力: outputs/phase4_scores.csv.gz, outputs/phase4_layer_rule_choices.json, outputs/phase4_gate_choices.json
"""
import json
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
np_ = pd.read_csv(OUT / "phase4_nop_scores.csv.gz")
for d in (np_,):
    d["rp"] = d.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = np_.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
wide["P4_basebag+P3rank"] = (wide["NP_P2_base_bag"] + wide["NP_P3_rank_bag"]) / 2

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

gate_log, layer_log, out = {}, {}, []
for sname, (sel, tests) in SEL.items():
    bh, bhit, bret = met(sel, "NP_P2_base")
    ch, chit, cret = met(sel, "NP_blend")
    ref = "NP_blend" if (chit > bhit and cret > bret) else "NP_P2_base"
    gate_log[sname] = dict(sel_split=sel, blend=[ch, chit, cret], base=[bh, bhit, bret], chosen=ref)
    choice = {}
    layer_log[sname] = dict(sel_split=sel, ref=ref, layers={})
    for L in E.LAYERS:
        rh, rhit, rret = met(sel, ref, L)
        kh, khit, kret = met(sel, "P4_basebag+P3rank", L)
        use = khit > rhit and kret > rret
        choice[L] = "P4_basebag+P3rank" if use else ref
        layer_log[sname]["layers"][L] = dict(ref=[rh, round(rhit, 3), round(rret, 3)], cand=[kh, round(khit, 3), round(kret, 3)], chosen=choice[L])
    print(sname, "gate", ref, "layers", choice)
    for tl in tests:
        g = wide[wide.split == tl]
        for model, col in [("NP_P2_gate", ref), ("NP_P2_base", "NP_P2_base"), ("NP_blend", "NP_blend"),
                           ("NP_P2_base_bag", "NP_P2_base_bag"), ("NP_P2_rank_feat_bag", "NP_P2_rank_feat_bag"),
                           ("NP_P3_rank_bag", "NP_P3_rank_bag"), ("P4_basebag+P3rank", "P4_basebag+P3rank")]:
            o = g[["rid", "date", "layer", "umaban"]].copy()
            o["score"] = g[col]
            o["split"] = tl
            o["model"] = model
            out.append(o)
        o = g[["rid", "date", "layer", "umaban"]].copy()
        o["score"] = [row[choice[row.layer]] for _, row in g.iterrows()]
        o["split"] = tl
        o["model"] = "P4_layer_rule"
        out.append(o)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase4_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase4_gate_choices.json").write_text(json.dumps(gate_log, ensure_ascii=False, indent=1))
(OUT / "phase4_layer_rule_choices.json").write_text(json.dumps(layer_log, ensure_ascii=False, indent=1))
