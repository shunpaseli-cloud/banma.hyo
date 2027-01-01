"""Phase14: 選別期間の ≥4歳平場 だけで P14_selected を決める。出力 phase14_choices.json, phase14_boxes.csv.gz"""
import json, sys
import pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
B = pd.read_csv("phase14_boxes_all.csv.gz")
LAY = "≥4歳平場"
SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}
ORDER = ["P14_K_l010", "P14_K_l020", "P14_K_l030", "P14_G_e005", "P14_G_e010", "P14_L_w025", "P14_L_w050", "P14_L_w100"]
def met(model, split, rs):
    g = B[(B.model == model) & (B.split == split) & (B.rule_split == rs)]
    j = E.judge(races, g[["rid", "box"]])
    j = j[j.layer == LAY]
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100), len(j)
sel_log, chosen = {}, []
for sname, (sel, tests) in SEL.items():
    ph, phr, prr, pn = met("P4_layer_rule", sel, sname)
    rec = dict(sel_split=sel, sel_races=pn, P4=[ph, round(phr, 3), round(prr, 3)], cands={})
    elig = []
    for i, c in enumerate(ORDER):
        h, hr, rr, n = met(c, sel, sname)
        ok = h > ph and rr > prr
        rec["cands"][c] = dict(sel=[h, round(hr, 3), round(rr, 3)], eligible=bool(ok))
        if ok:
            elig.append((rr, -i, c))
    pick = max(elig)[2] if elig else "P4_layer_rule"
    rec["chosen"] = pick
    sel_log[sname] = rec
    print(sname, "sel", sel, "R", pn, "P4", rec["P4"], "chosen", pick)
    for c in ORDER:
        print("   ", c, rec["cands"][c])
    for tl in tests:
        src = B[(B.model == pick) & (B.split == tl) & (B.rule_split == sname)].copy()
        src["model"] = "P14_selected"; src["chosen_from"] = pick
        chosen.append(src)
B = pd.concat([B] + chosen, ignore_index=True)
B.to_csv("phase14_boxes.csv.gz", index=False, compression="gzip")
json.dump(sel_log, open("phase14_choices.json", "w"), ensure_ascii=False, indent=1)
