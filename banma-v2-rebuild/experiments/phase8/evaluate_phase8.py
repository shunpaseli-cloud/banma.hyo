"""Phase 8: 層別の組み合わせ（H1〜H3）を全カットで本番 H_prev_all3 と比較する。
出力（新規）: experiments/phase8/phase8_eval_layers.csv, phase8_eval_diff_vs_prod.csv, phase8_race_boxes.csv.gz, phase8_checks.json
"""
import warnings
warnings.filterwarnings("ignore")
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

P8 = Path("/home/workdir/banma-v2-rebuild/experiments/phase8")
P8.mkdir(exist_ok=True)
for f in ["phase8_eval_layers.csv", "phase8_eval_diff_vs_prod.csv", "phase8_race_boxes.csv.gz", "phase8_checks.json"]:
    assert not (P8 / f).exists(), f

races = E.load_races()
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
S = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/phase4_scores.csv.gz")

SPLITS = ["Split1_test2026", "Split2_test2026H2", "Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]
checks = {}

def model_boxes(split, model):
    g = S[(S.split == split) & (S.model == model)]
    return E.top3_from_scores(g, "score")

def build(split):
    meta = S[S.split == split].drop_duplicates("rid")[["rid", "date", "layer"]]
    b = meta.merge(bench[["rid", "box", "layer"]], on="rid", suffixes=("", "_b"))
    assert (b.layer == b.layer_b).all()
    base = b[["rid", "box"]].rename(columns={"box": "prod"})
    for m in ["NP_blend", "P4_layer_rule", "P4_basebag+P3rank"]:
        base = base.merge(model_boxes(split, m).rename(columns={"box": m}), on="rid")
    L = meta.set_index("rid").layer.reindex(base.rid).values
    base["layer"] = L
    ge4 = L == "≥4歳平場"; gr = L == "重賞"
    base["H1"] = np.where(ge4, base["NP_blend"], np.where(gr, base["P4_basebag+P3rank"], base["prod"]))
    base["H2"] = np.where(ge4, base["P4_layer_rule"], np.where(gr, base["P4_basebag+P3rank"], base["prod"]))
    base["H3"] = np.where(gr, base["P4_basebag+P3rank"], base["prod"])
    base["split"] = split
    return base

B = {s: build(s) for s in SPLITS}
allb = pd.concat(B.values(), ignore_index=True)
allb.to_csv(P8 / "phase8_race_boxes.csv.gz", index=False)

def judged(split, col):
    return E.judge(races, B[split][["rid", col]].rename(columns={col: "box"}))

CANDS = ["H1", "H2", "H3", "NP_blend", "P4_layer_rule", "P4_basebag+P3rank"]
J = {(c, s): judged(s, c) for c in ["prod"] + CANDS for s in SPLITS}

# 本番の判定が保存結果と一致するか
for s in SPLITS:
    m = J[("prod", s)].merge(bench[["rid", "hit", "pay", "zero"]], on="rid", suffixes=("", "_b"))
    checks[f"prod_match_{s}"] = bool((m.hit == m.hit_b).all() and np.isclose(m.pay, m.pay_b).all() and (m.zero == m.zero_b).all())

def oos(c):
    return pd.concat([J[(c, s)] for s in ["Split3_Fold2024", "Split3_Fold2025", "Split3_Fold2026"]], ignore_index=True)

PERIODS = {
    "Split1 テスト2026年": lambda c: J[(c, "Split1_test2026")],
    "Split2 テスト2026年後半": lambda c: J[(c, "Split2_test2026H2")],
    "Fold2024": lambda c: J[(c, "Split3_Fold2024")],
    "Fold2025": lambda c: J[(c, "Split3_Fold2025")],
    "Fold2026": lambda c: J[(c, "Split3_Fold2026")],
    "OOS連結": oos,
    "確認期間": lambda c: E.period_slice(oos(c), "2025-01-01", "2026-11-07"),
    "2024年": lambda c: J[(c, "Split3_Fold2024")],
    "2025年": lambda c: J[(c, "Split3_Fold2025")],
    "2026年": lambda c: J[(c, "Split3_Fold2026")],
}
layers, diffs = [], []
for pname, fn in PERIODS.items():
    prod = fn("prod")
    for c in ["prod"] + CANDS:
        jj = fn(c)
        assert set(jj.rid) == set(prod.rid)
        t = E.summarize(jj, by_layer=True, boot=True)
        t.insert(0, "モデル", "H_prev_all3" if c == "prod" else c); t.insert(1, "期間", pname)
        layers.append(t)
        if c != "prod":
            for L in ["合計"] + E.LAYERS:
                a = jj if L == "合計" else jj[jj.layer == L]
                b = prod if L == "合計" else prod[prod.layer == L]
                d = E.paired_diff_boot(a, b)
                diffs.append(dict(モデル=c, 期間=pname, 層=L, 対象R=len(a),
                                  的中数=int(a.hit.sum()), 本番的中数=int(b.hit.sum()), 的中数差=int(a.hit.sum() - b.hit.sum()),
                                  的中率差pt=d["d_hit_pt"], 的中率差lo=d["d_hit_lo"], 的中率差hi=d["d_hit_hi"],
                                  回収率=float(a.pay.sum() / (len(a) * 600) * 100), 本番回収率=float(b.pay.sum() / (len(b) * 600) * 100),
                                  回収率差pt=d["d_ret_pt"], 回収率差lo=d["d_ret_lo"], 回収率差hi=d["d_ret_hi"]))
Lr = pd.concat(layers, ignore_index=True)
Dr = pd.DataFrame(diffs)
Lr.to_csv(P8 / "phase8_eval_layers.csv", index=False, encoding="utf-8-sig")
Dr.to_csv(P8 / "phase8_eval_diff_vs_prod.csv", index=False, encoding="utf-8-sig")
(P8 / "phase8_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2))
print(json.dumps(checks))
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 900); pd.set_option("display.max_columns", 30)
tot = Lr[Lr.層 == "合計"][["期間", "モデル", "対象R", "的中数", "的中率%", "参考回収率%", "0頭絡み"]]
print(tot.round(2).to_string())
print(Dr[Dr.層 == "合計"].round(2).to_string())
