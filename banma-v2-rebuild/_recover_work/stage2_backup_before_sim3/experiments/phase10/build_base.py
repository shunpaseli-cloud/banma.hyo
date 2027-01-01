"""Phase 10: 特徴テーブルと P4（選別期間を含む）の準備、Q1 しきい値
出力（新規）: experiments/phase10/base_table.pkl, q1_thresholds.json
"""
import sys, json, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import numpy as np, pandas as pd
import features_phase3 as F3, features_phase5_at as FAT
P10 = "/home/workdir/banma-v2-rebuild/experiments/phase10/"
EX = "/home/workdir/banma-v2-rebuild/experiments/"

df = FAT.add_at_features(F3.load_phase3_table())
df["age2race"] = df.groupby("rid").age.transform("max") <= 2
df = df[["rid", "date", "layer", "umaban", "age", "age2race", "career_starts", "prev_bw", "at_time", "at_has"]].copy()

def rules(scores):
    w = scores.copy()
    w["rp"] = w.groupby(["split", "model", "rid"])["score"].rank(pct=True)
    wide = w.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
    wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
    wide["P4_basebag+P3rank"] = (wide["NP_P2_base_bag"] + wide["NP_P3_rank_bag"]) / 2
    return wide

nop = pd.read_csv(EX + "outputs/phase4_nop_scores.csv.gz")
wide = rules(nop)
ch = json.loads(open(EX + "frozen_candidate/phase4_layer_rule_choices.json").read())
RULE = {"Split1_sel2025": "Split1", "Split1_test2026": "Split1", "Split2_sel2026H1": "Split2", "Split2_test2026H2": "Split2",
        "Split3_Fold2024_innerSel2023H2": "Split3_Fold2024", "Split3_Fold2024": "Split3_Fold2024",
        "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
# 注意: Fold2025 の選別期間は Split3_Fold2024 のテスト予測、Fold2026 の選別期間は Split3_Fold2025 のテスト予測。
# 層別ルールの選択は各 rule_split の選別期間で行われる。ここでは split ごとに、その split を予測した学習で作った
# スコアに、その予測を使う rule の層選択を当てる必要がある。
# P4 のテスト split は rule_split == split 名。選別 split は、それを選別期間として使う rule の選択を当てる。
USE = {  # (rule_split, split)
    ("Split1", "Split1_sel2025"), ("Split1", "Split1_test2026"),
    ("Split2", "Split2_sel2026H1"), ("Split2", "Split2_test2026H2"),
    ("Split3_Fold2024", "Split3_Fold2024_innerSel2023H2"), ("Split3_Fold2024", "Split3_Fold2024"),
    ("Split3_Fold2025", "Split3_Fold2024"), ("Split3_Fold2025", "Split3_Fold2025"),
    ("Split3_Fold2026", "Split3_Fold2025"), ("Split3_Fold2026", "Split3_Fold2026"),
}
rows = []
for rs, sp in sorted(USE):
    g = wide[wide.split == sp]
    choice = {L: ch[rs]["layers"][L]["chosen"] for L in ch[rs]["layers"]}
    o = g[["split", "rid", "date", "layer", "umaban"]].copy()
    o["score"] = [r[choice[r.layer]] for _, r in g.iterrows()]
    o["rule_split"] = rs
    rows.append(o)
P4 = pd.concat(rows, ignore_index=True)
saved = pd.read_csv(EX + "frozen_candidate/phase4_scores.csv.gz")
saved = saved[saved.model == "P4_layer_rule"]
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024",
      "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
c = saved.merge(P4, on=["rid", "umaban", "split"], suffixes=("_s", "_r"))
c = c[c.rule_split == c.split.map(TM)]
print("P4 再構成 vs 保存 一致率", float(np.isclose(c.score_s, c.score_r).mean()), len(c), len(saved))
# 上位3頭の一致
def top3(g, col):
    d = g.sort_values(["rid", col, "umaban"], ascending=[True, False, True]).groupby("rid").head(3)
    return d.groupby("rid").umaban.apply(lambda s: tuple(sorted(s)))
a = top3(c, "score_s"); b = top3(c, "score_r")
print("上位3頭一致", float((a == b).mean()), len(a))

T = P4.merge(df.drop(columns=["date", "layer"]), on=["rid", "umaban"], how="left")
T.to_pickle(P10 + "base_table.pkl")

# Q1 しきい値（選別期間の2歳のみ）
SELPER = {"Split1": ("Split1", "Split1_sel2025"), "Split2": ("Split2", "Split2_sel2026H1"),
          "Split3_Fold2024": ("Split3_Fold2024", "Split3_Fold2024_innerSel2023H2"),
          "Split3_Fold2025": ("Split3_Fold2025", "Split3_Fold2024"),
          "Split3_Fold2026": ("Split3_Fold2026", "Split3_Fold2025")}
thr = {}
for k, (rs, sp) in SELPER.items():
    g = T[(T.rule_split == rs) & (T.split == sp) & (T.layer == "≤3歳") & T.age2race]
    ms = g.groupby("rid").career_starts.mean()
    thr[k] = {"sel_split": sp, "n_age2": int(len(ms)), "threshold": float(np.quantile(ms, 0.25)),
              "n_q1": int((ms <= np.quantile(ms, 0.25)).sum()), "date_min": g.date.min(), "date_max": g.date.max()}
    print(k, thr[k])
json.dump(thr, open(P10 + "q1_thresholds.json", "w"), ensure_ascii=False, indent=1)
print(df[["career_starts", "prev_bw", "at_time"]].isna().mean().round(4).to_dict())
