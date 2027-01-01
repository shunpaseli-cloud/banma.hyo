import pandas as pd
L = pd.read_csv("phase12_eval_layers.csv"); D = pd.read_csv("phase12_eval_diff_vs_p4.csv")
PERIODS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
def cell(r):
    return f"{int(r.的中数)}（{r.的中率:.2f}%）/ {r.参考回収率:.2f}% / {int(r.頭絡み0)}"
out = []
def block(title, models, kubun):
    out.append(f"### {title}\n")
    out.append("| 期間 | 区分 | 対象R | " + " | ".join(models) + " |")
    out.append("|---|---|---:|" + "---|" * len(models))
    for p in PERIODS:
        for k in kubun:
            vals = []
            n = None
            for m in models:
                r = L[(L.期間 == p) & (L.モデル == m) & (L.区分 == k)].iloc[0]
                n = int(r.対象R); vals.append(cell(r))
            out.append(f"| {p} | {k} | {n} | " + " | ".join(vals) + " |")
    out.append("")
for name, models in [("A", ["H_prev_all3", "P4_layer_rule", "P12_A_selected"]),
                     ("B", ["H_prev_all3", "P4_layer_rule", "P12_B_layerchoice"]),
                     ("C", ["H_prev_all3", "P4_layer_rule", "P12_stack", "P12_stack_mix"])]:
    block(f"{name}: 合計", models, ["合計"])
    block(f"{name}: 3層別・2歳のみ", models, ["≤3歳", "≥4歳平場", "重賞", "2歳のみ"])
block("参考: 一律適用", ["P4_layer_rule", "P12_qsm_Y_w025", "P12_win_A_w025", "P12_win_Y_w025", "P12_qsm_A_w025"], ["合計"])
block("参考: P12_qsm_Y_w025 層別", ["P4_layer_rule", "P12_qsm_Y_w025"], ["≤3歳", "≥4歳平場", "重賞", "2歳のみ"])
out.append("### P4 との差（合計、開催日ブロック95%CI）\n")
out.append("| 期間 | モデル | 的中数差 | 的中率差pt [95%CI] | 回収率差pt [95%CI] |")
out.append("|---|---|---:|---|---|")
for p in PERIODS:
    for m in ["P12_A_selected", "P12_B_layerchoice", "P12_stack", "P12_stack_mix", "P12_qsm_Y_w025"]:
        r = D[(D.期間 == p) & (D.モデル == m) & (D.区分 == "合計")].iloc[0]
        out.append(f"| {p} | {m} | {int(r.的中数差):+d} | {r.的中率差pt:+.2f} {r.的中率差CI} | {r.回収率差pt:+.2f} {r.回収率差CI} |")
out.append("")
out.append("### 合計の95%CI（水準）\n")
out.append("| 期間 | モデル | 的中率95%CI | 回収率95%CI |")
out.append("|---|---|---|---|")
for p in ["OOS連結", "確認期間", "Split1 テスト2026年", "Split2 テスト2026年後半"]:
    for m in ["P4_layer_rule", "P12_A_selected", "P12_B_layerchoice", "P12_stack", "P12_stack_mix", "P12_qsm_Y_w025"]:
        r = L[(L.期間 == p) & (L.モデル == m) & (L.区分 == "合計")].iloc[0]
        out.append(f"| {p} | {m} | {r['的中率95%CI']} | {r['回収率95%CI']} |")
open("tables_phase12.md", "w").write("\n".join(out))
