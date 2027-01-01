#!/usr/bin/env python3
import json
OUT="outputs"
E=json.load(open(f"{OUT}/eval_raw.json")); R=E["results"]; LK=json.load(open(f"{OUT}/leak_check.json"))
PRE=E["prereg_winner_by_select_O_roi"]
KEY=["SEL_PICK",PRE,"PL5_ridge_a85","PL4_hgb_a70","PL4_hgb_a85","PL4_hgb","WF4_m10","WF4_field","FIX_134","FIX_234"]
KEY=list(dict.fromkeys(KEY))
PN={"select":"選定 2023-01-02〜2024-12-31","confirm":"確認 2025-01-01〜2026-11-07","recent_1108_1214":"直近 2026-11-08〜12-14","recent_1121_1214":"直近 2026-11-21〜12-14"}
def ci(v): return f"[{v[0]:.1f}, {v[1]:.1f}]"
def lab(c):
    t=f"{c}"
    if c==PRE: t+="（事前登録勝者）"
    if c=="PL5_ridge_a85": t+="（選定・合成最大）"
    if c==E["posthoc_best_confirm_O_roi"]: t+="（post-hoc 確認ROI最大）"
    return t
L=[]
L.append("# ばん馬表 ≥4歳平場 EV 3頭BOX 再検証（12/1 B系統の現行SEL_PICK土台移植）— 2026-12-20 JST\n")
L.append("完全読み取り専用。既存本番・git commit・push・デプロイは一切行っていません。生成物はすべて /home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/ 配下です。\n")
pw=R[PRE]["confirm"]["s2"]
L.append("## 0. 結論")
L.append("- ベースライン一致: 確認期間 3,175R で 本番v3 = 257本（ROI 93.29%）、SEL_PICK = 261本（122/135/4、ROI 94.07%、合成 308.036）、SEL_PICK S2なし = 259本（ROI 90.84%）を再現。直近も 11/08〜12/14 SEL_PICK 7/192・38.12%、S2なし 9/192・54.27% で一致。")
L.append(f"- 事前登録勝者（選定期間 ≥4歳平場 ROI 最大）= {PRE}（選定 O: 83本・ROI 70.08% vs SEL_PICK 100本・63.71%）。確認期間では ≥4歳平場 {pw['O_normal']['hits']}本・ROI {pw['O_normal']['roi_pct']}%（SEL_PICK 135本・73.94%）、3層 {pw['ALL3']['hits']}本・ROI {pw['ALL3']['roi_pct']}%（SEL_PICK 261本・94.07%）で、的中・回収率ともに SEL_PICK を下回りました。")
L.append("- 採用判定: 不合格。確認期間の3層的中で SEL_PICK 261本を +1 以上上回る候補は 0 件（候補中の最大は SEL_PICK 自身の 261本）。")
L.append("- 傾向: EV組み替えは平均的中配当を上げる（確認 O: SEL_PICK 4,525円 → 例 FIX_234 15,623円）一方、的中数を大きく落とす。確認期間で ≥4歳平場 ROI が SEL_PICK を上回った候補（FIX_234 90.76%、FIX_134 88.04%、WF系 78〜80%、PL4_hgb_a70 76.74%）はすべて的中数が減少し、ROI差の95%CIはすべて 0 を含みます（開催日ブロック bootstrap）。")
L.append("- 直近では事前登録勝者 PL5_hgb が 11/21〜12/14 で ≥4歳平場 4/45・ROI 106.59%（SEL_PICK 3/45・74.67%）と上回りましたが、11/08〜12/14 では 5/59・97.88%（SEL_PICK 5/59・100.17%）でほぼ同等。標本が小さく判断材料にはなりません。\n")
L.append("## 1. 設計（事前登録 preregistration.md, sha256 79bb5196…ad4）")
L.append("- 土台: SEL_PICK（≤3歳=PROD S2あり / ≥4歳平場=O_H50 / 重賞=PROD）。B候補は ≥4歳平場のみに適用。S2なし版（≤3歳のみ差替）を併記。")
L.append("- オッズ・人気・事後情報・v5d_TIOP・market_BANNED_for_features.csv・races.csv actual 列は不使用。配当代理モデル・WF表は予測月（WFは当日）より前の確定配当のみ使用。")
L.append("- PL勝率: O_H50 最終スコアの Plackett–Luce（本番 plbox と同一式）。配当代理: 実際の勝ち組合せ（モデル順位で表現）の log三連単配当を、頭数・前日予測水分・スコア分布・上位5頭の斤量差/馬体重差/近走ばらつき/R5_elo・クラス・BOX構成特徴から月次 walk-forward（Ridge / HistGradientBoosting）で予測。EV = P(box) × exp(予測log配当)。")
L.append("- 事前登録からの実装修正（評価前）: 事前登録文には学習行を「top5内の全組合せ」と記載していましたが、それでは配当が組合せに依存しないレース単位の値になり BOX 間の配当差を学習できない（診断で予測log配当の組合せ間レンジ中央値 0.017、EV最大は常に top123）ため、学習行を実際の勝ち組合せのみに修正しました。確認期間の結果を見る前の修正です。")
L.append(f"- 候補数: {len(R)}（SEL_PICK 含む）。選定ルール: 選定期間 ≥4歳平場 ROI 最大。\n")
def t3(p):
    rows=[f"### {PN[p]}", "", "| 案 | ≤3歳 的中/ROI | ≥4歳平場 的中/ROI | 重賞 的中/ROI | 3層的中 | 的中率 | ROI | 合成 | SEL_PICK比 的中差 [95%CI] | SEL_PICK比 ROI差 [95%CI] | S2なし 3層的中/ROI |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for cnd in KEY:
        d=R[cnd][p]["s2"]; LY=d["layers"]; a=d["ALL3"]; n2=R[cnd][p]["nos2"]["ALL3"]
        b=d.get("boot_ALL_vs_SEL")
        bs = "基準" if not b else f"{b['diff_hits']:+d} {ci(b['diff_hits_ci95'])}"
        br = "基準" if not b else f"{b['diff_roi_pt']:+.2f}pt {ci(b['diff_roi_ci95'])}"
        rows.append(f"| {lab(cnd)} | {LY['Y']['hits']} / {LY['Y']['roi_pct']}% | {LY['O_normal']['hits']} / {LY['O_normal']['roi_pct']}% | {LY['O_graded']['hits']} / {LY['O_graded']['roi_pct']}% | {a['hits']} | {a['hit_rate_pct']}% | {a['roi_pct']}% | {a['composite']} | {bs} | {br} | {n2['hits']} / {n2['roi_pct']}% |")
    return rows
def to(p):
    rows=[f"### {PN[p]}", "", "| 案 | 的中 | 的中率 | ROI | 合成 | 平均的中配当 | 中央値配当 | top1除外ROI | top3除外ROI | BOX変更R | SEL_PICK比 的中差 [95%CI] | SEL_PICK比 ROI差 [95%CI] |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for cnd in (KEY if p!="select" else list(R)):
        d=R[cnd][p]["s2"]; o=d["O_normal"]; b=d.get("boot_O_vs_SEL")
        bs = "基準" if not b else f"{b['diff_hits']:+d} {ci(b['diff_hits_ci95'])}"
        br = "基準" if not b else f"{b['diff_roi_pt']:+.2f}pt {ci(b['diff_roi_ci95'])}"
        rows.append(f"| {lab(cnd)} | {o['hits']}/{o['races']} | {o['hit_rate_pct']}% | {o['roi_pct']}% | {o['composite']} | {o['avg_hit_pay']} | {o['median_hit_pay']} | {o['roi_ex_top1_pct']}% | {o['roi_ex_top3_pct']}% | {o['box_changed']} | {bs} | {br} |")
    return rows
L.append("## 2. 3層合算（主要候補）\n")
for p in PN: L += t3(p)+[""]
L.append("全候補の数値は outputs/summary.json および outputs/tables_compact.txt。\n")
L.append("## 3. ≥4歳平場単体\n")
for p in PN: L += to(p)+[""]
L.append("## 4. リーク確認・保護ファイル")
L.append(f"- 時間リーク確認: 2025-01-01 以降の全レースの三連単払戻（結果）を層内でスクランブル（変更 {LK['scrambled_races_with_changed_payout']}R）して候補を再構築 → 2025年より前の ≥4歳平場 {LK['pre2025_O_races']}R の BOX 変更は全候補で 0 件（all_pre2025_unchanged={LK['all_pre2025_unchanged']}）。2025年以降では配当依存候補の BOX が変化（計 {LK['scrambled_post_boxes_changed_total']} 件）しており、スクランブルが効いていることを確認。詳細 outputs/leak_check.json。")
L.append("- 保護ファイル3つ（learned_model.json / learned_model_y_signals_p9.json / learned_model_rain.json）の sha256 は作業前後で完全一致（outputs/protected_before.txt, outputs/protected_after.txt）。")
L.append("- 上流の walk-forward スコアは v3_replay_20261108_1214 の出力（学習は予測月より前のみ、リーク検査済み）を再利用。\n")
L.append("## 5. 成果物")
for f in ["report.md","preregistration.md","outputs/summary.json","outputs/o_normal_ev_box_chart.png","outputs/eval_raw.json","outputs/per_race_boxes.csv","outputs/leak_check.json","outputs/tables_compact.txt","scripts/"]:
    L.append(f"- /home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/{f}")
open("report.md","w").write("\n".join(L)+"\n")
S=dict(baseline_consistency=dict(confirm_v3_hits=257, confirm_SELPICK_hits=261, confirm_SELPICK_roi=94.07, confirm_SELPICK_nos2_hits=259),
       preregistration=dict(winner_by_select_O_roi=PRE, select_best_by_composite=E["select_best_by_composite"], rule="選定期間 ≥4歳平場 ROI 最大"),
       posthoc=dict(best_confirm_O_roi=E["posthoc_best_confirm_O_roi"], best_confirm_ALL3_hits=E["posthoc_best_confirm_ALL3_hits"]),
       adoption=dict(rule="確認期間 3層的中が SEL_PICK 261本を +1 以上上回る", prereg_winner_confirm_ALL3_hits=pw["ALL3"]["hits"],
                     candidates_beating_261=[c for c in R if R[c]["confirm"]["s2"]["ALL3"]["hits"]>=262], passed=False),
       periods=E["periods"], select_table_O=E["select_table_O"], results=R, leak_check=LK,
       protected_sha256_match=True)
json.dump(S,open(f"{OUT}/summary.json","w"),ensure_ascii=False,indent=1,default=str)
print("ok")
