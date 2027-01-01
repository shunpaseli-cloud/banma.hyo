"""参考分析: BOXが2頭一致するレースで、本番だけ/M5aだけが入れた3頭目の特徴比較（OOS 2024〜2026年）"""
import pandas as pd, numpy as np
import eval_harness as E
import features as F

races = E.load_races()
h = E.load_benchmark_horses()
bench_box = E.benchmark_box_from_scores(h).rename("box").rename_axis("rid").reset_index()
p1 = pd.read_csv(E.OUT / "phase1_horse_scores.csv.gz")
m = p1[(p1.model == "M5a_CatBoost_top3") & (p1.split.str.startswith("Split3_"))].copy()
m["mrk"] = m.groupby("rid")["score"].rank(ascending=False, method="first")
m5 = E.top3_from_scores(m, "score")
d = bench_box.merge(m5, on="rid", suffixes=("_H", "_M")).merge(races[["rid", "date", "layer"]], on="rid")
d = d[d.date >= "2024-01-01"]
rows = []
for r in d.itertuples():
    a = set(map(int, r.box_H.split("-"))); b = set(map(int, r.box_M.split("-")))
    if len(a & b) != 2:
        continue
    rows.append(dict(rid=r.rid, layer=r.layer, H_only=list(a - b)[0], M_only=list(b - a)[0]))
x = pd.DataFrame(rows)
feat = F.load_horse_table()
cols = [c for c in ["finish", "h_top3", "prev_finish", "opp_diff", "days_since", "prev_bw", "career_starts", "h_n", "sled", "odds", "pop", "ninki"] if c in feat.columns]
print("cols used", cols)
ff = feat[["rid", "umaban"] + cols]
ho = x.merge(ff, left_on=["rid", "H_only"], right_on=["rid", "umaban"])
mo = x.merge(ff, left_on=["rid", "M_only"], right_on=["rid", "umaban"])
mr = m[["rid", "umaban", "mrk"]]
ho = ho.merge(mr, on=["rid", "umaban"]); mo = mo.merge(mr, on=["rid", "umaban"])
for L in ["合計", "≤3歳", "≥4歳平場"]:
    H = ho if L == "合計" else ho[ho.layer == L]
    M = mo if L == "合計" else mo[mo.layer == L]
    print("==", L, "n", len(H))
    for name, g in [("本番のみ3頭目", H), ("M5aのみ3頭目", M)]:
        placed = (g.finish <= 3).mean() * 100
        s = f"  {name}: 3着内率 {placed:.1f}% | M5a順位平均 {g.mrk.mean():.2f} | M5a 4位だった割合 {(g.mrk==4).mean()*100:.1f}%"
        for c in cols:
            if c != "finish":
                s += f" | {c} {g[c].mean():.2f}"
        print(s)
