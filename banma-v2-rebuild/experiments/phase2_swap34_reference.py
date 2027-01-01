"""参考: M5a の3位と4位を入れ替えた場合の成績（上限確認ではなく構造確認）"""
import pandas as pd, numpy as np
import eval_harness as E
races = E.load_races()
p1 = pd.read_csv(E.OUT / "phase1_horse_scores.csv.gz")
m = p1[(p1.model == "M5a_CatBoost_top3") & (p1.split.str.startswith("Split3_"))].copy()
m = m.sort_values(["rid", "score", "umaban"], ascending=[True, False, True])
m["rk"] = m.groupby("rid").cumcount() + 1
def box_with(swap):
    out = []
    for rid, g in m.groupby("rid"):
        r = dict(zip(g.rk, g.umaban))
        if swap and 4 in r:
            top = [r[1], r[2], r[4]]
        else:
            top = [r[1], r[2], r[3]]
        out.append((rid, "-".join(map(str, sorted(int(x) for x in top)))))
    return pd.DataFrame(out, columns=["rid", "box"])
for swap in [False, True]:
    j = E.judge(races, box_with(swap))
    j = j[j.date >= "2024-01-01"]
    for L in ["合計"] + E.LAYERS:
        g = j if L == "合計" else j[j.layer == L]
        print("swap" if swap else "base", L, len(g), int(g.hit.sum()), f"{g.hit.mean()*100:.2f}", f"{g.pay.sum()/(len(g)*600)*100:.1f}", int(g.zero.sum()))
