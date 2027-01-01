"""Phase 3: 選別期間だけで候補を選ぶゲート
基準 = P2_gate_bag_rankblend（その分割で Phase 2 が選んだもの）
候補プール（事前固定）: P3_top3_bag, P3_rank_bag, P3_top3nf_bag, P3_top3+P2rank, P3_top3+P3rank,
  P3_top3nf+P2rank, P2basebag+P3rank, P3_all3, P2blend+P3top3
採用条件: 選別期間で基準を的中率・参考回収率とも上回る候補のうち、的中率→回収率で最良。なければ基準維持。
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
allp = pd.concat([p3, bag, p2[p2.model == "P2_base"]], ignore_index=True)
wide = allp.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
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

def met(split, col):
    g = wide[wide.split == split]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)

log, out, fixed = {}, [], {m: [] for m in POOL}
for sname, (sel, tests) in PLAN.items():
    ref = REF[sname]
    rh, rhit, rret = met(sel, ref)
    best, bm = ref, (rh, rhit, rret)
    rows = []
    for m in POOL:
        h, hit, ret = met(sel, m)
        rows.append(dict(model=m, hits=h, hit=round(hit, 3), ret=round(ret, 3), beats=bool(hit > rhit and ret > rret)))
        if hit > rhit and ret > rret and (hit, ret) > (bm[1], bm[2]):
            best, bm = m, (h, hit, ret)
    log[sname] = dict(sel_split=sel, ref=ref, ref_metrics=[rh, rhit, rret], chosen=best, chosen_metrics=list(bm), candidates=rows)
    print(sname, "ref", ref, rh, round(rhit, 2), round(rret, 2), "->", best, bm)
    for tl in tests:
        g = wide[wide.split == tl]
        o = g[["rid", "date", "layer", "umaban"]].copy()
        o["score"] = g[best]
        o["split"] = tl
        o["model"] = "P3_gate_select"
        out.append(o)
        for m in POOL + ["P2_blend"]:
            q = g[["rid", "date", "layer", "umaban"]].copy()
            q["score"] = g[m]
            q["split"] = tl
            q["model"] = m
            fixed.setdefault(m, []).append(q)
pd.concat(out + [q for v in fixed.values() for q in v], ignore_index=True).to_csv(OUT / "phase3_candidate_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase3_gate_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
