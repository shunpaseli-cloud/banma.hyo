import json
ch = json.load(open("experiments/phase12/phase12_a_choices.json"))
lines = []
names = [c for c in ch["Split1"]["cands"]]
lines.append("| 分割 | 選別期間 | P4（的中/回収率） | " + " | ".join(f"`{n}`" for n in names) + " | 選択 |")
lines.append("|---|---|---|" + "---|" * len(names) + "---|")
for k, v in ch.items():
    cells = []
    for n in names:
        c = v["cands"][n]
        s = f"{c['sel'][0]}/{c['sel'][2]:.2f}"
        cells.append(f"**{s}**" if c["eligible"] else s)
    lines.append(f"| {k} | {v['sel_split']} | {v['P4'][0]}/{v['P4'][2]:.2f} | " + " | ".join(cells) + f" | `{v['chosen']}` |")
sel_tbl = "\n".join(lines)
tables = open("experiments/phase12/tables_phase12.md").read()
head = """# Phase 12 結果: P4 起点の再改良（本番は使わない）

作成: 2027年1月1日（JST）。事前登録は `reports/phase12_preregistration.md`（1月1日 19時38分）。スクリプトと明細は `experiments/phase12/`。

## 結論
- **A（目的関数を変えたモデルの混合）・B（層別選択）・C（スタッキング）は、どれも採用基準を満たさず棄却**。固定候補は `P4_layer_rule` のまま。新しい固定候補は作っていない（`experiments/frozen_candidate_p12/` は作成せず）。
- 本番 `H_prev_all3` は表の参考行にだけ載せ、モデル・混合・選択には使っていない。
- 事前登録した選択で作った `P12_A_selected` は、OOS連結 387的中・87.35%、確認期間 257的中・93.09% で、P4（393的中・92.66%、260的中・95.69%）を的中数・回収率とも下回った。Fold2024 の回収率差は −13.92pt で、基準(b)も満たさない。
- 参考（採用判断には使わない）: 候補を一律に当てた場合、`P12_qsm_Y_w025`（QuerySoftMax 勝ち馬モデルを ≤3歳 だけに重み0.25で混合）は、OOS連結 397的中・94.76%、確認期間 268的中・102.32% で、P4 を的中数・回収率とも上回った。ただし Fold2024 は 116的中・83.16% で P4（120的中・88.84%）を下回り、選別期間のルールでは Split2 と Fold2025 で選ばれなかった。結果を見たあとの参考値なので、採用の根拠にはしない。

## 事前に確かめた案（候補にしなかったもの）
- 案(1) Plackett-Luce による3頭組選択: P4 スコアから強さを作り（β=1, 2, 4, 8）、上位3着を占める確率が最大の3頭組を選んだ。P4 の上位3頭と違う組になったのは、3位と4位のスコアが同じ同点レースだけで、その場合も確率は同値だった（β=4 で 245/14,757 レース組）。つまり P4 と同じ BOX になるため、検証対象から外した。
- 同点時の決め方を構成要素スコアで変える案は、テスト期間の成績を診断で見てしまったため、採用候補にしていない。
- 構成要素の多数決は、選別期間で回収率が P4 を上回った分割がなかった。
- 案(3) レース内相対特徴量は、`__z`・`__rp`・`__dm`・`__gap` としてすでに P4 の入力に含まれている。

## 方法
- P4 の構成要素スコアは `outputs/phase4_nop_scores.csv.gz` から再構成し、`P4_layer_rule` は `phase7_rule_scores.csv.gz`（選別期間込み、138,005行）および `frozen_candidate/phase4_scores.csv.gz`（73,630行）と一致率 1.0 で一致した。
- A: 新しい学習。CatBoost 2スレッド、depth 4・学習率 0.05・800回・L2 5、シード 42/7/123/2024/99 のレース内順位百分位平均。
  - `P12_qsm_bag`: QuerySoftMax（勝ち馬=1）、`NP_P3_rank_bag` と同じ入力
  - `P12_win_bag`: Logloss で勝ち馬かどうか、`NP_P3_rank_bag` と同じ入力
  - `P12_pl_bag`: QuerySoftMax（3着内=1）、`NP_P2_base_bag` と同じ入力
  - 各モデルを P4 と順位百分位で混合（新モデル側の重み 0.25・0.5）、または差し替え（1.0）。対象は全層（A）または ≤3歳 のみ（Y）。計18候補。
- B: 各層で {NP_blend, P4_basebag+P3rank, NP_P2_rank_feat_bag, NP_P3_rank_bag, NP_P2_base_bag} のうち、選別期間のその層で P4 を的中数・回収率とも上回るものから回収率最大を選ぶ。
  - 選択: Split1 と Fold2026 は ≤3歳 を `NP_P3_rank_bag`、Split2 と Fold2025 は全層 P4 のまま、Fold2024 は ≤3歳 と ≥4歳平場 を `NP_P3_rank_bag`、重賞 を `NP_P2_rank_feat_bag`。
- C: 各分割の選別期間で、構成要素7つの順位百分位から3着内を予測するロジスティック回帰を学習し、テスト期間に適用。`P12_stack` はその予測、`P12_stack_mix` は P4 との等重み平均。
- 信頼区間は開催日ブロックのブートストラップ（B=2000、seed=42）。

## A の選別期間での候補選択（選別期間の合計、的中数/参考回収率%。太字は P4 を両方で上回った候補）
"""
mid = """

選択結果: Split1 と Fold2026 は `P12_win_A_w025`、Fold2024 は `P12_qsm_Y_w050`、Split2 と Fold2025 は `P4_layer_rule` のまま。

## 採用判定
| 候補 | (a) OOS連結 | (a) 確認期間 | (b) 独立4カットの回収率差 | 判定 |
|---|---|---|---|---|
| `P12_A_selected` | 387的中・87.35%（P4 393・92.66%）不成立 | 257的中・93.09%（P4 260・95.69%）不成立 | Split1 −1.53、Split2 ±0.00、Fold2024 −13.92、Fold2025 ±0.00 → 不成立 | 棄却 |
| `P12_B_layerchoice` | 371的中・84.09% 不成立 | 253的中・87.46% 不成立 | Split1 −11.83、Split2 ±0.00、Fold2024 −13.31、Fold2025 ±0.00 → 不成立 | 棄却 |
| `P12_stack` | 393的中・85.16% 不成立（回収率） | 273的中・91.54% 不成立（回収率） | Fold2024 −16.77 → 不成立 | 棄却 |
| `P12_stack_mix` | 391的中・89.35% 不成立 | 269的中・91.57% 不成立（回収率） | 最大の低下は Split2 −7.60 → 成立 | 棄却 |

## 全カット比較
表記: 的中数（的中率）/ 参考回収率 / 0頭絡み。`H_prev_all3` は参考行。

"""
tail = """

## 参考: 一律適用（後知恵。採用判断には使わない）
`P12_qsm_Y_w025` は OOS連結・確認期間で P4 を的中数・回収率とも上回り、Fold2024 の回収率低下は −5.69pt にとどまる。一方、Split2 の選別期間（2026年前半）では ≤3歳 のみの候補も含めて P4 を両方で上回る候補がなく、Fold2025 の選別期間（2024年）でも同様だった。前向き期間で確かめるまでは候補扱いにしない。

## 出力ファイル
- `reports/phase12_preregistration.md`、`reports/phase12_p4_rework.md`
- `experiments/phase12/`: `build_components.py`、`components.pkl`、`train_losses.py`、`loss_scores_job0〜7.csv.gz`、`build_a.py`、`phase12_scores.csv.gz`、`phase12_a_choices.json`、`build_bc.py`、`phase12_bc_scores.csv.gz`、`phase12_b_choices.json`、`eval_common.py`、`eval_a.py`、`phase12_eval_layers.csv`、`phase12_eval_diff_vs_p4.csv`、`tables_phase12.md`、診断スクリプト（`diag_*.py`）
"""
open("reports/phase12_p4_rework.md", "w").write(head + sel_tbl + mid + tables + tail)
