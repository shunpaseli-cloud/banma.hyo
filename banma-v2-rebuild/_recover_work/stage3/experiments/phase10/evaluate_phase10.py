"""Phase 10: 全カット評価
出力（新規）: experiments/phase10/phase10_eval_layers.csv, phase10_eval_diff_vs_p4.csv, phase10_eval_years.csv, phase10_race_results.csv.gz, phase10_adoption.json
"""
import sys, json, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import numpy as np, pandas as pd
import eval_harness as E
P10 = "/home/workdir/banma-v2-rebuild/experiments/phase10/"
races = E.load_races()
S = pd.read_csv(P10 + "phase10_scores.csv.gz")
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
meta = S[(S.model == "P4_layer_rule")][["rule_split", "split", "rid", "is_age2", "q1"]].drop_duplicates()

TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
MODELS = ["P4_layer_rule", "H9-1", "H9-2", "H9-3"] + [f"{h}_fixed{p}" for h, ps in [("H9-1", [0.1, 0.2, 0.3]), ("H9-2", [0.1, 0.2, 0.3]), ("H9-3", [0.3, 0.5, 1.0])] for p in ps]
J = {}
for m in MODELS:
    for sp, rs in TM.items():
        g = S[(S.model == m) & (S.split == sp) & (S.rule_split == rs)]
        j = E.judge(races, E.top3_from_scores(g, "score"))
        mm = meta[(meta.split == sp) & (meta.rule_split == rs)][["rid", "is_age2", "q1"]]
        J[(m, sp)] = j.merge(mm, on="rid", how="left")
bj = races.copy()
bj["hit"] = bj.bench_hit; bj["pay"] = bj.bench_pay; bj["zero"] = bj.bench_zero
bj["box"] = bj.bench_box

def per(m, pname):
    if pname == "Split1 テスト2026年": return J[(m, "Split1_test2026")]
    if pname == "Split2 テスト2026年後半": return J[(m, "Split2_test2026H2")]
    if pname in ("Fold2024", "Fold2025", "Fold2026"): return J[(m, "Split3_" + pname)]
    o = pd.concat([J[(m, "Split3_" + f)] for f in ["Fold2024", "Fold2025", "Fold2026"]], ignore_index=True)
    if pname == "確認期間": return E.period_slice(o, "2025-01-01", "2026-11-07")
    return o

PERIODS = ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025", "Fold2026", "OOS連結", "確認期間"]
def subsets(j):
    a2 = j[j.is_age2]
    out = {"2歳のみ": a2, "Q1": a2[a2.q1], "Q1以外の2歳のみ": a2[~a2.q1]}
    for L in E.LAYERS: out[L] = j[j.layer == L]
    out["合計"] = j
    return out

def stats(x):
    n = len(x)
    return dict(対象R=n, 的中数=int(x.hit.sum()), 的中率=round(x.hit.mean() * 100, 2) if n else np.nan,
                参考回収率=round(x.pay.sum() / (n * 600) * 100, 2) if n else np.nan, 頭絡み0=int(x.zero.sum()))

rows, diffs = [], []
for pn in PERIODS:
    base = per("P4_layer_rule", pn)
    b = bj[bj.rid.isin(set(base.rid))].merge(base[["rid", "is_age2", "q1"]], on="rid")
    sb = subsets(base)
    for m, jj in [("H_prev_all3", b)] + [(m, per(m, pn)) for m in MODELS]:
        sj = subsets(jj)
        for k, x in sj.items():
            r = dict(期間=pn, モデル=m, 区分=k); r.update(stats(x)); rows.append(r)
            if m != "P4_layer_rule" and len(x):
                d = E.paired_diff_boot(x, sb[k])
                diffs.append(dict(期間=pn, モデル=m, 区分=k, 対象R=len(x), 的中数差=int(x.hit.sum() - sb[k].hit.sum()),
                                  的中率差pt=round(d["d_hit_pt"], 2), 的中率差lo=round(d["d_hit_lo"], 2), 的中率差hi=round(d["d_hit_hi"], 2),
                                  回収率差pt=round(d["d_ret_pt"], 2), 回収率差lo=round(d["d_ret_lo"], 2), 回収率差hi=round(d["d_ret_hi"], 2)))
