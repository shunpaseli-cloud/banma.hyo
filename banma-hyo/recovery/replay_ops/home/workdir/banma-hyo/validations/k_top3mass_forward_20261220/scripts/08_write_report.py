#!/usr/bin/env python3
"""08: write report.md from summary.json (numbers pulled directly from computed outputs)."""
import json
MY = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220"; OUT = f"{MY}/outputs"
S = json.load(open(f"{OUT}/summary.json"))
L = []; A = L.append
PT = S["periods_fixed_thr"]; RC = S["rolling_compare"]; BS = S["bootstrap"]; ST = S["stability"]
PN = {"sel": "選定 2023–24", "con": "確認 2025/01/01–2026/11/07", "rec": "直近 2026/11/08–12/14", "post_sel_to_1214": "選定後〜12/14",
      "fwd_1219": "新規未見 12/19", "post_sel_to_1219": "選定後〜12/19"}
LN = {"Y": "≤3歳", "O_normal": "≥4歳平場", "O_graded": "重賞"}
f = lambda v: "—" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))
pc = lambda v: "—" if v is None else f"{v*100:.1f}%"
A("# K_top3mass_q60_all 前向き検証（2026-12-20）")
A("")
A("完全読み取り専用。本番ファイルの変更・commit・push・デプロイは行っていない。")
A("")
A("## 結論")
pA = PT["A"]; pB = PT["B"]
A(f"- **12/19（新規未見・12R）**: 全レース購入は土台A/Bとも **1本的中・ROI {pA['fwd_1219']['all']['roi_all']:.2f}%**。K_top3mass_q60_all は **6R購入・1本保持・ROI {pA['fwd_1219']['K']['roi']:.2f}%**（土台A・B同一）。唯一の的中（R3, 3,130円）を保持し、外れた6Rを見送ったため全レースよりROIは高いが、**1日12R・的中1本では統計的な判断はできない**。")
A(f"- **選定後通算（2025/01/01〜12/19, 3,379R）**: 土台A K = {pA['post_sel_to_1219']['K']['bets']}R購入・{pA['post_sel_to_1219']['K']['hits']}本・ROI {pA['post_sel_to_1219']['K']['roi']:.2f}%（全レース {pA['post_sel_to_1219']['all']['hits_all']}本・{pA['post_sel_to_1219']['all']['roi_all']:.2f}%、差 {pA['post_sel_to_1219']['K']['roi_diff_pt']:+.2f}pt、95%CI [{BS['A']['post_sel_to_1219']['fixed']['roi_diff_ci95'][0]:+.2f}, {BS['A']['post_sel_to_1219']['fixed']['roi_diff_ci95'][1]:+.2f}]）。土台B K = {pB['post_sel_to_1219']['K']['bets']}R・{pB['post_sel_to_1219']['K']['hits']}本・ROI {pB['post_sel_to_1219']['K']['roi']:.2f}%（全レース {pB['post_sel_to_1219']['all']['roi_all']:.2f}%、差 {pB['post_sel_to_1219']['K']['roi_diff_pt']:+.2f}pt、95%CI [{BS['B']['post_sel_to_1219']['fixed']['roi_diff_ci95'][0]:+.2f}, {BS['B']['post_sel_to_1219']['fixed']['roi_diff_ci95'][1]:+.2f}]）。")
A("- ROIの上乗せ方向は維持しているが、開催日ブロックbootstrapの95%CIは0をまたぐ。四半期では8期中 土台A 7期・土台B 5期でプラス、ただし2025Q3のような大きなマイナス期もあり、月別では土台A 14勝10敗・土台B 13勝11敗。効果は≤3歳に偏り、≥4歳平場では小さい。")
A("- 判定: **前向きの反証は出ていないが、採用を確定できるほどの新規データもない**。12/20・12/21以降の発走前ログを積み上げて判断するのが妥当。")
A("")
A("## 前提・注意")
for c in S["caveats"]: A(f"- {c}")
A("- 12/20・12/21 の発走前ログは、未確定の直前レース水分を本番 recommendations の発走前予報（12/20 2.1%、12/21 2.2%）で代用した forecast_filled を主とし、前半ダンプのまま（既定値1.6%）の asis_dump も併記。")
A("")
A("## 再現・上流チェック")
u = S["upstream_checks"]
A(f"- Y再学習（拡張） vs 既存 y_data_and_raw_20261214.npz（{u['y_ext_vs_1214']['n_old']:,}行）: 全配列で最大差 0.0・不一致 0。")
A(f"- O月次PL延長 vs 既存 o_scores_20261214.json: PROD n={u['o_walk_ext']['PROD']['n']:,} 最大差 {u['o_walk_ext']['PROD']['maxdiff']}、O_H50 n={u['o_walk_ext']['O_H50']['n']:,} 最大差 {u['o_walk_ext']['O_H50']['maxdiff']}、学習に予測月以降の行 0。12/19の≥4歳平場3Rは再学習O_H50（posthocではない）。")
A(f"- K_top3mass_q60_all 再現: 土台A 不一致 {S['reproduction']['A']['flag_mismatch']}/{S['reproduction']['A']['n']}、土台B 不一致 {S['reproduction']['B']['flag_mismatch']}/{S['reproduction']['B']['n']}。")
t = S["fixed_thresholds_2023_24"]
A(f"- 2023–24固定q60閾値（top3mass）: 土台A ≤3歳 {t['A']['Y']:.4f} / ≥4歳平場 {t['A']['O_normal']:.4f}、土台B ≤3歳 {t['B']['Y']:.4f} / ≥4歳平場 {t['B']['O_normal']:.4f}。重賞は常時購入。")
yh = u["yhat_new"]["values"]
A(f"- 前日帯 yhat: 12/19 {yh['2026-12-19']}、12/20 {yh['2026-12-20']}、12/21 {yh['2026-12-21']}（{u['yhat_new']['note_21']}）。")
A("")
A("## 期間別成績（固定q60、600円/R）")
for b in ("A", "B"):
    A(""); A(f"### 土台{b}（{'SEL_PICK S2あり' if b=='A' else 'SEL_PICK S2なし'}）")
    A("")
    A("| 期間 | 全R | 全的中 | 全ROI | K購入R (購入率) | K的中 (保持率) | K ROI | K−全 差 | K top1除外 | K top3除外 | ≤3歳 K (購入/的中/ROI) | ≥4歳平場 K | 重賞 K |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
    for p in ("sel", "con", "rec", "post_sel_to_1214", "fwd_1219", "post_sel_to_1219"):
        a = PT[b][p]["all"]; k = PT[b][p]["K"]; bl = k["by_layer"]
        lay = lambda L: f"{bl[L]['bets']}/{bl[L]['hits']}/{f(bl[L]['roi'])}%" if bl[L]["races"] else "—"
        A(f"| {PN[p]} | {a['races']} | {a['hits_all']} | {f(a['roi_all'])}% | {k['bets']} ({pc(k['purchase_rate'])}) | {k['hits']} ({pc(k['hit_retention'])}) | {f(k['roi'])}% | {k['roi_diff_pt']:+.2f}pt | {f(k['roi_ex_top1'])}% | {f(k['roi_ex_top3'])}% | {lay('Y')} | {lay('O_normal')} | {lay('O_graded')} |")
A("")
A("## 12/19 レース別")
A("")
A("| R | 層 | BOX(A=B) | 的中 | 払戻 | top3mass | 閾値A / 閾値B | K購入 |")
A("|---|---|---|---:|---:|---:|---|---|")
for x in S["detail_1219"]:
    A(f"| {int(x['rid'][-2:])} | {LN[x['layer']]} | {x['box_A']} | {x['hit_A']} | {x['pay_A']:,} | {x['top3mass_A']:.4f} | {x['thr_A']:.4f} / {x['thr_B']:.4f} | {'買' if x['buy_K_A'] else '見送'} |")
r10 = S["R10_deadheat"]
A("")
A(f"- R10（2着同着）: 三連単払戻は 4-1-10 60,980円 と 4-10-1 68,870円 の2通りで、対象3頭は同一 {{1,4,10}}。3頭BOXは6通りすべてを含むため、BOX={{1,4,10}} なら両方（計129,850円）を受け取る。実際のBOXは土台A/Bとも {r10['box_A']} で、どちらの払戻にも該当せず不的中（K も見送り）。")
A("- R3・R6は競走中止馬あり。結果・払戻は verified_results の確定値を使用。")
A("- 検出力: 12R・購入6R・的中1本のため、ROI差の信頼区間は極めて広く、この1日だけでフィルターの有効性は判定できない。")
A("")
A("## (a) 固定q60 vs 拡張窓（毎月更新）q60")
A("")
A("| 土台 | 期間 | 固定 購入/的中/ROI/差 | 拡張窓 購入/的中/ROI/差 | 判定差R |")
A("|---|---|---|---|---:|")
for b in ("A", "B"):
    for p in ("con", "rec", "fwd_1219", "post_sel_to_1214", "post_sel_to_1219"):
        x = RC[b][p]["fixed"]; e = RC[b][p]["expanding"]
        A(f"| {b} | {PN[p]} | {x['bets']}/{x['hits']}/{f(x['roi'])}%/{x['roi_diff_pt']:+.2f}pt | {e['bets']}/{e['hits']}/{f(e['roi'])}%/{e['roi_diff_pt']:+.2f}pt | {RC[b][p]['flag_diff']} |")
ex = S["expanding_thresholds_by_month"]
A("")
A(f"- 拡張窓閾値の範囲: 土台A ≤3歳 {min(v['Y'] for v in ex['A'].values()):.4f}–{max(v['Y'] for v in ex['A'].values()):.4f}、≥4歳平場 {min(v['O_normal'] for v in ex['A'].values()):.4f}–{max(v['O_normal'] for v in ex['A'].values()):.4f}。固定閾値との差は小さく、結論は変わらない。")
for g, gn in (("quarter", "(b) 四半期別"), ("month", "(b) 月別")):
    A(""); A(f"## {gn}")
    for b in ("A", "B"):
        A(""); A(f"土台{b}")
        A("")
        A("| 期間 | R | 購入率 | 全的中 | K的中 | 保持率 | 全ROI | K ROI | 差 | 拡張窓 K ROI / 差 | 開催日 勝/負/分 |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
        for x in ST[b][g]:
            A(f"| {x['period']} | {x['races']} | {pc(x['purchase_rate'])} | {x['hits_all']} | {x['hits']} | {pc(x['hit_retention'])} | {f(x['roi_all'])}% | {f(x['roi'])}% | {x['roi_diff_pt']:+.2f}pt | {f(x['exp_roi'])}% / {x['exp_roi_diff_pt']:+.2f}pt | {x['day']['win']}/{x['day']['lose']}/{x['day']['tie']} |")
A("")
A("開催日勝率（K の当日ROI > 全レースの当日ROI の日。同じ場合は分）:")
A("")
A("| 土台 | 期間 | 日数 | 勝/負/分 | 勝率(分除く) | 勝率(分=0.5) |")
A("|---|---|---:|---|---:|---:|")
for b in ("A", "B"):
    for p in ("con", "rec", "post_sel_to_1214", "post_sel_to_1219"):
        d = ST[b][f"day_{p}"]
        A(f"| {b} | {PN[p]} | {d['days']} | {d['win']}/{d['lose']}/{d['tie']} | {pc(d['win_rate_excl_ties'])} | {pc(d['win_rate_incl_ties'])} |")
A("")
A("## (c) 開催日ブロック bootstrap（1,000回, seed 20261206）")
A("")
A("| 土台 | 期間 | K ROI [95%CI] | 全ROI [95%CI] | 差 [95%CI] | P(差≤0) | K的中 [95%CI] |")
A("|---|---|---|---|---|---:|---|")
for b in ("A", "B"):
    for p in ("sel", "con", "rec", "post_sel_to_1214", "post_sel_to_1219"):
        for kind in ("fixed", "expanding"):
            v = BS[b][p][kind]
            A(f"| {b} | {PN[p]} {'固定' if kind=='fixed' else '拡張窓'} | {v['roi_K']:.2f}% [{v['roi_K_ci95'][0]:.2f}, {v['roi_K_ci95'][1]:.2f}] | {v['roi_all']:.2f}% [{v['roi_all_ci95'][0]:.2f}, {v['roi_all_ci95'][1]:.2f}] | {v['roi_diff_pt']:+.2f} [{v['roi_diff_ci95'][0]:+.2f}, {v['roi_diff_ci95'][1]:+.2f}] | {v['p_diff_le0']:.3f} | {v['hits_K']} [{v['hits_K_ci95'][0]:.0f}, {v['hits_K_ci95'][1]:.0f}] |")
    for L in ("Y", "O_normal", "O_graded"):
        v = BS[b][f"post_sel_to_1219_{L}"]["fixed"]
        A(f"| {b} | 選定後〜12/19 {LN[L]} 固定 | {v['roi_K']:.2f}% [{v['roi_K_ci95'][0]:.2f}, {v['roi_K_ci95'][1]:.2f}] | {v['roi_all']:.2f}% [{v['roi_all_ci95'][0]:.2f}, {v['roi_all_ci95'][1]:.2f}] | {v['roi_diff_pt']:+.2f} [{v['roi_diff_ci95'][0]:+.2f}, {v['roi_diff_ci95'][1]:+.2f}] | {v['p_diff_le0']:.3f} | {v['hits_K']} [{v['hits_K_ci95'][0]:.0f}, {v['hits_K_ci95'][1]:.0f}] |")
A("")
A("## (d) 時間リーク確認")
lk = S["leak_check"]
A(f"- 2025-01-01以降の着順・払戻を層内でスクランブル（変更行 土台A {lk['A']['future_outcomes_changed_rows']} / 土台B {lk['B']['future_outcomes_changed_rows']}）: 固定閾値一致 土台A {lk['A']['thresholds_identical']} / 土台B {lk['B']['thresholds_identical']}、2025年以前の判定フラグ変更 土台A {lk['A']['past_flags_changed']} / 土台B {lk['B']['past_flags_changed']}、拡張窓フラグ変更 土台A {lk['A']['expanding_flags_changed_all']} / 土台B {lk['B']['expanding_flags_changed_all']}、top3mass変更 0。")
A("")
A("## 12/20・12/21 発走前ログ")
fs = S["forward_summary"]
A("")
A("| 変種 | 日 | 土台 | R数 | 買いR数 | 買い対象 |")
A("|---|---|---|---:|---:|---|")
for tag in ("forecast_filled", "asis_dump"):
    for day in ("2026-12-20", "2026-12-21"):
        for b in ("A", "B"):
            v = fs[tag][day][b]
            A(f"| {tag}{'（主）' if tag=='forecast_filled' else ''} | {day} | {b} | {v['races']} | {v['buy']} | {', '.join('R'+r[-2:] for r in v['list'])} |")
A("")
A(f"- 変種間でBOXが変わったレース: {', '.join(S['variant_box_diff']['A']) or 'なし'}（12/21 R02 は ≤3歳BOXが 4-5-9 → 3-4-9）。")
A(f"- `outputs/forward_picks_20261220_1221.json` sha256 = `{S['forward_picks_sha256']}`")
A("")
A("## 保護ファイル")
A(f"- 保護3ファイル（両配置）の sha256 前後一致: {S['protected_identical']}（outputs/protected_before.txt / protected_after.txt）。")
A("")
A("## ファイル")
A("- scripts/05_walk_O_and_bases.py, 06_forward_and_rolling.py, 07_report_chart.py, 08_write_report.py")
A("- outputs/summary.json, outputs/k_top3mass_forward_chart.png, outputs/forward_picks_20261220_1221.json(.sha256), outputs/races_flags_forward.csv, outputs/protected_after.txt")
open(f"{MY}/report.md", "w").write("\n".join(L) + "\n")
print("wrote report", len(L))
