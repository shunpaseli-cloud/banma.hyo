"""Phase 2 正式評価: 全候補 × 全カット × 3層別＋合計、開催日ブロック95%CI、本番との差分CI
入力: phase2_horse_scores.csv.gz, phase2_selected_scores.csv.gz, (任意) phase2_bag_scores.csv.gz
出力: outputs/phase2_comparison_summary.csv, phase2_comparison_layers.csv, phase2_comparison_paired_diff.csv, phase2_layer_paired_diff.csv
"""
from __future__ import annotations

import sys
import numpy as np
import pandas as pd
import eval_harness as E

OUT = E.OUT
CUTS = [
    ("Split1 選別2025年", "Split1_sel2025", "2025-01-01", "2025-12-31"),
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 選別2026年前半", "Split2_sel2026H1", "2026-01-01", "2026-06-30"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Split3 Fold2024 内部選別2023年後半", "Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31"),
    ("Split3 Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Split3 Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Split3 Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("Split3 OOS連結(2024〜2026年)", "Split3_OOS", "2024-01-01", "2026-12-21"),
    ("Split3 確認期間(2025年1月1日〜2026年11月7日)", "Split3_OOS", "2025-01-01", "2026-11-07"),
]
FIXED_BLENDS = {
    "P2_fix_base+rankfeat": ["P2_base", "P2_rank_feat"],
    "P2_fix_base+layerfeat": ["P2_base", "P2_layer_feat"],
    "P2_fix_all5": ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"],
    "P2_fix_base+M5b": ["P2_base", "M5b_CatBoost_rank"],
}


def main(use_bag: bool):
    races = E.load_races()
    p2 = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
    p1 = pd.read_csv(OUT / "phase1_horse_scores.csv.gz")
    m5b = p1[p1.model == "M5b_CatBoost_rank"][["split", "model", "rid", "date", "layer", "umaban", "score"]]
    parts = [p2, m5b]
    if use_bag:
        parts.append(pd.read_csv(OUT / "phase2_bag_scores.csv.gz"))
    allp = pd.concat(parts, ignore_index=True)
    allp["rp"] = allp.groupby(["split", "model", "rid"])["score"].rank(pct=True)
    wide = allp.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()

    judged = {}
    for (sp, m), g in allp.groupby(["split", "model"]):
        judged[(sp, m)] = E.judge(races, E.top3_from_scores(g, "score"))
    for name, mem in FIXED_BLENDS.items():
        if any(c not in wide.columns for c in mem):
            continue
        w = wide.assign(bs=wide[mem].mean(axis=1))
        for sp, g in w.groupby("split"):
            judged[(sp, name)] = E.judge(races, E.top3_from_scores(g, "bs"))
    if use_bag and "P2_base_bag" in wide.columns:
        bag_blends = {
            "P2_bag_base+rankfeat": ["P2_base_bag", "P2_rank_feat_bag"],
            "P2_bag_base+layerfeat": ["P2_base_bag", "P2_layer_feat_bag"],
            "P2_bag_all3": ["P2_base_bag", "P2_rank_feat_bag", "P2_layer_feat_bag"],
        }
        for name, mem in bag_blends.items():
            w = wide.assign(bs=wide[mem].mean(axis=1))
            for sp, g in w.groupby("split"):
                judged[(sp, name)] = E.judge(races, E.top3_from_scores(g, "bs"))
    sel = pd.read_csv(OUT / "phase2_selected_scores.csv.gz")
    for (sp, m), g in sel.groupby(["split", "model"]):
        judged[(sp, m)] = E.judge(races, E.top3_from_scores(g, "score"))

    models = sorted({m for _, m in judged})
    bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")

    def get(sp, m):
        if sp == "Split3_OOS":
            keys = [(f"Split3_{f}", m) for f in ["Fold2024", "Fold2025", "Fold2026"]]
            if not all(k in judged for k in keys):
                return None
            return pd.concat([judged[k] for k in keys], ignore_index=True)
        return judged.get((sp, m))

    rows, lrows, drows, ldrows = [], [], [], []
    for cname, sp, s, e in CUTS:
        b = E.period_slice(bench, s, e)
        for m in ["H_prev_all3"] + models:
            j = b if m == "H_prev_all3" else get(sp, m)
            if j is None:
                continue
            if m != "H_prev_all3":
                j = E.period_slice(j, s, e)
                assert len(j) == len(b), (cname, m, len(j), len(b))
            t = E.summarize(j, by_layer=False).iloc[0].to_dict()
            t.update({"カット": cname, "モデル": m})
            rows.append(t)
            if m != "H_prev_all3":
                d = E.paired_diff_boot(j, b)
                d.update({"カット": cname, "モデル": m, "Δ的中数": int(j.hit.sum() - b.hit.sum()), "Δ0頭絡み": int(j.zero.sum() - b.zero.sum())})
                drows.append(d)
            for L in E.LAYERS + ["合計"]:
                gl = j if L == "合計" else j[j.layer == L]
                bl = b if L == "合計" else b[b.layer == L]
                t = E.summarize(gl, by_layer=False).iloc[0].to_dict()
                t.update({"カット": cname, "モデル": m, "層": L})
                lrows.append(t)
                if m != "H_prev_all3" and len(gl) > 0:
                    d = E.paired_diff_boot(gl, bl)
                    d.update({"カット": cname, "モデル": m, "層": L, "Δ的中数": int(gl.hit.sum() - bl.hit.sum()), "Δ0頭絡み": int(gl.zero.sum() - bl.zero.sum())})
                    ldrows.append(d)
    pd.DataFrame(rows).to_csv(OUT / "phase2_comparison_summary.csv", index=False)
    pd.DataFrame(lrows).to_csv(OUT / "phase2_comparison_layers.csv", index=False)
    pd.DataFrame(drows).to_csv(OUT / "phase2_comparison_paired_diff.csv", index=False)
    pd.DataFrame(ldrows).to_csv(OUT / "phase2_layer_paired_diff.csv", index=False)
    print("models:", models)


if __name__ == "__main__":
    main(use_bag=(len(sys.argv) > 1 and sys.argv[1] == "bag"))
