"""Phase 5 (≤3歳): 事前登録した層別ルールの適用と正式評価
入力: outputs/phase4_nop_scores.csv.gz, outputs/phase5y_scores.csv.gz, outputs/phase4_scores.csv.gz
第3ラウンド
出力: outputs/phase5y3_rule_scores.csv.gz, outputs/phase5y_choices.json, outputs/phase5y_comparison_layers.csv, outputs/phase5y_comparison_paired_diff.csv
"""
import json
import numpy as np
import pandas as pd
import eval_harness as E

OUT = E.OUT
YL = "≤3歳"
races = E.load_races()
bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
sc = pd.concat([pd.read_csv(OUT / "phase4_nop_scores.csv.gz"), pd.read_csv(OUT / "phase5y_longform_scores.csv.gz").iloc[:0]], ignore_index=True)
sc["rp"] = sc.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = sc.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
# 前走 fs のレース内順位百分位（全行の元テーブルから）
import features_phase3 as F3
POP = ["prev_fs", "win_rate_10", "j_top3_sh", "career_top3", "h_top3_sh"]
T3 = F3.load_phase3_table()[["rid", "umaban"] + POP]
T3["pop"] = np.mean([T3.groupby("rid")[c].rank(pct=True).fillna(0.5) for c in POP], axis=0)
T3["pop_rp"] = T3.groupby("rid")["pop"].rank(pct=True)
wide = wide.merge(T3[["rid", "umaban", "pop_rp"]], on=["rid", "umaban"], how="left")
assert wide.pop_rp.notna().all()
LAMS = (0.1, 0.2, 0.3)
for lam in LAMS:
    wide[f"W1_l{lam}"] = wide["NP_blend"] - lam * wide["pop_rp"]
p4 = pd.read_csv(OUT / "phase4_scores.csv.gz")
p4 = p4[p4.model == "P4_layer_rule"]
l4 = json.loads((OUT / "phase4_layer_rule_choices.json").read_text())


def third_swap(df, ref, aux, K):
    """ref 上位2頭を固定、3頭目を ref の3位〜K位の中で aux 最大の馬に。順位は ref 降順・馬番昇順。"""
    d = df[["rid", "umaban", ref, aux]].copy()
    d = d.sort_values(["rid", ref, "umaban"], ascending=[True, False, True])
    d["rk"] = d.groupby("rid").cumcount() + 1
    cand = d[(d.rk >= 3) & (d.rk <= K)].sort_values(["rid", aux, "rk"], ascending=[True, False, True])
    pick = cand.groupby("rid").head(1).set_index(["rid", "umaban"]).index
    s = d[ref].astype(float).values.copy()
    s = np.where(d.rk.values <= 2, 10.0, s)
    s = np.where(d.set_index(["rid", "umaban"]).index.isin(pick), 5.0, s)
    out = pd.Series(s, index=d.index)
    return out.reindex(df.index).values


SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}


def met(split, col, layer=YL):
    g = wide[(wide.split == split) & (wide.layer == layer)]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100)


log, outs = {}, []
for sname, (sel, tests) in SEL.items():
    ref = l4[sname]["layers"][YL]["chosen"]
    assert ref == "NP_blend", ref
    R = met(sel, ref)
    rec = {"sel_split": sel, "ref": [R[0], round(R[1], 3), round(R[2], 3)], "cands": {}}
    cands = {}
    for lam in LAMS:
        c = f"W1_l{lam}"
        m = met(sel, c)
        rec["cands"][c] = [m[0], round(m[1], 3), round(m[2], 3)]
        if m[1] > R[1] and m[2] > R[2]:
            cands[c] = m
    chosen = max(cands, key=lambda c: cands[c][2]) if cands else ref
    rec["chosen"] = chosen
    log[sname] = rec
    print(sname, json.dumps(rec, ensure_ascii=False))
    for tl in tests:
        g = wide[wide.split == tl]
        base = p4[p4.split == tl].set_index(["rid", "umaban"]).score
        for model, col in [("P5_young_rule3", chosen), ("ref_W1l02_fixed", "W1_l0.2"), ("ref_W1l01_fixed", "W1_l0.1"), ("ref_W1l03_fixed", "W1_l0.3")]:
            o = g[["rid", "date", "layer", "umaban"]].copy()
            b = base.reindex(pd.MultiIndex.from_frame(o[["rid", "umaban"]])).values
            o["score"] = np.where(o.layer.values == YL, g[col].values, b)
            o["split"] = tl
            o["model"] = model
            outs.append(o)
        o = p4[p4.split == tl][["rid", "date", "layer", "umaban", "score"]].copy(); o["split"] = tl; o["model"] = "P4_layer_rule"
        outs.append(o)
allp = pd.concat(outs, ignore_index=True)
allp.to_csv(OUT / "phase5y3_rule_scores.csv.gz", index=False, compression="gzip")
(OUT / "phase5y3_choices.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))

judged = {(sp, m): E.judge(races, E.top3_from_scores(x, "score")) for (sp, m), x in allp.groupby(["split", "model"])}
models = sorted({m for _, m in judged})
CUTS = [
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("OOS連結", "OOS", "2024-01-01", "2026-12-21"),
    ("確認期間", "OOS", "2025-01-01", "2026-11-07"),
]


def get(sp, m):
    if sp == "OOS":
        return pd.concat([judged[(f"Split3_{f}", m)] for f in ["Fold2024", "Fold2025", "Fold2026"]], ignore_index=True)
    return judged[(sp, m)]


lrows, drows = [], []
for cname, sp, s, e in CUTS:
    b = E.period_slice(bench, s, e)
    p = E.period_slice(get(sp, "P4_layer_rule"), s, e)
    for m in ["H_prev_all3"] + models:
        j = b if m == "H_prev_all3" else E.period_slice(get(sp, m), s, e)
        assert len(j) == len(b)
        for L in ["合計"] + E.LAYERS:
            jl, bl, pl = [(x if L == "合計" else x[x.layer == L]) for x in (j, b, p)]
            t = E.summarize(jl, by_layer=False).iloc[0].to_dict()
            t.update({"カット": cname, "モデル": m, "層": L})
            lrows.append(t)
            if m != "H_prev_all3":
                for rn, ref in [("vs本番", bl), ("vsP4", pl)]:
                    d = E.paired_diff_boot(jl, ref)
                    d.update({"カット": cname, "モデル": m, "層": L, "比較": rn, "Δ的中数": int(jl.hit.sum() - ref.hit.sum()),
                              "Δ0頭絡み": int(jl.zero.sum() - ref.zero.sum())})
                    drows.append(d)
pd.DataFrame(lrows).to_csv(OUT / "phase5y3_comparison_layers.csv", index=False)
pd.DataFrame(drows).to_csv(OUT / "phase5y3_comparison_paired_diff.csv", index=False)
print("done", models)
