"""Phase 2: 選別期間ゲート付き設計（選別期間で候補が P2_base を的中率・回収率の両方で上回ったときだけ採用）
候補プールは事前固定。ゲート判定は各分割の選別期間のみ。
"""
import json
import numpy as np
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
p2 = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
p2["rp"] = p2.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = p2.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()

POOLS = {
    "P2_gate_rankblend": ["P2_fix_base+rankfeat"],
    "P2_gate_pool": ["P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat", "P2_fix_base+rankfeat", "P2_fix_base+layerfeat", "P2_fix_all5"],
}
BLENDS = {
    "P2_fix_base+rankfeat": ["P2_base", "P2_rank_feat"],
    "P2_fix_base+layerfeat": ["P2_base", "P2_layer_feat"],
    "P2_fix_all5": ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"],
}
scores = {}
for m in ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"]:
    scores[m] = wide[["split", "rid", "date", "layer", "umaban"]].assign(score=wide[m])
for m, mem in BLENDS.items():
    scores[m] = wide[["split", "rid", "date", "layer", "umaban"]].assign(score=wide[mem].mean(axis=1))

J = {m: {sp: E.judge(races, E.top3_from_scores(g, "score")) for sp, g in d.groupby("split")} for m, d in scores.items()}

def met(j):
    return j.hit.mean() * 100, j.pay.sum() / (len(j) * 600) * 100

SEL = {
    "Split1": ("Split1_sel2025", "2025-01-01", "2025-12-31", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", "2026-01-01", "2026-06-30", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", "2024-01-01", "2024-12-31", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", "2025-01-01", "2025-12-31", ["Split3_Fold2026"]),
}
log = {}
out = []
for gate, pool in POOLS.items():
    log[gate] = {}
    for sname, (sp, s, e, tests) in SEL.items():
        bh, br = met(E.period_slice(J["P2_base"][sp], s, e))
        best = None
        detail = {}
        for c in pool:
            h, r = met(E.period_slice(J[c][sp], s, e))
            detail[c] = dict(hr=h, rr=r, base_hr=bh, base_rr=br, pass_gate=bool(h > bh and r > br))
            if h > bh and r > br:
                key = (h, r)
                if best is None or key > best[0]:
                    best = (key, c)
        chosen = best[1] if best else "P2_base"
        log[gate][sname] = dict(chosen=chosen, detail=detail)
        for tl in tests:
            d = scores[chosen]
            d = d[d.split == tl][["rid", "date", "layer", "umaban", "score"]].copy()
            d["split"] = tl
            d["model"] = gate
            out.append(d)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase2_gate_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase2_gate_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
for g, v in log.items():
    for s, x in v.items():
        print(g, s, "->", x["chosen"])
