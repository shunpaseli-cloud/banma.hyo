"""Phase14: テスト評価。出力 phase14_eval_layers.csv, phase14_eval_diff_vs_p4.csv, phase14_race_results.csv.gz"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
PERIODS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
KUBUN = ["≥4歳平場", "合計", "≤3歳", "重賞"]
B = pd.read_csv("phase14_boxes.csv.gz", low_memory=False)
models = ["P4_layer_rule", "P14_selected"] + [m for m in ["P14_K_l010", "P14_K_l020", "P14_K_l030", "P14_G_e005", "P14_G_e010", "P14_L_w025", "P14_L_w050", "P14_L_w100"]]
J = {}
for m in models:
    for sp, rs in TM.items():
        g = B[(B.model == m) & (B.split == sp) & (B.rule_split == rs)]
        J[(m, sp)] = E.judge(races, g[["rid", "box"]])
bj = races.copy(); bj["hit"] = bj.bench_hit; bj["pay"] = bj.bench_pay; bj["zero"] = bj.bench_zero
def oos(m): return pd.concat([J[(m, s)] for s in ["Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]], ignore_index=True)
def per(m, pn):
    if pn == "Split1 テスト2026年": return J[(m, "Split1_test2026")]
    if pn == "Split2 テスト2026年後半": return J[(m, "Split2_test2026H2")]
    if pn in ("Fold2024", "Fold2025", "Fold2026"): return J[(m, "Split3_" + pn)]
    o = oos(m)
    return E.period_slice(o, "2025-01-01", "2026-11-07") if pn == "確認期間" else o
def sub(j, k):
    return j if k == "合計" else j[j.layer == k]
rows, diffs, rr = [], [], []
for pn in PERIODS:
    b0 = per("P4_layer_rule", pn)
    bb = bj[bj.rid.isin(set(b0.rid))]
    for m in ["H_prev_all3"] + models:
        jj = bb if m == "H_prev_all3" else per(m, pn)
        for k in KUBUN:
            x = sub(jj, k); n = len(x)
            a, b, c, d = E._block_boot(x.date.values, x.hit.values.astype(float), x.pay.values.astype(float))
            rows.append(dict(期間=pn, モデル=m, 区分=k, 対象R=n, 的中数=int(x.hit.sum()), 的中率=round(x.hit.mean()*100, 2),
                的中率95CI=f"[{a:.2f}, {b:.2f}]", 参考回収率=round(x.pay.sum()/(n*600)*100, 2), 回収率95CI=f"[{c:.2f}, {d:.2f}]",
                頭絡み0=int(x.zero.sum())))
            if m not in ("P4_layer_rule",):
                y = sub(b0, k)
                dd = E.paired_diff_boot(x, y)
                diffs.append(dict(期間=pn, モデル=m, 区分=k, 対象R=n, 的中数差=int(x.hit.sum()-y.hit.sum()),
                    的中率差pt=round(dd["d_hit_pt"], 2), 的中率差CI=f'[{dd["d_hit_lo"]:+.2f}, {dd["d_hit_hi"]:+.2f}]',
                    回収率差pt=round(dd["d_ret_pt"], 2), 回収率差CI=f'[{dd["d_ret_lo"]:+.2f}, {dd["d_ret_hi"]:+.2f}]'))
        if m != "H_prev_all3":
            t = jj[["rid", "date", "layer", "hit", "pay", "zero"]].copy(); t["期間"] = pn; t["モデル"] = m; rr.append(t)
R = pd.DataFrame(rows); D = pd.DataFrame(diffs)
R.to_csv("phase14_eval_layers.csv", index=False); D.to_csv("phase14_eval_diff_vs_p4.csv", index=False)
pd.concat(rr).to_csv("phase14_race_results.csv.gz", index=False, compression="gzip")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
show = ["P4_layer_rule", "P14_selected", "H_prev_all3"]
print(R[R.モデル.isin(show) & R.区分.isin(["≥4歳平場", "合計"])].to_string(index=False))
print(D[D.モデル.isin(["P14_selected"]) & D.区分.isin(["≥4歳平場", "合計"])].to_string(index=False))
print("---- uniform reference")
print(R[~R.モデル.isin(show) & R.区分.isin(["≥4歳平場", "合計"])][["期間","モデル","区分","対象R","的中数","的中率","参考回収率","頭絡み0"]].to_string(index=False))
print(D[~D.モデル.isin(show) & D.区分.isin(["≥4歳平場"])][["期間","モデル","的中数差","回収率差pt"]].to_string(index=False))
# other layers unchanged?
for k in ["≤3歳", "重賞"]:
    dd = D[(D.モデル == "P14_selected") & (D.区分 == k)]
    print(k, "selected diff hits", dd.的中数差.tolist(), "ret", dd.回収率差pt.tolist())
