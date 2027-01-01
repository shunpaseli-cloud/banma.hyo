import json, pandas as pd
L = pd.read_csv("experiments/phase13/phase13_eval_layers.csv"); D = pd.read_csv("experiments/phase13/phase13_eval_diff_vs_p4.csv")
ch = json.load(open("experiments/phase13/phase13_choices.json"))
P = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
def cell(r): return f"{int(r.的中数)}（{r.的中率:.2f}%）/ {r.参考回収率:.2f}% / {int(r.頭絡み0)}"
def block(models, kub):
    o = ["| 期間 | 区分 | 対象R | " + " | ".join(models) + " |", "|---|---|---:|" + "---|" * len(models)]
    for p in P:
        for k in kub:
            vals = []; n = 0
            for m in models:
                r = L[(L.期間 == p) & (L.モデル == m) & (L.区分 == k)].iloc[0]; n = int(r.対象R); vals.append(cell(r))
            o.append(f"| {p} | {k} | {n} | " + " | ".join(vals) + " |")
    return "\n".join(o)
M = ["H_prev_all3", "P4_layer_rule", "P13_selected"]
names = list(ch["Split1"]["cands"])
sel = ["| 分割 | 選別期間 | P4（的中/回収率） | " + " | ".join(f"`{n}`" for n in names) + " | 選択 |", "|---|---|---|" + "---|" * len(names) + "---|"]
for k, v in ch.items():
    cs = []
    for n in names:
        c = v["cands"][n]; s = f"{c['sel'][0]}/{c['sel'][2]:.2f}"
        cs.append(f"**{s}**" if c["eligible"] else s)
    sel.append(f"| {k} | {v['sel_split']} | {v['P4'][0]}/{v['P4'][2]:.2f} | " + " | ".join(cs) + f" | `{v['chosen']}` |")
diff = ["| 期間 | モデル | 的中数差 | 的中率差pt [95%CI] | 回収率差pt [95%CI] |", "|---|---|---:|---|---|"]
for p in P:
    for m in ["P13_selected", "P13_V_Y_l010", "P13_V_A_l010"]:
        r = D[(D.期間 == p) & (D.モデル == m) & (D.区分 == "合計")].iloc[0]
        diff.append(f"| {p} | {m} | {int(r.的中数差):+d} | {r.的中率差pt:+.2f} {r.的中率差CI} | {r.回収率差pt:+.2f} {r.回収率差CI} |")
ci = ["| 期間 | モデル | 的中率95%CI | 回収率95%CI |", "|---|---|---|---|"]
for p in ["OOS連結", "確認期間", "Split1 テスト2026年", "Split2 テスト2026年後半"]:
    for m in M:
        r = L[(L.期間 == p) & (L.モデル == m) & (L.区分 == "合計")].iloc[0]
        ci.append(f"| {p} | {m} | {r['的中率95%CI']} | {r['回収率95%CI']} |")
rep = f"""# Phase 13 結果: 公開期待の代理指標による妙味型の選定

作成: 2027年1月1日（JST）。事前登録は `reports/phase13_preregistration.md`（1月1日 20時38分）。スクリプトと明細は `experiments/phase13/`。

## 結論
- **棄却**。事前登録した選択で作った `P13_selected` は、OOS連結 377的中・89.69%、確認期間 245的中・91.28% で、P4_layer_rule（393的中・92.66%、260的中・95.69%）を的中数・回収率とも下回った。固定候補は `P4_layer_rule` のまま。`experiments/frozen_candidate_p13/` は作っていない。
- 選択: Split1 と Fold2026 だけ `P13_V_Y_l030`（≤3歳 のみ、λ=0.3）が選ばれ、Split2・Fold2024・Fold2025 は P4 のまま。選ばれた Split1 テスト2026年で、的中数が 144 から 128 に減り、回収率も 105.44% から 96.63% に下がった。
- 的中数は大きく減った。OOS連結で −16、確認期間で −15。
- 参考（採用判断には使わない）: 14候補を一律に当てても、OOS連結で P4 を的中数・回収率とも上回る候補はなかった。いちばん近い `P13_V_Y_l010` は、確認期間 260的中・98.40% で回収率が P4 を上回ったが、OOS連結は 388的中・91.79% で両方下回った。入れ替え規則（S）は、どの候補も OOS連結で的中数が 55〜139 減った。

## 人気データの有無
- 読み取り専用で参照できるファイルには、過去レースの人気・オッズの列がなかった。そのため人気を目的変数にした学習はせず、発走前の成績から作る簡易な代理指標を使った。
- 代理指標 pub は、`prev_fs`・`win_rate_10`・`j_top3_sh`・`career_top3`・`h_top3_sh` のレース内順位百分位（欠損 0.5）の平均。Phase 5 第3ラウンド W1 と同じ定義で、W1 の結果を知ったうえでの設計なので後知恵の要素がある（事前登録に明記）。

## 確認
- P4 の BOX は、テスト5分割で `frozen_candidate/phase4_scores.csv.gz` の `P4_layer_rule` から作った上位3頭と一致率 1.0。成績も既報（OOS連結 393的中・92.66% など）と一致。
- 同じ split に rule_split 違いの同じ rid があるため、BOX は split・rule_split・rid を単位に作った。

## 選別期間での候補選択（選別期間の合計、的中数/参考回収率%。太字は P4 を両方で上回った候補）
{chr(10).join(sel)}

## 採用判定
| 基準 | 内容 | 判定 |
|---|---|---|
| (a) | OOS連結: 377的中・89.69% 対 P4 393的中・92.66%。確認期間: 245的中・91.28% 対 P4 260的中・95.69% | 不成立 |
| (b) | 独立4カットの回収率差: Split1 −8.82pt、Split2 ±0.00pt、Fold2024 ±0.00pt、Fold2025 ±0.00pt | 成立 |

## 全カット比較（合計）
表記: 的中数（的中率）/ 参考回収率 / 0頭絡み。`H_prev_all3` は参考行。

{block(M, ["合計"])}

## 3層別・2歳のみ

{block(M, ["≤3歳", "≥4歳平場", "重賞", "2歳のみ"])}

## P4 との差（合計、開催日ブロック95%CI）

{chr(10).join(diff)}

## 合計の95%CI（水準）

{chr(10).join(ci)}

## 参考: 14候補を一律に当てた場合（採用判断には使わない）

{block(["P4_layer_rule"] + names, ["合計"])}

## 出力ファイル
- `reports/phase13_preregistration.md`、`reports/phase13_value_proxy.md`
- `experiments/phase13/build_phase13.py`、`phase13_boxes.csv.gz`、`phase13_choices.json`、`eval_phase13.py`、`phase13_eval_layers.csv`、`phase13_eval_diff_vs_p4.csv`、`phase13_race_results.csv.gz`、`write_report.py`
"""
open("reports/phase13_value_proxy.md", "w").write(rep)
