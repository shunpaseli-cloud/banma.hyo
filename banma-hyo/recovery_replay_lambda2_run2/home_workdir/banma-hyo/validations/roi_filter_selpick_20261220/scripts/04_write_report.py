#!/usr/bin/env python3
import json
W = "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220"
s = json.load(open(f"{W}/outputs/summary.json"))
PERJ = {"sel": "選定 2023-24", "con": "確認 2025-01-01〜2026-11-07", "rec": "直近 11/08〜12/14", "rec2": "不調 11/21〜12/14"}
def f(x, n=2): return f"{x:.{n}f}"
def ci(c): return f"[{c[0]:+.1f}, {c[1]:+.1f}]"
L = []
A = L.append
A("# ばん馬表 回収率最適化①: 見送り・条件絞り込み（12/1実験 C系統）の現行SEL_PICK／S2なし版への移植検証（2026-12-20 JST、完全読み取り専用）\n")
A("既存本番ファイルの変更・git commit・push・デプロイは一切行っていません。生成物はすべて __W__/ 配下です。\n".replace("__W__", W))
A("## 0. 結論")
A("- **ベースライン再現:** 確認期間（3,175R）で 土台A SEL_PICK **261本・ROI 94.07%**（122/135/4）、土台B S2なし **259本・ROI 90.84%**（120/135/4）。直近 11/08〜12/14 は A **7/192・38.12%**、B **9/192・54.27%**、11/21〜12/14 は A 5/144・33.11%、B 6/144・38.47% で、前回再現検証と完全一致しました。")
A("- **12/1のC系統（セル別の過去ROIで見送り）移植は、現行土台では直近に通用しませんでした。** 確認期間では C_layer80 が A で ROI 109.49%（土台 +15.4pt）、C_cell100 が 113.74% と上がりましたが、直近 11/08〜12/14 では A: C_layer80 10.59%、C_cell80 13.67%、C_cell100 0.00%、C_cellm80 15.05% と土台 38.12% を大きく下回りました（B でも C_layer80 33.91%、C_cellm80 31.69%）。C_layer80 は確認期間で ≥4歳平場を全R見送りにしており、直近で好調だった ≥4歳平場（5/59・100.17%）を捨てています。")
A("- **事前登録勝者（2023–24の選定期間ROIのみで決定）は、確認期間・直近の双方で土台を上回るものはありませんでした。**")
A("  - 購入率50%以上: K_gap14_q50_all（1位と4位のスコア確率差が層内中央値以上のレースのみ）→ 確認 A 90.54% / B 86.78%（土台比 −3.5 / −4.1pt）、直近 A 55.28%（6/117）/ B 59.34%（6/109）。直近ROIは上がりますが的中は土台 A 7本・B 9本から 6本に減ります。")
A("  - 購入率25〜50%: K_entropy_q30_skipO（≥4歳平場を全見送り＋≤3歳のエントロピー上位を見送り）→ 確認 A 105.48% / B 98.57% だが直近 A 13.16% / B 12.29%（各2的中）と大幅悪化。")
A("  - 購入率10〜25%: LF_skip_G_f_le8（重賞を除く8頭以下）→ 確認 103.60% だが直近 A 0/13・0%、B 1/13・76.03%（トップ1除外 0%）。")
A("- **注目（ただし事前登録の副次基準＝選定期間の合成スコア最大で選ばれたもの）:** K_top3mass_q60_all（モデル確率の上位3頭合計が層内で上位約40%のレースのみ購入、重賞は常に購入）は、直近 11/08〜12/14 で **土台Aの的中を1本も落とさずに** ROIを改善しました。A: 7的中のまま 購入98R・**ROI 74.68%**（土台 38.12%、差 +36.6pt、95%CI [+13.9, +61.6]）、B: 7的中（土台9本から−2）・購入88R・ROI 80.70%。11/21〜12/14 も A 5的中・66.23%、B 5的中・72.25%。確認期間は A 154本/1,335R・**108.00%**（+13.9pt、CI [−5.7, +33.0]）、B 151本/1,319R・97.89%。ただし選定基準を合成スコアにした副次勝者であり、主基準（選定ROI）の勝者ではないため、採用判断には前向き検証が必要です。")
A("- **事後最良（post-hoc、確認期間ROIで後から選んだもの）** は確認期間で 127〜173% に達しますが、選定期間では土台並み〜以下で、直近でも土台を上回りません（例: A K_entropy_q80_onlyY 確認 173.28% → 直近 38.06%）。確認期間の高さは選択バイアスを含むため、採用根拠にはしません。\n")