L = pd.DataFrame(rows); D = pd.DataFrame(diffs)
L.to_csv(P10 + "phase10_eval_layers.csv", index=False, encoding="utf-8-sig")
D.to_csv(P10 + "phase10_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")

# 年別（OOS連結のフォールド）
yr = []
for y in ["Fold2024", "Fold2025", "Fold2026"]:
    base = per("P4_layer_rule", y)
    b = bj[bj.rid.isin(set(base.rid))].merge(base[["rid", "is_age2", "q1"]], on="rid")
    for m, jj in [("H_prev_all3", b)] + [(m, per(m, y)) for m in MODELS]:
        for k in ["2歳のみ", "Q1"]:
            x = subsets(jj)[k]
            r = dict(年=y.replace("Fold", "") + "年", モデル=m, 区分=k); r.update(stats(x))
            if m != "P4_layer_rule":
                d = E.paired_diff_boot(x, subsets(base)[k])
                r.update(回収率差pt=round(d["d_ret_pt"], 2), 回収率差lo=round(d["d_ret_lo"], 2), 回収率差hi=round(d["d_ret_hi"], 2))
            yr.append(r)
pd.DataFrame(yr).to_csv(P10 + "phase10_eval_years.csv", index=False, encoding="utf-8-sig")

# 採用判定
def get(pn, m, k):
    r = L[(L.期間 == pn) & (L.モデル == m) & (L.区分 == k)].iloc[0]
    return r
adopt = {}
for m in ["H9-1", "H9-2", "H9-3"]:
    a_ok = True; det = {}
    for pn in ["OOS連結", "確認期間"]:
        c, p = get(pn, m, "2歳のみ"), get(pn, "P4_layer_rule", "2歳のみ")
        ok = c.的中数 >= p.的中数 and c.参考回収率 > p.参考回収率
        det[pn] = dict(cand=[int(c.的中数), float(c.参考回収率)], p4=[int(p.的中数), float(p.参考回収率)], ok=bool(ok))
        a_ok &= bool(ok)
    cnt = 0
    for pn in ["Split1 テスト2026年", "Split2 テスト2026年後半", "Fold2024", "Fold2025"]:
        c, p = get(pn, m, "2歳のみ"), get(pn, "P4_layer_rule", "2歳のみ")
        ok = c.参考回収率 >= p.参考回収率
        det[pn] = dict(cand=[int(c.的中数), float(c.参考回収率)], p4=[int(p.的中数), float(p.参考回収率)], ok=bool(ok))
        cnt += int(ok)
    c_ok = True
    for pn in PERIODS:
        c, p = get(pn, m, "Q1以外の2歳のみ"), get(pn, "P4_layer_rule", "Q1以外の2歳のみ")
        same = c.的中数 == p.的中数 and c.参考回収率 == p.参考回収率
        for k in ["≥4歳平場", "重賞"]:
            c2, p2 = get(pn, m, k), get(pn, "P4_layer_rule", k)
            same = same and c2.的中数 == p2.的中数 and c2.参考回収率 == p2.参考回収率
        det[pn + "_c"] = bool(same)
        c_ok &= bool(same)
    adopt[m] = dict(a=bool(a_ok), b_count=cnt, b=cnt >= 3, c=bool(c_ok), adopted=bool(a_ok and cnt >= 3 and c_ok), detail=det)
json.dump(adopt, open(P10 + "phase10_adoption.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({m: {k: v for k, v in a.items() if k != "detail"} for m, a in adopt.items()}, ensure_ascii=False))

# レース明細
rr = []
for m in MODELS:
    for sp in TM:
        x = J[(m, sp)][["rid", "date", "layer", "box", "hit", "pay", "zero", "is_age2", "q1"]].copy()
        x["split"] = sp; x["model"] = m; rr.append(x)
pd.concat(rr).to_csv(P10 + "phase10_race_results.csv.gz", index=False, compression="gzip")

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 2000)
main = ["H_prev_all3", "P4_layer_rule", "H9-1", "H9-2", "H9-3"]
print(L[L.モデル.isin(main)].to_string(index=False))
print(D[D.モデル.isin(main)].to_string(index=False))
print(pd.DataFrame(yr).query("モデル in @main").to_string(index=False))
print(L[~L.モデル.isin(main) & L.区分.isin(["2歳のみ", "Q1"])].to_string(index=False))
