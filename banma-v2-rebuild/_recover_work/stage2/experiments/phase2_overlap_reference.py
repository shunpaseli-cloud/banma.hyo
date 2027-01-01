"""参考分析（比較のみ）: 本番BOXとM5a BOXの重なり頭数ごとの成績、3頭目の入れ替え余地"""
import pandas as pd, numpy as np
import eval_harness as E

races = E.load_races()
h = E.load_benchmark_horses()
bench_box = E.benchmark_box_from_scores(h)
p1 = pd.read_csv(E.OUT / "phase1_horse_scores.csv.gz")
m = p1[(p1.model == "M5a_CatBoost_top3") & (p1.split.str.startswith("Split3_"))]
m5 = E.top3_from_scores(m, "score")
jb = E.judge(races, bench_box.rename("box").rename_axis("rid").reset_index())
jm = E.judge(races, m5)
d = jb[["rid", "date", "layer", "box", "hit", "pay", "zero", "top3_parsed", "deadheat"]].merge(
    jm[["rid", "box", "hit", "pay", "zero"]], on="rid", suffixes=("_H", "_M"))
d["ov"] = [len(set(a.split("-")) & set(b.split("-"))) for a, b in zip(d.box_H, d.box_M)]
d = d[(d.date >= "2024-01-01")]
for L in ["合計"] + E.LAYERS:
    g = d if L == "合計" else d[d.layer == L]
    print("==", L, len(g))
    for ov, gg in g.groupby("ov"):
        print(f"  overlap {ov}: R {len(gg)} | H hit {gg.hit_H.sum()} ({gg.hit_H.mean()*100:.2f}%) ret {gg.pay_H.sum()/(len(gg)*600)*100:.1f}% zero {gg.zero_H.sum()} | M hit {gg.hit_M.sum()} ({gg.hit_M.mean()*100:.2f}%) ret {gg.pay_M.sum()/(len(gg)*600)*100:.1f}% zero {gg.zero_M.sum()}")

# オラクル: レースごとに本番とM5aのうち的中した方（両方なら高い方）を選んだ場合の上限（参考）
best_hit = ((d.hit_H == 1) | (d.hit_M == 1))
best_pay = np.maximum(d.pay_H, d.pay_M)
print("oracle union OOS: hits", int(best_hit.sum()), f"{best_hit.mean()*100:.2f}%", f"ret {best_pay.sum()/(len(d)*600)*100:.1f}%")
