"""Phase 2: シード平均版のゲート設計
P2_gate_bag_rankblend: 選別期間で P2_bag_base+rankfeat が P2_base（単一seed42）を的中率・回収率とも上回れば採用、さもなくば P2_base
P2_gate_bag_vs_bagbase: 比較対象を P2_base_bag にした場合
"""
import json
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
p2 = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
bag = pd.read_csv(OUT / "phase2_bag_scores.csv.gz")
p2["rp"] = p2.groupby(["split", "model", "rid"])["score"].rank(pct=True)
base = p2[p2.model == "P2_base"][["split", "rid", "date", "layer", "umaban", "rp"]].rename(columns={"rp": "score"})
bag["score"] = bag.groupby(["split", "model", "rid"])["score"].rank(pct=True)  # evaluate_phase2.py と同じ前処理
w = bag.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="score").reset_index()
blend = w[["split", "rid", "date", "layer", "umaban"]].assign(score=(w["P2_base_bag"] + w["P2_rank_feat_bag"]) / 2)
bagbase = w[["split", "rid", "date", "layer", "umaban"]].assign(score=w["P2_base_bag"])
S = {"P2_base": base, "blend": blend, "bagbase": bagbase}
J = {k: {sp: E.judge(races, E.top3_from_scores(g, "score")) for sp, g in d.groupby("split")} for k, d in S.items()}

def met(j):
    return j.hit.mean() * 100, j.pay.sum() / (len(j) * 600) * 100

SEL = {
    "Split1": ("Split1_sel2025", "2025-01-01", "2025-12-31", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", "2026-01-01", "2026-06-30", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", "2024-01-01", "2024-12-31", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", "2025-01-01", "2025-12-31", ["Split3_Fold2026"]),
}
log, out = {}, []
for gate, ref in [("P2_gate_bag_rankblend", "P2_base"), ("P2_gate_bag_vs_bagbase", "bagbase")]:
    log[gate] = {}
    for sname, (sp, s, e, tests) in SEL.items():
        bh, br = met(E.period_slice(J[ref][sp], s, e))
        ch, cr = met(E.period_slice(J["blend"][sp], s, e))
        ok = ch > bh and cr > br
        chosen = "blend" if ok else ref
        log[gate][sname] = dict(chosen=chosen, blend=[ch, cr], ref=[bh, br])
        for tl in tests:
            d = S[chosen]
            d = d[d.split == tl][["rid", "date", "layer", "umaban", "score"]].copy()
            d["split"] = tl
            d["model"] = gate
            out.append(d)
        print(gate, sname, "blend", round(ch, 2), round(cr, 2), "ref", round(bh, 2), round(br, 2), "->", chosen)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase2_gate_bag_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase2_gate_bag_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