for base, bn in (("A", "土台A: SEL_PICK（≤3歳=PROD S2あり、≥4歳平場=O_H50、重賞=PROD）"), ("B", "土台B: SEL_PICK S2なし（完全point-in-time）")):
    E = s["bases"][base]["entries"]
    A(f"## {bn}\n")
    A("的中率は購入Rあたり。ROI・トップ除外ROIは購入額（600円×購入R）基準。合成=的中＋0.5×ROI%。95%CIは開催日ブロックbootstrap 1,000回（seed 20261206）による土台（全R購入）との差。\n")
    for p in ("sel", "con", "rec", "rec2"):
        A(f"### {PERJ[p]}\n")
        A("| 案 | 役割 | 購入R/全R (購入率) | 的中 | 的中率 | ROI | トップ1除外ROI | トップ3除外ROI | 合成 | ≤3歳 的中/購入R・ROI | ≥4歳平場 的中/購入R・ROI | 重賞 的中/購入R・ROI | ROI差 vs土台 [95%CI] | 的中率差/全R pt [95%CI] |")
        A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for e in E:
            x = e[p]; l = x["layers"]; bs = x.get("bootstrap_vs_base")
            lay = lambda k: f"{l[k]['hits']}/{l[k]['bets']}・{f(l[k]['roi'])}%"
            d1 = "—" if not bs else f"{bs['d_roi_pt']:+.2f} {ci(bs['roi_diff_ci95'])}"
            d2 = "—" if not bs else f"{bs['d_hit_per_race_pt']:+.2f} {ci(bs['hit_per_race_diff_ci95'])}"
            A(f"| {e['name']} | {e['role']} | {x['bets']}/{x['races']} ({x['purchase_rate']*100:.1f}%) | {x['hits']} | {f(x['hit_rate_per_bet'])}% | {f(x['roi'])}% | {f(x['roi_ex_top1'])}% | {f(x['roi_ex_top3'])}% | {f(x['composite'],3)} | {lay('Y')} | {lay('O_normal')} | {lay('O_graded')} | {d1} | {d2} |")
        A("")
    w = s["bases"][base]["winners_preregistered"]
    A("事前登録の選定結果（選定期間の購入率帯別）: " + "、".join(f"{k}: ROI最大 {v['by_roi']} / 合成最大 {v['by_composite']}（候補{v['n_eligible']}件、ROI上位5: {', '.join(v['top5_by_roi'])}）" for k, v in w.items()) + "\n")

