"""Phase 11: 全カット・年別評価（本番 H_prev_all3、P4_layer_rule、6候補一律、P11_selected）
出力（新規）: experiments/phase11/phase11_eval_layers.csv, phase11_eval_diff_vs_p4.csv, phase11_eval_years.csv, phase11_race_results.csv.gz
"""
import warnings
warnings.filterwarnings("ignore")
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P11 = "/home/workdir/banma-v2-rebuild/experiments/phase11/"
races = E.load_races()
S = pd.read_csv(P11 + "phase11_scores.csv.gz")
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
T = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase6/feat_base_noext.pkl")[["rid", "age"]]
AGE2 = pd.DataFrame({"age2race": T.groupby("rid").age.max() <= 2}).reset_index()

TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
CANDS = ["P11_Y_w025", "P11_Y_w050", "P11_Y_w075", "P11_A_w025", "P11_A_w050", "P11_A_w075"]
MODELS = ["P4_layer_rule"] + CANDS + ["P11_selected"]
J = {}
for m in MODELS:
    for sp, rs in TM.items():
        g = S[(S.model == m) & (S.split == sp) & (S.rule_split == rs)]
        j = E.judge(races, E.top3_from_scores(g, "score")).merge(AGE2, on="rid", how="left")
        j["age2"] = j.age2race.fillna(False).astype(bool) & (j.layer == "≤3歳")
        J[(m, sp)] = j
bj = races.copy()
bj["hit"] = bj.bench_hit; bj["pay"] = bj.bench_pay; bj["zero"] = bj.bench_zero
bj = bj.merge(AGE2, on="rid", how="left")
bj["age2"] = bj.age2race.fillna(False).astype(bool) & (bj.layer == "≤3歳")

def oos(m):
    return pd.concat([J[(m, s)] for s in ["Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]], ignore_index=True)

def per(m, pn):
    if pn == "Split1 テスト2026年": return J[(m, "Split1_test2026")]
    if pn == "Split2 テスト2026年後半": return J[(m, "Split2_test2026H2")]
    if pn in ("Fold2024", "Fold2025", "Fold2026"): return J[(m, "Split3_" + pn)]
    o = oos(m)
    if pn == "確認期間": return E.period_slice(o, "2025-01-01", "2026-11-07")
    return o

PERIODS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
KUBUN = ["≤3歳", "≥4歳平場", "重賞", "合計", "2歳のみ"]

def sub(j, k):
    if k == "合計": return j
    if k == "2歳のみ": return j[j.age2]
    return j[j.layer == k]

def stats(x):
    n = len(x)
    return dict(対象R=n, 的中数=int(x.hit.sum()), 的中率=round(float(x.hit.mean() * 100), 2) if n else np.nan,
                参考回収率=round(float(x.pay.sum() / (n * 600) * 100), 2) if n else np.nan, 頭絡み0=int(x.zero.sum()))

def drow(pn, m, k, a, b, key="期間"):
    d = E.paired_diff_boot(a, b)
    return {key: pn, "モデル": m, "区分": k, "対象R": len(a), "的中数差": int(a.hit.sum() - b.hit.sum()),
            "的中率差pt": round(d["d_hit_pt"], 2), "的中率差lo": round(d["d_hit_lo"], 2), "的中率差hi": round(d["d_hit_hi"], 2),
            "回収率差pt": round(d["d_ret_pt"], 2), "回収率差lo": round(d["d_ret_lo"], 2), "回収率差hi": round(d["d_ret_hi"], 2)}

rows, diffs = [], []
for pn in PERIODS:
    base = per("P4_layer_rule", pn)
    b = bj[bj.rid.isin(set(base.rid))]
    for m, jj in [("H_prev_all3", b)] + [(m, per(m, pn)) for m in MODELS]:
        for k in KUBUN:
            x = sub(jj, k)
            r = dict(期間=pn, モデル=m, 区分=k); r.update(stats(x)); rows.append(r)
            if m != "P4_layer_rule":
                diffs.append(drow(pn, m, k, x, sub(base, k)))
L = pd.DataFrame(rows); D = pd.DataFrame(diffs)
L.to_csv(P11 + "phase11_eval_layers.csv", index=False, encoding="utf-8-sig")
D.to_csv(P11 + "phase11_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")

yr, yd = [], []
for y in ["Fold2024", "Fold2025", "Fold2026"]:
    base = per("P4_layer_rule", y)
    b = bj[bj.rid.isin(set(base.rid))]
    for m, jj in [("H_prev_all3", b)] + [(m, per(m, y)) for m in MODELS]:
        for k in KUBUN:
            x = sub(jj, k)
            r = dict(年=y.replace("Fold", "") + "年", モデル=m, 区分=k); r.update(stats(x)); yr.append(r)
            if m != "P4_layer_rule":
                yd.append(drow(y.replace("Fold", "") + "年", m, k, x, sub(base, k), key="年"))
Y = pd.DataFrame(yr); YD = pd.DataFrame(yd)
Y.to_csv(P11 + "phase11_eval_years.csv", index=False, encoding="utf-8-sig")
YD.to_csv(P11 + "phase11_eval_years_diff_vs_p4.csv", index=False, encoding="utf-8-sig")

rr = []
for m in MODELS:
    for sp in TM:
        x = J[(m, sp)][["rid", "date", "layer", "box", "hit", "pay", "zero", "age2"]].copy()
        x["split"] = sp; x["model"] = m; rr.append(x)
pd.concat(rr).to_csv(P11 + "phase11_race_results.csv.gz", index=False, compression="gzip")

pd.set_option("display.width", 260); pd.set_option("display.max_rows", 3000); pd.set_option("display.max_columns", 30)
print(L.to_string(index=False))
print(D.to_string(index=False))
print(Y.to_string(index=False))
print(YD.to_string(index=False))
