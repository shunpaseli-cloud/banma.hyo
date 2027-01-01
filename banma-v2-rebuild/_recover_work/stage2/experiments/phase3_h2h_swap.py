"""Phase 3: 直接対決先着率による条件付き入れ替え（3位と4位）
ルール: 4位馬の h2h_beat が 3位馬より th 以上高く、かつ対象層なら 3位と4位を入れ替える。
th と対象層は各分割の選別期間だけで決める（候補 th: なし, 0.0, 0.1, 0.2, 0.3 / 層: 全層, ≤3歳のみ）。
採用条件: 選別期間で的中率・参考回収率の両方が基準（P2_gate_bag_rankblend）以上、かつ少なくとも一方が上回る。満たす候補のうち的中率→回収率で最良。
"""
import json
import numpy as np
import pandas as pd
import features_phase3 as F3
import eval_harness as E

OUT = E.OUT
races = E.load_races()
df = F3.load_phase3_table()[["rid", "umaban", "h2h_beat"]]
bag = pd.read_csv(OUT / "phase2_bag_scores.csv.gz")
p2 = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
bag["rp"] = bag.groupby(["split", "model", "rid"])["score"].rank(pct=True)
p2["rp"] = p2.groupby(["split", "model", "rid"])["score"].rank(pct=True)
w = bag.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
blend = w[["split", "rid", "date", "layer", "umaban"]].assign(score=(w["P2_base_bag"] + w["P2_rank_feat_bag"]) / 2)
base = p2[p2.model == "P2_base"][["split", "rid", "date", "layer", "umaban", "rp"]].rename(columns={"rp": "score"})
choices = json.loads((OUT / "phase2_gate_bag_choices.json").read_text())["P2_gate_bag_rankblend"]

def gate_scores(split, chosen):
    d = blend if chosen == "blend" else base
    return d[d.split == split].copy()

# 各分割: 選別split, 選別のゲート選択, テストsplit, テストのゲート選択
PLAN = {
    "Split1": ("Split1_sel2025", "Split1", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", "Split2", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", "Split3_Fold2024", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", "Split3_Fold2025", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", "Split3_Fold2026", ["Split3_Fold2026"]),
}

def apply_swap(d, th, scope):
    d = d.merge(df, on=["rid", "umaban"], how="left")
    d = d.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).copy()
    d["rk"] = d.groupby("rid").cumcount() + 1
    d["new"] = d["score"]
    if th is None:
        return d
    r3 = d[d.rk == 3].set_index("rid")
    r4 = d[d.rk == 4].set_index("rid")
    diff = r4.h2h_beat - r3.h2h_beat
    ok = diff >= th
    if scope == "young":
        ok &= r3.layer == "≤3歳"
    ids = ok[ok].index
    s3 = d[(d.rk == 3) & d.rid.isin(ids)].set_index("rid")["score"]
    s4 = d[(d.rk == 4) & d.rid.isin(ids)].set_index("rid")["score"]
    m3 = (d.rk == 3) & d.rid.isin(ids)
    m4 = (d.rk == 4) & d.rid.isin(ids)
    d.loc[m3, "new"] = d.loc[m3, "rid"].map(s4)
    d.loc[m4, "new"] = d.loc[m4, "rid"].map(s3)
    return d

def met(d, col):
    j = E.judge(races, E.top3_from_scores(d.assign(score=d[col]) if col != "score" else d, "score"))
    return int(j.hit.sum()), j.hit.mean() * 100, j.pay.sum() / (len(j) * 600) * 100, len(j)

CANDS = [(None, "all")] + [(th, sc) for th in [0.0, 0.1, 0.2, 0.3] for sc in ["all", "young"]]
log, out = {}, []
for sname, (selsp, _, tests) in PLAN.items():
    sel_choice = choices[sname]["chosen"]
    sel = gate_scores(selsp, sel_choice)
    ref = met(apply_swap(sel, None, "all"), "new")
    best = (None, "all")
    bestm = ref
    rows = []
    for th, sc in CANDS:
        m = met(apply_swap(sel, th, sc), "new")
        rows.append(dict(th=th, scope=sc, hits=m[0], hit=round(m[1], 3), ret=round(m[2], 3)))
        if th is None:
            continue
        if m[1] >= ref[1] and m[2] >= ref[2] and (m[1] > ref[1] or m[2] > ref[2]):
            if (m[1], m[2]) > (bestm[1], bestm[2]):
                best, bestm = (th, sc), m
    log[sname] = dict(sel_split=selsp, ref=ref, chosen=best, chosen_metrics=bestm, candidates=rows)
    print(sname, "ref", ref, "->", best, bestm)
    for row in rows:
        print("   ", row)
    test_choice = choices[sname]["chosen"]
    for tl in tests:
        t = gate_scores(tl, test_choice)
        t = apply_swap(t, best[0], best[1])
        o = t[["rid", "date", "layer", "umaban"]].copy()
        o["score"] = t["new"]
        o["split"] = tl
        o["model"] = "P3_h2h_swap"
        out.append(o)
pd.concat(out, ignore_index=True).to_csv(OUT / "phase3_h2h_swap_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase3_h2h_swap_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1, default=str))
