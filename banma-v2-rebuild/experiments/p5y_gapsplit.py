"""≤3歳 OOS: P4 と本番の回収率差がどこに集中するか（レース単位の分解）"""
import pandas as pd, numpy as np, eval_harness as E
import warnings; warnings.filterwarnings("ignore")
import features_phase3 as F3
df = F3.load_phase3_table()
races = E.load_races()
bench = pd.read_csv("outputs/benchmark_H_prev_all3_race_results.csv")
p = pd.read_csv("outputs/phase5y_rule_scores.csv.gz"); p = p[(p.model == "P4_layer_rule") & p.split.str.startswith("Split3_")]
j = E.judge(races, E.top3_from_scores(p, "score"))
j = j[j.layer == "≤3歳"][["rid", "date", "hit", "pay"]].merge(bench[["rid", "hit", "pay"]], on="rid", suffixes=("", "_b"))
rf = df.groupby("rid").agg(max_age=("age", "max"), min_age=("age", "min"), mean_starts=("career_starts", "mean"), n=("n_runners", "first"),
                           month=("month", "first"), race_no=("race_no", "first"), nohist=("no_prev", "mean"), sled=("race_mean_sled", "first")).reset_index()
j = j.merge(rf, on="rid")
j["age_grp"] = np.where(j.max_age <= 2, "2歳のみ", np.where(j.min_age >= 3, "3歳のみ", "混合"))
j["starts_q"] = pd.qcut(j.mean_starts, 4, labels=["出走少", "やや少", "やや多", "出走多"])
j["season"] = pd.cut(j.month, [0, 3, 6, 9, 12], labels=["1-3月", "4-6月", "7-9月", "10-12月"])
j["year"] = j.date.str[:4]
def show(col):
    g = j.groupby(col).apply(lambda x: pd.Series({"R": len(x), "P4的中": int(x.hit.sum()), "本番的中": int(x.hit_b.sum()),
        "P4回収": round(x.pay.sum() / len(x) / 6, 1), "本番回収": round(x.pay_b.sum() / len(x) / 6, 1)}))
    print(g.to_string()); print()
for c in ["age_grp", "starts_q", "season", "year"]:
    show(c)

# 2歳のみレース: 高配当依存の確認
k = j[j.age_grp == "2歳のみ"]
for nm, h_, p_ in [("P4", "hit", "pay"), ("本番", "hit_b", "pay_b")]:
    pays = np.sort(k[p_].values[k[h_].values == 1])[::-1]
    print(nm, "2歳のみ 的中", len(pays), "回収", round(pays.sum()/len(k)/6,1), "上位3除く", round(pays[3:].sum()/len(k)/6,1), "中央値", int(np.median(pays)), "上位5", pays[:5].astype(int).tolist())
# 2歳のみレースで本番のみ/P4のみの馬の特徴
h = pd.read_csv(E.F_HSCORE)[["rid", "umaban", "score"]].rename(columns={"score": "bs"})
q = p[p.rid.isin(k.rid)].merge(h, on=["rid", "umaban"])
q["p4rk"] = q.sort_values(["rid", "score", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
q["bkrk"] = q.sort_values(["rid", "bs", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
d = q.merge(df, on=["rid", "umaban"], suffixes=("", "_f"))
A = d[(d.bkrk <= 3) & (d.p4rk > 3)]; B = d[(d.p4rk <= 3) & (d.bkrk > 3)]
print("本番のみ", len(A), round(A.y_top3.mean(), 3), "P4のみ", len(B), round(B.y_top3.mean(), 3))
cols = ["career_starts", "no_prev", "prev_finish", "prev_fs", "career_fs_mean", "win_rate_10", "j_top3_sh", "prev_bw", "prev_bw_rel", "prev_bw_change", "sled", "rel_sled_calc",
        "sled_diff", "sled_per_bw", "sled_vs_first", "opp_diff", "opp_strength", "days_since", "jockey_change", "umaban", "sex_male", "h_sled_mean_prior", "abs_top3_sh"]
rows = []
for c in cols:
    a, b = A[c].astype(float), B[c].astype(float); sd = d[c].astype(float).std()
    rows.append((c, round(a.mean(), 3), round(b.mean(), 3), round((a.mean() - b.mean()) / sd, 3), round(a.isna().mean(), 2)))
print(pd.DataFrame(rows, columns=["特徴", "本番のみ", "P4のみ", "標準化差", "本番のみ欠損率"]).sort_values("標準化差", key=abs, ascending=False).to_string(index=False))