A("## 候補名の読み方")
A("- C_layer80 / C_cell80 / C_cell100 / C_cellm80: 12/1実験と同一仕様。セル（層 / 層×頭数区分 / 層×頭数区分×湿り(LAG≥1.8)）ごとに、その開催日より前の同セルの累積ROI（土台BOXの払戻）が閾値（0.8 or 1.0）未満なら見送り。セルの過去レース数が minn（150/100）未満なら購入。")
A("- K_特徴_qXX_範囲: モデルスコアだけから計算した確信度で絞り込み。pbox=選択BOXのPL確率、gap14=1位と4位の勝率差、gap34=3位と4位の勝率差、top3mass=上位3頭の勝率合計、entropy=勝率分布の正規化エントロピー（小さいほど集中）。閾値は選定期間の層内分位点で固定。範囲 all=全層に適用（重賞はスコアが無いため常に購入）、onlyY=≤3歳のみ購入、skipO=≥4歳平場を見送り。")
A("- LF_層条件_f_頭数: 層条件×頭数。M_lag_*: 直前レース公式水分LAGの帯、M_yhat_*: 前日予測水分yhatの帯（_in_O は≥4歳平場だけに適用）。")
A("- 全304候補×2土台の一覧: outputs/candidates_table_baseA.csv / candidates_table_baseB.csv、購入フラグ: outputs/bets_all_candidates.csv。\n")
lk = s["leak_check"]
A("## point-in-time・リーク確認・保護ファイル")
A("- 人気・オッズ・事後情報・v5d_TIOP・market_BANNED_for_features.csv・races.csv の actual 列は不使用。絞り込みに使った情報は層・頭数・LAG（直前レースの公式水分）・前日予測水分yhat・モデルスコア由来の確信度のみ。")
A("- **土台Aは≤3歳で S2≥3.0 の heavy-int ゲートを使用**（前回再現検証と同じく、11/08以降のS2欠測日は直前公式水分LAGへフォールバック）。土台BはS2を使わない完全point-in-time版。")
A("- 公式実測含水率（official_moisture_pct）は LAG・前日最終値として使用しており、**発走前公表の厳密な時点は要確認** です。前日予報P0は 11/21〜12/12 の10開催日で Open-Meteo 日次上限のため P0=0 近似（前回検証で感度テストの影響0件）。")
A(f"- **時間リーク確認（outputs/leak_check.json）:** 2025-01-01以降の全レースの的中・払戻を層内でランダム置換して全候補を再計算 → 2025年より前の購入判定の変化は 土台A {lk['A']['changed_past_bet_total']}件 / 土台B {lk['B']['changed_past_bet_total']}件（各{lk['A']['n_candidates']}候補）、選定期間の成績・確信度閾値・事前登録勝者もすべて一致（A: {lk['A']['winners_identical']}、B: {lk['B']['winners_identical']}）。一方 2025年以降の購入判定は A {lk['A']['future_bets_changed']}件、B {lk['B']['future_bets_changed']}件変化しており、検定が無意味でない（walk-forward Cルールが結果に依存している）ことも確認。上流モデル自体のリーク確認は前回再現検証（walk-forward混入0件、着順スクランブル差0.0）を継承。")
A("- walk-forward Cルールは各開催日より前の結果のみで判定。静的フィルタの閾値・選定は2023–24のみ。")
A("- 注意: 候補数が多い（304/土台）ため、確認期間で高く見える候補には選択バイアスがあります。事前登録勝者と事後最良を分けて記載しています。直近区間は192R・的中7〜9本と小さく、CIが広い点に留意。")
A("- **保護ファイル3つの sha256:** /workspace・/home/workdir 配下の learned_model*.json 189ファイルを作業前後でハッシュ化し完全一致（outputs/protected_before.txt / protected_after.txt）。対象3ファイルは learned_model.json e657cd39…、learned_model_y_signals_p9.json 5194e13b…、learned_model_rain.json 470165d1… で期待値と一致。\n")
A("## ファイル")
for p in ["report.md", "outputs/summary.json", "outputs/roi_filter_chart.png", "outputs/baseline_check.json", "outputs/leak_check.json", "outputs/races_bases.csv", "outputs/candidates_all.json", "outputs/candidates_table_baseA.csv", "outputs/candidates_table_baseB.csv", "outputs/bets_all_candidates.csv", "scripts/preregistration.json", "scripts/01_build_races.py", "scripts/02_filters.py", "scripts/03_report.py", "scripts/04_write_report.py"]:
    A(f"- {W}/{p}")
open(f"{W}/report.md", "w").write("\n".join(L) + "\n")
print("written")
