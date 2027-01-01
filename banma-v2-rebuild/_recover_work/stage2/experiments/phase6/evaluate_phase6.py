"""Phase 6: 全カット評価（本番 H_prev_all3、P4_layer_rule、候補 B/A21/A20、P6_selected）
出力（新規）: experiments/phase6/phase6_eval_summary.csv, phase6_eval_layers.csv, phase6_eval_diff_vs_p4.csv, phase6_eval_race_results.csv.gz
"""
import warnings
warnings.filterwarnings("ignore")
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P6 = "/home/workdir/banma-v2-rebuild/experiments/phase6/"
races = E.load_races()
S = pd.read_csv(P6 + "phase6_rule_scores_v2.csv.gz")
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")

TESTMAP = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
           "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}

def judged(model, split):
    rs = TESTMAP[split]
    g = S[(S.model == model) & (S.split == split) & (S.rule_split == rs)]
    return E.judge(races, E.top3_from_scores(g, "score"))

MODELS = ["P4_layer_rule", "P6_B_hist", "P6_A2021", "P6_A2020", "P6_selected"]
J = {}
for m in MODELS:
    for s in TESTMAP:
        J[(m, s)] = judged(m, s)

def oos(m):
    return pd.concat([J[(m, s)] for s in ["Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]], ignore_index=True)

PERIODS = {
    "Split1 テスト2026年": lambda m: J[(m, "Split1_test2026")],
    "Split2 テスト2026年後半": lambda m: J[(m, "Split2_test2026H2")],
    "Fold2024": lambda m: J[(m, "Split3_Fold2024")],
    "Fold2025": lambda m: J[(m, "Split3_Fold2025")],
    "Fold2026": lambda m: J[(m, "Split3_Fold2026")],
    "OOS連結": oos,
    "確認期間": lambda m: E.period_slice(oos(m), "2025-01-01", "2026-11-07"),
}

bench_j = races.copy()
bench_j["hit"] = bench_j.bench_hit; bench_j["pay"] = bench_j.bench_pay; bench_j["zero"] = bench_j.bench_zero

layers, diffs, summ = [], [], []
for pname, fn in PERIODS.items():
    base = fn("P4_layer_rule")
    ids = set(base.rid)
    bj = bench_j[bench_j.rid.isin(ids)]
    for m, jj in [("H_prev_all3", bj)] + [(m, fn(m)) for m in MODELS]:
        t = E.summarize(jj, by_layer=True, boot=True)
        t.insert(0, "モデル", m); t.insert(1, "期間", pname)
        layers.append(t)
        if m not in ("H_prev_all3", "P4_layer_rule"):
            for L in ["合計"] + E.LAYERS:
                a = jj if L == "合計" else jj[jj.layer == L]
                b = base if L == "合計" else base[base.layer == L]
                d = E.paired_diff_boot(a, b)
                diffs.append(dict(モデル=m, 期間=pname, 層=L, 対象R=len(a), 的中数差=int(a.hit.sum() - b.hit.sum()),
                                  的中率差pt=d["d_hit_pt"], 的中率差lo=d["d_hit_lo"], 的中率差hi=d["d_hit_hi"],
                                  回収率差pt=d["d_ret_pt"], 回収率差lo=d["d_ret_lo"], 回収率差hi=d["d_ret_hi"]))
        if m == "H_prev_all3":
            for L in ["合計"] + E.LAYERS:
                a = jj if L == "合計" else jj[jj.layer == L]
                b = base if L == "合計" else base[base.layer == L]
                d = E.paired_diff_boot(a, b)
                diffs.append(dict(モデル="H_prev_all3", 期間=pname, 層=L, 対象R=len(a), 的中数差=int(a.hit.sum() - b.hit.sum()),
                                  的中率差pt=d["d_hit_pt"], 的中率差lo=d["d_hit_lo"], 的中率差hi=d["d_hit_hi"],
                                  回収率差pt=d["d_ret_pt"], 回収率差lo=d["d_ret_lo"], 回収率差hi=d["d_ret_hi"]))
L = pd.concat(layers, ignore_index=True)
L.to_csv(P6 + "phase6_eval_layers.csv", index=False, encoding="utf-8-sig")
D = pd.DataFrame(diffs)
D.to_csv(P6 + "phase6_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
cols = ["モデル", "期間", "層", "対象R", "的中数", "的中率%", "参考回収率%", "0頭絡み"]
print(L[cols].round(2).to_string())
print(D.round(2).to_string())
