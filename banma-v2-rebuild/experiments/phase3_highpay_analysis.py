"""Phase 3: 高配当構造の分析
本番だけが的中した ≤3歳 レースで、本番BOXに入り Phase 2 最良のBOXに入らなかった馬（本番のみ馬）が、
Phase 2 最良モデルの何位にいたかを順位ごとに集計し、発走前特徴を比較する。
Phase 2 最良のスコアは phase2_gate_bag_scores.csv.gz の Split3_* から作る。
"""
import numpy as np
import pandas as pd
import eval_harness as E
import features_phase3 as F3

OUT = E.OUT
races = E.load_races()
h = E.load_benchmark_horses()
bench_box = E.benchmark_box_from_scores(h).rename("box").rename_axis("rid").reset_index()
g = pd.read_csv(OUT / "phase2_gate_bag_scores.csv.gz")
g = g[g.model == "P2_gate_bag_rankblend"]
g = g[g.split.str.startswith("Split3_Fold")].copy()
g["rk"] = g.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
p2box = E.top3_from_scores(g, "score")
jb = E.judge(races, bench_box)
jp = E.judge(races, p2box)
d = jb[["rid", "date", "layer", "box", "hit", "pay"]].merge(jp[["rid", "box", "hit", "pay"]], on="rid", suffixes=("_H", "_P"))
d = d[d.date >= "2024-01-01"]

feat = F3.load_phase3_table()
cols = ["finish", "age", "career_starts", "prev_finish", "prev_bad", "prev_dnf", "days_since", "opp_diff", "sled", "sled_diff",
        "prev_bw", "h_top3_sh", "j_top3_sh", "h2h_beat", "h2h_n", "sled_per_bw", "sled_vs_first", "no_prev", "jockey_change"]
cols = [c for c in cols if c in feat.columns]
ff = feat[["rid", "umaban"] + cols]

rows = []
for r in d.itertuples():
    a = set(map(int, r.box_H.split("-")))
    b = set(map(int, r.box_P.split("-")))
    for u in a - b:
        rows.append(dict(rid=r.rid, layer=r.layer, umaban=u, side="本番のみ馬", H_hit=r.hit_H, P_hit=r.hit_P, H_pay=r.pay_H, P_pay=r.pay_P))
    for u in b - a:
        rows.append(dict(rid=r.rid, layer=r.layer, umaban=u, side="P2のみ馬", H_hit=r.hit_H, P_hit=r.hit_P, H_pay=r.pay_H, P_pay=r.pay_P))
x = pd.DataFrame(rows).merge(g[["rid", "umaban", "rk"]], on=["rid", "umaban"]).merge(ff, on=["rid", "umaban"], how="left")
x["placed"] = (x.finish <= 3).astype(float).where(x.finish.notna(), 0.0)
x["rank_c"] = x.rk.clip(upper=11)
x.to_csv(OUT / "phase3_box_diff_horses.csv", index=False)

# レース区分
d["cat"] = np.select([(d.hit_H == 1) & (d.hit_P == 1), (d.hit_H == 1) & (d.hit_P == 0), (d.hit_H == 0) & (d.hit_P == 1)],
                     ["両方的中", "本番のみ的中", "P2のみ的中"], "両方外れ")
print("== レース区分（OOS連結）")
for L in ["≤3歳", "≥4歳平場", "重賞", "合計"]:
    gg = d if L == "合計" else d[d.layer == L]
    for c, gc in gg.groupby("cat"):
        pay = gc.pay_H if c != "P2のみ的中" else gc.pay_P
        print(L, c, len(gc), "平均払戻", round(float(pay[pay > 0].mean()), 0) if (pay > 0).any() else "-", "払戻合計", int(pay.sum()))

for L in ["≤3歳", "≥4歳平場"]:
    for cat in ["本番のみ的中", "P2のみ的中", "両方外れ"]:
        rids = set(d[(d.layer == L) & (d.cat == cat)].rid)
        side = "本番のみ馬" if cat != "P2のみ的中" else "P2のみ馬"
        xx = x[(x.rid.isin(rids)) & (x.side == side)]
        print(f"== {L} / {cat} / {side}: 頭数 {len(xx)}, 3着内 {int(xx.placed.sum())}")
        t = xx.groupby("rank_c").agg(頭数=("umaban", "size"), 三着内=("placed", "sum"), 三着内率=("placed", "mean"),
                                     prev_finish=("prev_finish", "mean"), h_top3_sh=("h_top3_sh", "mean"),
                                     opp_diff=("opp_diff", "mean"), h2h_beat=("h2h_beat", "mean"), sled_per_bw=("sled_per_bw", "mean"),
                                     career_starts=("career_starts", "mean"), days_since=("days_since", "mean"),
                                     j_top3_sh=("j_top3_sh", "mean"), sled_diff=("sled_diff", "mean"), no_prev=("no_prev", "mean"))
        t["三着内率"] = (t["三着内率"] * 100).round(1)
        print(t.round(3).to_string())

# 本番のみ的中 ≤3歳 レースで、本番のみ馬が3着以内だった割合（その馬が当たりに必要だったか）
rids = set(d[(d.layer == "≤3歳") & (d.cat == "本番のみ的中")].rid)
xx = x[(x.rid.isin(rids)) & (x.side == "本番のみ馬")]
print("≤3歳 本番のみ的中: 本番のみ馬の3着内率", round(xx.placed.mean() * 100, 1), "頭数", len(xx))
