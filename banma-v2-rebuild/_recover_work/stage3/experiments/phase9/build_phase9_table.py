"""Phase 9: 2歳のみレース分析用テーブル作成（分析のみ・モデル学習なし）"""
import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import pandas as pd, numpy as np, eval_harness as E
import features_phase3 as F3, features_phase5_at as FAT
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
df = FAT.add_at_features(F3.load_phase3_table())
ped = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/phase7/pedigree_features_rows.csv.gz")
df = df.merge(ped.drop(columns=["date", "horse"]), on=["rid", "umaban"], how="left")
# 本番スコア
h = pd.read_csv(E.F_HSCORE)[["rid", "umaban", "score", "mem"]].rename(columns={"score": "bs"})
df = df.merge(h, on=["rid", "umaban"], how="left")
# P4 スコア（OOS連結 = Split3 の3フォールド）
p = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/phase4_scores.csv.gz")
p = p[(p.model == "P4_layer_rule") & p.split.str.startswith("Split3_")][["rid", "umaban", "score", "split"]].rename(columns={"score": "p4"})
print("p4 dup", p.duplicated(["rid", "umaban"]).sum(), p.split.value_counts().to_dict())
df = df.merge(p, on=["rid", "umaban"], how="left")
df["age2race"] = df.groupby("rid").age.transform("max") <= 2
df.to_pickle(OUT + "phase9_horse_table.pkl")
print(df.shape)
