"""Phase 3: ≤3歳 の入れ替わり馬の順位別比較（発走前特徴）
各レースで 本番のみ馬 と P2のみ馬 を対応させ、Phase 2 最良モデル順位ごとに比較する。
"""
import numpy as np
import pandas as pd
import eval_harness as E
import features_phase3 as F3

OUT = E.OUT
x = pd.read_csv(OUT / "phase3_box_diff_horses.csv")
races = E.load_races()
feat = F3.load_phase3_table()
cols = ["prev_finish", "h_top3_sh", "opp_diff", "h2h_beat", "h2h_n", "sled_per_bw", "sled_vs_first", "career_starts",
        "days_since", "j_top3_sh", "sled_diff", "prev_bw", "age", "prev_dnf", "jockey_change", "form_slope", "last5_fs_mean"]
cols = [c for c in cols if c in feat.columns]
f = feat[["rid", "umaban"] + [c for c in cols if c not in x.columns]]
x = x.merge(f, on=["rid", "umaban"], how="left")
g = pd.read_csv(OUT / "phase2_gate_bag_scores.csv.gz")
g = g[(g.model == "P2_gate_bag_rankblend") & g.split.str.startswith("Split3_Fold")].copy()
g = g.sort_values(["rid", "score", "umaban"], ascending=[True, False, True])
g["rk"] = g.groupby("rid").cumcount() + 1

d = races[["rid", "date", "layer"]]
x = x.merge(d, on="rid", suffixes=("", "_r"))
x = x[x.date >= "2024-01-01"]

for L in ["≤3歳", "≥4歳平場"]:
    xl = x[x.layer == L]
    # 本番のみ的中レース: 本番のみ馬（P2順位4位以下） vs 同じレースでP2が入れて本番が外した馬（P2順位1〜3位）
    for cat_name, cond_side in [("本番のみ的中", ("本番のみ馬", "P2のみ馬")), ("P2のみ的中", ("P2のみ馬", "本番のみ馬"))]:
        # identify races by hits
        pass
    # use hit flags stored
    a = xl[(xl.H_hit == 1) & (xl.P_hit == 0)]
    print("=====", L, "本番のみ的中レース")
    ho = a[a.side == "本番のみ馬"]
    po = a[a.side == "P2のみ馬"]
    print("本番のみ馬 n", len(ho), " P2のみ馬（P2が入れて本番が外した）n", len(po))
    print("P2のみ馬のP2順位分布", po.rk.value_counts().sort_index().to_dict())
    for rk in [4, 5, 6, 7, 8, 9, 10]:
        s = ho[ho.rk == rk] if rk < 10 else ho[ho.rk >= 10]
        if len(s) == 0:
            continue
        # 同レースの P2のみ馬
        m = po[po.rid.isin(s.rid)]
        line = f"P2 {rk}位{'以下' if rk==10 else ''}: 本番のみ馬 {len(s)}頭"
        for c in cols:
            line += f" | {c} {s[c].mean():.3f}/{m[c].mean():.3f}"
        print(line)
    line = "全体: "
    for c in cols:
        line += f" | {c} {ho[c].mean():.3f}/{po[c].mean():.3f}"
    print(line)
    # 参考: 同じ順位帯の全 ≤3歳 出走馬の平均
    gl = g.merge(feat[["rid", "umaban"] + cols], on=["rid", "umaban"], how="left").merge(d, on="rid")
    gl = gl[(gl.layer == L) & (gl.date >= "2024-01-01")]
    for rk in [3, 4, 5, 6]:
        s = gl[gl.rk == rk]
        print(f"参考 全{L} P2 {rk}位の平均: " + " | ".join(f"{c} {s[c].mean():.3f}" for c in cols))
