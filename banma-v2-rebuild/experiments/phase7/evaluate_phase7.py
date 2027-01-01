"""Phase 7: 全カット評価（本番 H_prev_all3、P4_layer_rule、A、B、P7_selected）。2歳のみ内訳つき。
出力（新規）: experiments/phase7/phase7_eval_layers.csv, phase7_eval_diff_vs_p4.csv, phase7_eval_age2.csv
"""
import warnings
warnings.filterwarnings("ignore")
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P7 = "/home/workdir/banma-v2-rebuild/experiments/phase7/"
races = E.load_races()
S = pd.read_csv(P7 + "phase7_rule_scores.csv.gz")
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
T = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase6/feat_base_noext.pkl")[["rid", "age"]]
g = T.groupby("rid").age
AGE2 = pd.DataFrame({"age2race": g.max() <= 2}).reset_index()

TESTMAP = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
           "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}

def judged(model, split):
    rs = TESTMAP[split]
    gg = S[(S.model == model) & (S.split == split) & (S.rule_split == rs)]
    return E.judge(races, E.top3_from_scores(gg, "score"))

MODELS = ["P4_layer_rule", "P7_A_all", "P7_B_young", "P7_selected"]
J = {(m, s): judged(m, s) for m in MODELS for s in TESTMAP}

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

layers, diffs, age2 = [], [], []
def diffrow(m, pname, L, a, b):
    d = E.paired_diff_boot(a, b)
    return dict(モデル=m, 期間=pname, 層=L, 対象R=len(a), 的中数差=int(a.hit.sum() - b.hit.sum()),
                的中率差pt=d["d_hit_pt"], 的中率差lo=d["d_hit_lo"], 的中率差hi=d["d_hit_hi"],
                回収率差pt=d["d_ret_pt"], 回収率差lo=d["d_ret_lo"], 回収率差hi=d["d_ret_hi"])

def a2row(m, pname, jj):
    x = jj.merge(AGE2, on="rid", how="left")
    x = x[x.age2race.fillna(False).astype(bool)]
    return x

for pname, fn in PERIODS.items():
    base = fn("P4_layer_rule")
    ids = set(base.rid)
    bj = bench_j[bench_j.rid.isin(ids)]
    for m, jj in [("H_prev_all3", bj)] + [(m, fn(m)) for m in MODELS]:
        t = E.summarize(jj, by_layer=True, boot=True)
        t.insert(0, "モデル", m); t.insert(1, "期間", pname)
        layers.append(t)
        if m != "P4_layer_rule":
            for L in ["合計"] + E.LAYERS:
                a = jj if L == "合計" else jj[jj.layer == L]
                b = base if L == "合計" else base[base.layer == L]
                diffs.append(diffrow(m, pname, L, a, b))
            a2a = a2row(m, pname, jj); a2b = a2row("P4", pname, base)
            diffs.append(diffrow(m, pname, "2歳のみ", a2a, a2b))
        x = a2row(m, pname, jj)
        age2.append(dict(モデル=m, 期間=pname, 区分="2歳のみ", 対象R=len(x), 的中数=int(x.hit.sum()),
                         的中率=round(float(x.hit.mean() * 100), 2) if len(x) else np.nan,
                         参考回収率=round(float(x.pay.sum() / (len(x) * 600) * 100), 2) if len(x) else np.nan, 頭絡み0=int(x.zero.sum())))
L = pd.concat(layers, ignore_index=True)
L.to_csv(P7 + "phase7_eval_layers.csv", index=False, encoding="utf-8-sig")
D = pd.DataFrame(diffs)
D.to_csv(P7 + "phase7_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")
A2 = pd.DataFrame(age2)
A2.to_csv(P7 + "phase7_eval_age2.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 800); pd.set_option("display.max_columns", 30)
print(L.columns.tolist())
print(L.round(2).to_string())
print(D.round(2).to_string())
print(A2.to_string())
