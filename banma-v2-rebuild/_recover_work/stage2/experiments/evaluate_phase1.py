"""Phase 1: ゼロベース各モデル vs H_prev_all3 の並走比較（全3分割・3層別・開催日ブロック95%CI）
入力: experiments/outputs/phase1_horse_scores.csv.gz（train_phase1.py 出力）
出力: experiments/outputs/phase1_comparison_*.csv, experiments/outputs/phase1_comparison_tables.md
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import eval_harness as E

OUT = E.OUT
MODELS = ["M1_LGBM_top3", "M2_LGBM_rank", "M3_LGBM_multitarget", "M4_Linear", "M5a_CatBoost_top3", "M5b_CatBoost_rank", "M6_HeteroBlend"]
SUBS = ["M3a_LGBM_win", "M3b_LGBM_top2"]

# 評価カット: (表示名, 予測の取得元 split ラベル, 開始, 終了)
CUTS = [
    ("Split1 選別2025年", "Split1_sel2025", "2025-01-01", "2025-12-31"),
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 選別2026年前半", "Split2_sel2026H1", "2026-01-01", "2026-06-30"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Split3 Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Split3 Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Split3 Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("Split3 OOS連結(2024〜2026年)", "Split3_OOS", "2024-01-01", "2026-12-21"),
    ("Split3 確認期間(2025年1月1日〜2026年11月7日)", "Split3_OOS", "2025-01-01", "2026-11-07"),
]
# 最有望モデル選定に使う独立テストカット（選別期間は含めない）
TEST_CUTS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Split3 Fold2024", "Split3 Fold2025", "Split3 Fold2026"]


def main():
    preds = pd.read_csv(OUT / "phase1_horse_scores.csv.gz")
    races = E.load_races()
    bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
    models = [m for m in MODELS + SUBS if m in set(preds.model)]

    # split ごとのレース判定結果
    judged = {}
    for sp, g in preds.groupby("split"):
        for m, gm in g.groupby("model"):
            boxes = E.top3_from_scores(gm, "score")
            judged[(sp, m)] = E.judge(races, boxes)

    def get(sp, m):
        if sp == "Split3_OOS":
            return pd.concat([judged[(f"Split3_{f}", m)] for f in ["Fold2024", "Fold2025", "Fold2026"]], ignore_index=True)
        return judged[(sp, m)]

    rows, layer_rows, diff_rows = [], [], []
    for cname, sp, s, e in CUTS:
        b = E.period_slice(bench, s, e)
        tb = E.summarize(b, by_layer=False).iloc[0].to_dict()
        tb.update({"カット": cname, "モデル": "H_prev_all3"})
        rows.append(tb)
        for L, gl in [(L, b[b.layer == L]) for L in E.LAYERS] + [("合計", b)]:
            t = E.summarize(gl, by_layer=False).iloc[0].to_dict()
            t.update({"カット": cname, "モデル": "H_prev_all3", "層": L})
            layer_rows.append(t)
        for m in models:
            j = E.period_slice(get(sp, m), s, e)
            assert len(j) == len(b), (cname, m, len(j), len(b))
            t = E.summarize(j, by_layer=False).iloc[0].to_dict()
            t.update({"カット": cname, "モデル": m})
            rows.append(t)
            d = E.paired_diff_boot(j, b)
            d.update({"カット": cname, "モデル": m,
                      "Δ0頭絡み": int(j.zero.sum() - b.zero.sum())})
            diff_rows.append(d)
            for L, gl in [(L, j[j.layer == L]) for L in E.LAYERS] + [("合計", j)]:
                t = E.summarize(gl, by_layer=False).iloc[0].to_dict()
                t.update({"カット": cname, "モデル": m, "層": L})
                layer_rows.append(t)

    summ = pd.DataFrame(rows)
    lay = pd.DataFrame(layer_rows)
    dif = pd.DataFrame(diff_rows)
    order = ["H_prev_all3"] + models
    summ["o"] = summ["モデル"].map({m: i for i, m in enumerate(order)})
    summ = summ.sort_values(["カット", "o"], kind="stable")
    summ.to_csv(OUT / "phase1_comparison_summary.csv", index=False)
    lay.to_csv(OUT / "phase1_comparison_layers.csv", index=False)
    dif.to_csv(OUT / "phase1_comparison_paired_diff.csv", index=False)

    # BOX のレース単位結果も保存
    rr = []
    for (sp, m), j in judged.items():
        t = j[["rid", "date", "layer", "box", "hit", "pay", "zero", "k_placed"]].copy()
        t["split"] = sp
        t["model"] = m
        rr.append(t)
    pd.concat(rr, ignore_index=True).to_csv(OUT / "phase1_race_results_all_models.csv.gz", index=False, compression="gzip")

    # ---- 最有望モデル選定（独立テストカット5つで、的中率順位と回収率順位の平均が最小）----
    rank_rows = []
    for c in TEST_CUTS:
        s = summ[(summ["カット"] == c) & (summ["モデル"].isin(MODELS))]
        hr_rank = s["的中率%"].rank(ascending=False, method="min")
        rr_rank = s["参考回収率%"].rank(ascending=False, method="min")
        for m, a, b_ in zip(s["モデル"], hr_rank, rr_rank):
            rank_rows.append({"カット": c, "モデル": m, "的中率順位": a, "回収率順位": b_})
    rk = pd.DataFrame(rank_rows)
    agg = rk.groupby("モデル")[["的中率順位", "回収率順位"]].mean()
    agg["平均順位"] = (agg["的中率順位"] + agg["回収率順位"]) / 2
    # ベンチマーク超え回数
    wins_h, wins_r = {}, {}
    for m in MODELS:
        d = dif[(dif["モデル"] == m) & (dif["カット"].isin(TEST_CUTS))]
        wins_h[m] = int((d.d_hit_pt > 0).sum())
        wins_r[m] = int((d.d_ret_pt > 0).sum())
    agg["的中率でH超え(5カット中)"] = pd.Series(wins_h)
    agg["回収率でH超え(5カット中)"] = pd.Series(wins_r)
    agg = agg.sort_values("平均順位")
    agg.to_csv(OUT / "phase1_model_ranking.csv")
    best = agg.index[0]

    # ---- Markdown ----
    def table(df, cols):
        d = df[cols].copy()
        for c in ["的中率%", "参考回収率%", "0頭絡み率%"]:
            if c in d and d[c].dtype.kind == "f":
                d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
        out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for _, r in d.iterrows():
            out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
        return "\n".join(out)

    md = []
    cols = ["モデル", "対象R", "的中数", "的中率%", "的中率95%CI", "参考回収率%", "回収率95%CI", "0頭絡み", "0頭絡み率%"]
    for cname, *_ in CUTS:
        md.append(f"### {cname}\n")
        md.append(table(summ[summ["カット"] == cname], cols))
        md.append("")
    md.append("## 対 H_prev_all3 差分（開催日ブロック・ペアブートストラップ95%CI）\n")
    dd = dif.copy()
    dd["Δ的中率pt"] = dd.d_hit_pt.map(lambda v: f"{v:+.2f}")
    dd["Δ的中率95%CI"] = [f"[{a:+.2f}, {b:+.2f}]" for a, b in zip(dd.d_hit_lo, dd.d_hit_hi)]
    dd["Δ回収率pt"] = dd.d_ret_pt.map(lambda v: f"{v:+.2f}")
    dd["Δ回収率95%CI"] = [f"[{a:+.2f}, {b:+.2f}]" for a, b in zip(dd.d_ret_lo, dd.d_ret_hi)]
    for cname, *_ in CUTS:
        md.append(f"### {cname}\n")
        md.append(table(dd[dd["カット"] == cname], ["モデル", "Δ的中率pt", "Δ的中率95%CI", "Δ回収率pt", "Δ回収率95%CI", "Δ0頭絡み"]))
        md.append("")
    md.append("## モデル順位（独立テスト5カットの平均順位）\n")
    a2 = agg.reset_index()
    for c in ["的中率順位", "回収率順位", "平均順位"]:
        a2[c] = a2[c].map(lambda v: f"{v:.2f}")
    md.append(table(a2, list(a2.columns)))
    md.append(f"\n最有望モデル（平均順位最小）: **{best}**\n")
    lcols = ["モデル", "層", "対象R", "的中数", "的中率%", "的中率95%CI", "参考回収率%", "回収率95%CI", "0頭絡み", "0頭絡み率%"]
    md.append("## 3層別比較（H_prev_all3 と各モデル）\n")
    for cname, *_ in CUTS:
        md.append(f"### {cname}\n")
        sub = lay[lay["カット"] == cname].copy()
        sub["o"] = sub["モデル"].map({m: i for i, m in enumerate(order)})
        sub["lo"] = sub["層"].map({L: i for i, L in enumerate(E.LAYERS + ["合計"])})
        sub = sub.sort_values(["lo", "o"])
        md.append(table(sub, lcols))
        md.append("")
    # 層別差分
    dl = []
    for cname, *_ in CUTS:
        sub = lay[lay["カット"] == cname]
        for L in E.LAYERS + ["合計"]:
            bb = sub[(sub["モデル"] == "H_prev_all3") & (sub["層"] == L)].iloc[0]
            for m in models:
                mm = sub[(sub["モデル"] == m) & (sub["層"] == L)].iloc[0]
                dl.append({"カット": cname, "モデル": m, "層": L, "対象R": int(mm["対象R"]),
                           "H的中数": int(bb["的中数"]), "的中数": int(mm["的中数"]), "Δ的中数": int(mm["的中数"] - bb["的中数"]),
                           "H的中率%": f"{bb['的中率%']:.2f}", "的中率%": f"{mm['的中率%']:.2f}", "Δ的中率pt": f"{mm['的中率%'] - bb['的中率%']:+.2f}",
                           "H回収率%": f"{bb['参考回収率%']:.2f}", "回収率%": f"{mm['参考回収率%']:.2f}", "Δ回収率pt": f"{mm['参考回収率%'] - bb['参考回収率%']:+.2f}",
                           "H0頭絡み": int(bb["0頭絡み"]), "0頭絡み": int(mm["0頭絡み"]), "Δ0頭絡み": int(mm["0頭絡み"] - bb["0頭絡み"])})
    dl = pd.DataFrame(dl)
    dl.to_csv(OUT / "phase1_layer_diff_vs_benchmark.csv", index=False)
    md.append("## 3層別 対 H_prev_all3 差分\n")
    for cname, *_ in CUTS:
        md.append(f"### {cname}\n")
        md.append(table(dl[dl["カット"] == cname], list(dl.columns[1:])))
        md.append("")
    (OUT / "phase1_comparison_tables.md").write_text("\n".join(md))
    (OUT / "phase1_best_model.json").write_text(json.dumps({"best": best, "ranking": agg.reset_index().to_dict(orient="records")}, ensure_ascii=False, indent=2))
    print("best:", best)
    print(agg)


if __name__ == "__main__":
    main()
