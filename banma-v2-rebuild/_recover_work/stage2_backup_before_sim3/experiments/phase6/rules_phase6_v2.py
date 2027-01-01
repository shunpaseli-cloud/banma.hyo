"""Phase 6: 候補ごとの P4 と同じゲート・層別ルールの適用、選別期間による候補選択、全カット評価
出力（新規）: experiments/phase6/phase6_rule_scores_v2.csv.gz, phase6_choices_v2.json, phase6_eval_*.csv
"""
import json, warnings
warnings.filterwarnings("ignore")
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P6 = "/home/workdir/banma-v2-rebuild/experiments/phase6/"
OUT = E.OUT
races = E.load_races()

def rules(scores):
    np_ = scores.copy()
    np_["rp"] = np_.groupby(["split", "model", "rid"])["score"].rank(pct=True)
    wide = np_.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
    wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
    wide["P4_basebag+P3rank"] = (wide["NP_P2_base_bag"] + wide["NP_P3_rank_bag"]) / 2
    return wide

SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}

def met(wide, split, col, layer=None):
    g = wide[wide.split == split]
    if layer is not None:
        g = g[g.layer == layer]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)

def apply_rule(wide):
    log = {}; out = []
    for sname, (sel, tests) in SEL.items():
        bh, bhit, bret = met(wide, sel, "NP_P2_base")
        ch, chit, cret = met(wide, sel, "NP_blend")
        ref = "NP_blend" if (chit > bhit and cret > bret) else "NP_P2_base"
        choice = {}
        log[sname] = dict(sel_split=sel, ref=ref, layers={})
        for L in E.LAYERS:
            rh, rhit, rret = met(wide, sel, ref, L)
            kh, khit, kret = met(wide, sel, "P4_basebag+P3rank", L)
            use = khit > rhit and kret > rret
            choice[L] = "P4_basebag+P3rank" if use else ref
            log[sname]["layers"][L] = dict(ref=[rh, round(rhit, 3), round(rret, 3)], cand=[kh, round(khit, 3), round(kret, 3)], chosen=choice[L])
        for tl in [sel] + tests:   # 選別期間のスコアも候補選択に使うので保存
            g = wide[wide.split == tl]
            o = g[["rid", "date", "layer", "umaban"]].copy()
            o["score"] = [row[choice[row.layer]] for _, row in g.iterrows()]
            o["split"] = tl
            o["rule_split"] = sname
            out.append(o)
    return pd.concat(out, ignore_index=True), log

allsc = []
logs = {}
for cand, f in [("P6_B_hist", "phase6_scores_B.csv.gz"), ("P6_A2021", "phase6_scores_A21_v2.csv.gz"), ("P6_A2020", "phase6_scores_A20_v2.csv.gz")]:
    w = rules(pd.read_csv(P6 + f))
    o, lg = apply_rule(w)
    o["model"] = cand
    allsc.append(o); logs[cand] = lg
p4 = pd.read_csv(OUT / "phase4_scores.csv.gz")
p4 = p4[p4.model == "P4_layer_rule"][["rid", "date", "layer", "umaban", "split", "score"]].copy()
# P4 の選別期間スコアは保存されていないので、phase4_nop_scores から同じ規則で再構成
nop = pd.read_csv(OUT / "phase4_nop_scores.csv.gz")
wp4 = rules(nop)
o4, lg4 = apply_rule(wp4)
o4["model"] = "P4_layer_rule"
# 再構成が保存済み P4 と一致するか（テスト期間）
o4chk = o4[o4.rule_split == o4.split.map({"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024", "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"})]
chk = p4.merge(o4chk, on=["rid", "umaban", "split"], suffixes=("_saved", "_re"))
agree = float(np.isclose(chk.score_saved, chk.score_re).mean())
print("P4 再構成と保存スコアの一致率", agree, len(chk), len(p4))
allsc.append(o4)
logs["P4_layer_rule"] = lg4
S = pd.concat(allsc, ignore_index=True)

# ---- 候補選択（選別期間のみ）
CANDS = ["P6_B_hist", "P6_A2021", "P6_A2020"]
sel_log = {}; chosen_rows = []
for sname, (sel, tests) in SEL.items():
    def m(model, split):
        g = S[(S.model == model) & (S.split == split) & (S.rule_split == sname)]
        j = E.judge(races, E.top3_from_scores(g, "score"))
        return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)
    ph, phr, prr = m("P4_layer_rule", sel)
    elig = []
    rec = dict(sel_split=sel, P4=[ph, round(phr, 3), round(prr, 3)], cands={})
    for c in CANDS:
        h, hr, rr = m(c, sel)
        ok = hr > phr and rr > prr
        rec["cands"][c] = dict(sel=[h, round(hr, 3), round(rr, 3)], eligible=bool(ok))
        if ok:
            elig.append((rr, -CANDS.index(c), c))
    pick = max(elig)[2] if elig else "P4_layer_rule"
    rec["chosen"] = pick
    sel_log[sname] = rec
    print(sname, rec)
    for tl in tests:
        src = S[(S.model == pick) & (S.split == tl) & (S.rule_split == sname)].copy()
        src["model"] = "P6_selected"
        chosen_rows.append(src)
S = pd.concat([S] + chosen_rows, ignore_index=True)
S.to_csv(P6 + "phase6_rule_scores_v2.csv.gz", index=False, compression="gzip")
json.dump(dict(selection=sel_log, rules=logs, p4_rebuild_agreement=agree), open(P6 + "phase6_choices_v2.json", "w"), ensure_ascii=False, indent=1)
print("done")
