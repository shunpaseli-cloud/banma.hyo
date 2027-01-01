"""Phase 11: 血統入りスコア（P7_A_all）と P4_layer_rule の順位百分位混合。選別期間で候補選択。
出力（新規）: experiments/phase11/phase11_scores.csv.gz, phase11_choices.json
"""
import json, warnings
warnings.filterwarnings("ignore")
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P7 = "/home/workdir/banma-v2-rebuild/experiments/phase7/"
P11 = "/home/workdir/banma-v2-rebuild/experiments/phase11/"
races = E.load_races()
d = pd.read_csv(P7 + "phase7_rule_scores.csv.gz")
key = ["split", "rule_split", "rid", "umaban"]
p4 = d[d.model == "P4_layer_rule"][key + ["date", "layer", "score"]].rename(columns={"score": "s_p4"})
pa = d[d.model == "P7_A_all"][key + ["score"]].rename(columns={"score": "s_ped"})
m = p4.merge(pa, on=key, how="left", validate="1:1")
grp = ["split", "rule_split", "rid"]
m["rp_p4"] = m.groupby(grp)["s_p4"].rank(pct=True)
m["rp_ped"] = m.groupby(grp)["s_ped"].rank(pct=True)
miss = m.s_ped.isna()
print("血統入り欠損行", int(miss.sum()))
m.loc[miss, "rp_ped"] = m.loc[miss, "rp_p4"]

# 照合: P4 テスト期間が frozen と一致
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
f = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/phase4_scores.csv.gz")
f = f[f.model == "P4_layer_rule"][["split", "rid", "umaban", "score"]]
pt = m[m.rule_split == m.split.map(TM)]
c = f.merge(pt, on=["split", "rid", "umaban"])
agree = float(np.isclose(c.score, c.s_p4).mean())
print("P4 frozen 一致", agree, len(c), len(f))

SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}
WS = [0.25, 0.5, 0.75]
CANDS = []
for tgt in ["Y", "A"]:
    for w in WS:
        CANDS.append(f"P11_{tgt}_w{int(round(w*100)):03d}")

out = []
base = m[key + ["date", "layer"]].copy()
o = base.copy(); o["score"] = m.s_p4; o["model"] = "P4_layer_rule"; out.append(o)
for tgt in ["Y", "A"]:
    for w in WS:
        name = f"P11_{tgt}_w{int(round(w*100)):03d}"
        bl = w * m.rp_ped + (1 - w) * m.rp_p4
        o = base.copy()
        o["score"] = bl if tgt == "A" else np.where(m.layer == "≤3歳", bl, m.s_p4)
        o["model"] = name
        out.append(o)
S = pd.concat(out, ignore_index=True)

def met(model, split, rs):
    g = S[(S.model == model) & (S.split == split) & (S.rule_split == rs)]
    j = E.judge(races, E.top3_from_scores(g, "score"))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100), len(j)

sel_log = {}; chosen = []
for sname, (sel, tests) in SEL.items():
    ph, phr, prr, pn = met("P4_layer_rule", sel, sname)
    rec = dict(sel_split=sel, sel_races=pn, P4=[ph, round(phr, 3), round(prr, 3)], cands={})
    elig = []
    for cnd in CANDS:
        h, hr, rr, n = met(cnd, sel, sname)
        ok = h > ph and rr > prr
        rec["cands"][cnd] = dict(sel=[h, round(hr, 3), round(rr, 3)], n=n, eligible=bool(ok))
        if ok:
            tgt = cnd.split("_")[1]; w = int(cnd[-3:])
            elig.append((rr, -w, 1 if tgt == "Y" else 0, cnd))
    pick = max(elig)[3] if elig else "P4_layer_rule"
    rec["chosen"] = pick
    sel_log[sname] = rec
    print(sname, json.dumps(rec, ensure_ascii=False))
    for tl in tests:
        src = S[(S.model == pick) & (S.split == tl) & (S.rule_split == sname)].copy()
        src["model"] = "P11_selected"
        src["chosen_from"] = pick
        chosen.append(src)
S["chosen_from"] = ""
S = pd.concat([S] + chosen, ignore_index=True)
S.to_csv(P11 + "phase11_scores.csv.gz", index=False, compression="gzip")
json.dump(dict(selection=sel_log, p4_frozen_agreement=agree, pedigree_missing_rows=int(miss.sum()), candidates=CANDS),
          open(P11 + "phase11_choices.json", "w"), ensure_ascii=False, indent=1)
print("done")
