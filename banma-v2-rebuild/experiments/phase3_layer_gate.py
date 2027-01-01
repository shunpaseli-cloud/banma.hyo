"""Phase 3: 層別ゲート
各層について、選別期間のその層で基準（P2_gate_bag_rankblend）を的中率・参考回収率とも上回る候補があれば、
そのうち的中率→回収率で最良の候補をその層に使う。なければ基準を維持。
候補プールは phase3_gate.py と同じ事前固定プール。
"""
import json
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
p3 = pd.read_csv(OUT / "phase3_bag_scores.csv.gz")
bag = pd.read_csv(OUT / "phase2_bag_scores.csv.gz")
p2 = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
for d in (p3, bag, p2):
    d["rp"] = d.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = pd.concat([p3, bag, p2[p2.model == "P2_base"]], ignore_index=True).pivot_table(
    index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
BLENDS = {
    "P2_blend": ["P2_base_bag", "P2_rank_feat_bag"],
    "P3_top3+P2rank": ["P3_top3_bag", "P2_rank_feat_bag"],
    "P3_top3+P3rank": ["P3_top3_bag", "P3_rank_bag"],
    "P3_top3nf+P2rank": ["P3_top3nf_bag", "P2_rank_feat_bag"],
    "P2basebag+P3rank": ["P2_base_bag", "P3_rank_bag"],
    "P3_all3": ["P3_top3_bag", "P3_rank_bag", "P2_rank_feat_bag"],
    "P2blend+P3top3": ["P2_base_bag", "P2_rank_feat_bag", "P3_top3_bag"],
}
for n, mem in BLENDS.items():
    wide[n] = wide[mem].mean(axis=1)
POOL = ["P3_top3_bag", "P3_rank_bag", "P3_top3nf_bag", "P3_top3+P2rank", "P3_top3+P3rank",
        "P3_top3nf+P2rank", "P2basebag+P3rank", "P3_all3", "P2blend+P3top3"]
p2choices = json.loads((OUT / "phase2_gate_bag_choices.json").read_text())["P2_gate_bag_rankblend"]
REF = {k: ("P2_blend" if v["chosen"] == "blend" else "P2_base") for k, v in p2choices.items()}
PLAN = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}

def met(split, col, layer):
    g = wide[(wide.split == split) & (wide.layer == layer)]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)

log, out = {}, []
for sname, (sel, tests) in PLAN.items():
    ref = REF[sname]
    log[sname] = {"ref": ref, "layers": {}}
    choice = {}
    for L in E.LAYERS:
        rh, rhit, rret = met(sel, ref, L)
        best, bm = ref, (rhit, rret)
        for m in POOL:
            h, hit, ret = met(sel, m, L)
            if hit > rhit and ret > rret and (hit, ret) > bm:
                best, bm = m, (hit, ret)
        choice[L] = best
        log[sname]["layers"][L] = dict(ref=[rh, round(rhit, 3), round(rret, 3)], chosen=best, chosen_metrics=[round(bm[0], 3), round(bm[1], 3)])
    print(sname, ref, choice)
    for tl in tests:
        g = wide[wide.split == tl].copy()
        g["score"] = [row[choice[row.layer]] for _, row in g.iterrows()]
        o = g[["rid", "date", "layer", "umaban", "score"]].copy()
        o["split"] = tl
        o["model"] = "P3_layer_gate"
        out.append(o)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase3_layer_gate_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase3_layer_gate_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
