import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
TT = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase6/feat_base_noext.pkl")[["rid", "age"]]
AGE2 = pd.DataFrame({"age2race": TT.groupby("rid").age.max() <= 2}).reset_index()
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
PERIODS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
KUBUN = ["≤3歳", "≥4歳平場", "重賞", "合計", "2歳のみ"]

def judge_models(S, models):
    J = {}
    for m in models:
        for sp, rs in TM.items():
            g = S[(S.model == m) & (S.split == sp) & (S.rule_split == rs)]
            j = E.judge(races, E.top3_from_scores(g, "score")).merge(AGE2, on="rid", how="left")
            j["age2"] = j.age2race.fillna(False).astype(bool) & (j.layer == "≤3歳")
            J[(m, sp)] = j
    return J

def bench_j():
    bj = races.copy()
    bj["hit"] = bj.bench_hit; bj["pay"] = bj.bench_pay; bj["zero"] = bj.bench_zero
    bj = bj.merge(AGE2, on="rid", how="left")
    bj["age2"] = bj.age2race.fillna(False).astype(bool) & (bj.layer == "≤3歳")
    return bj

def oos(J, m):
    return pd.concat([J[(m, s)] for s in ["Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]], ignore_index=True)

def per(J, m, pn):
    if pn == "Split1 テスト2026年": return J[(m, "Split1_test2026")]
    if pn == "Split2 テスト2026年後半": return J[(m, "Split2_test2026H2")]
    if pn in ("Fold2024", "Fold2025", "Fold2026"): return J[(m, "Split3_" + pn)]
    o = oos(J, m)
    if pn == "確認期間": return E.period_slice(o, "2025-01-01", "2026-11-07")
    return o

def sub(j, k):
    if k == "合計": return j
    if k == "2歳のみ": return j[j.age2]
    return j[j.layer == k]

def cell(x):
    n = len(x)
    if n == 0: return "0R"
    return f"{int(x.hit.sum())}（{x.hit.mean()*100:.2f}%）/ {x.pay.sum()/(n*600)*100:.2f}% / {int(x.zero.sum())}"

def evaluate(S, models, base="P4_layer_rule"):
    J = judge_models(S, models)
    bj = bench_j()
    rows, diffs = [], []
    for pn in PERIODS:
        b0 = per(J, base, pn)
        bb = bj[bj.rid.isin(set(b0.rid))]
        for m in ["H_prev_all3"] + models:
            jj = bb if m == "H_prev_all3" else per(J, m, pn)
            for k in KUBUN:
                x = sub(jj, k)
                n = len(x)
                r = dict(期間=pn, モデル=m, 区分=k, 対象R=n, 的中数=int(x.hit.sum()), 的中率=round(x.hit.mean()*100, 2) if n else np.nan,
                         参考回収率=round(x.pay.sum()/(n*600)*100, 2) if n else np.nan, 頭絡み0=int(x.zero.sum()))
                if k == "合計" and n:
                    a, b, c, d = E._block_boot(x.date.values, x.hit.values.astype(float), x.pay.values.astype(float))
                    r["的中率95%CI"] = f"[{a:.2f}, {b:.2f}]"; r["回収率95%CI"] = f"[{c:.2f}, {d:.2f}]"
                rows.append(r)
                if m not in (base,):
                    y = sub(b0, k)
                    dd = E.paired_diff_boot(x, y)
                    diffs.append(dict(期間=pn, モデル=m, 区分=k, 対象R=n, 的中数差=int(x.hit.sum()-y.hit.sum()),
                        的中率差pt=round(dd["d_hit_pt"], 2), 的中率差CI=f'[{dd["d_hit_lo"]:+.2f}, {dd["d_hit_hi"]:+.2f}]',
                        回収率差pt=round(dd["d_ret_pt"], 2), 回収率差CI=f'[{dd["d_ret_lo"]:+.2f}, {dd["d_ret_hi"]:+.2f}]'))
    return pd.DataFrame(rows), pd.DataFrame(diffs), J
