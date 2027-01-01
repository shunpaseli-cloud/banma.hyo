"""≤3歳 OOS: 本番だけが選んだ馬 vs P4だけが選んだ馬の発走前特徴の比較（分析のみ。本番スコアは特徴量に使わない）"""
import pandas as pd, numpy as np, eval_harness as E
import warnings; warnings.filterwarnings("ignore")
import features_phase3 as F3, features_phase5_young as F5
df = F5.add_bs_features(F3.load_phase3_table())
races = E.load_races()
h = pd.read_csv(E.F_HSCORE)[["rid", "umaban", "score"]].rename(columns={"score": "bs"})
p = pd.read_csv("outputs/phase5y_rule_scores.csv.gz"); p = p[(p.model == "P4_layer_rule") & p.split.str.startswith("Split3_") & (p.layer == "≤3歳")]
p = p.merge(h, on=["rid", "umaban"])
p["p4rk"] = p.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
p["bkrk"] = p.sort_values(["rid", "bs", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
d = p.merge(df, on=["rid", "umaban"], suffixes=("", "_f"))
A = d[(d.bkrk <= 3) & (d.p4rk > 3)]; B = d[(d.p4rk <= 3) & (d.bkrk > 3)]
print("本番のみ", len(A), "top3率", round(A.y_top3.mean(), 3), "| P4のみ", len(B), "top3率", round(B.y_top3.mean(), 3))
cols = ["age", "sled", "rel_sled_calc", "sled_diff", "prev_finish", "prev_fs", "career_fs_mean", "last5_fs_mean", "career_starts", "career_top3",
        "h_top3_sh", "win_rate_10", "days_since", "jockey_change", "j_top3_sh", "j_win_sh", "prev_bw", "prev_bw_change", "opp_diff", "opp_strength",
        "umaban", "n_runners", "layer_change", "abs_top3_sh", "rel_top3_sh", "sled_vs_first", "sled_per_bw", "bs_form_minus_prev", "race_no", "month"]
rows = []
for c in cols:
    a, b = A[c].astype(float), B[c].astype(float)
    sd = d[c].astype(float).std()
    rows.append((c, round(a.mean(), 3), round(b.mean(), 3), round((a.mean() - b.mean()) / sd, 3)))
out = pd.DataFrame(rows, columns=["特徴", "本番のみ平均", "P4のみ平均", "標準化差"]).sort_values("標準化差", key=abs, ascending=False)
print(out.to_string(index=False))
out.to_csv("outputs/phase5y_diffpicks.csv", index=False)
