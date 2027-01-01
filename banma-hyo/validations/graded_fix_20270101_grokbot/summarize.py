#!/usr/bin/env python3
import pandas as pd, numpy as np, json, glob
O="/home/workdir/banma-hyo/validations/graded_fix_20270101_grokbot/"
V="/home/workdir/banma-hyo/validations/"
R=pd.read_csv(O+"variant_metrics.csv"); B=pd.read_csv(O+"bootstrap_meeting_day.csv")
B["variant"]=B.variant.str.replace("固定|","",regex=False)
R=R.merge(B[["variant","d_roi","d_roi_lo","d_roi_hi","p_le0"]].drop_duplicates("variant"),on="variant",how="left")
base={2024:79.03,2025:87.10,2026:123.57}
R["years_better"]=sum((R[f"all_roi_{y}"]>base[y]).astype(int) for y in base)
R["years_g_better"]=sum((R[f"g_roi_{y}"]>{2024:20.56,2025:50.06,2026:9.07}[y]).astype(int) for y in base)
R.to_csv(O+"variant_metrics_with_stability.csv",index=False)
sal=R[R.all_roi>96.59].sort_values("all_roi",ascending=False)
sal.to_csv(O+"salvage_candidates.csv",index=False)
cols=["variant","all_hits","all_roi","all_zero","all_roi_ex_top3","g_hits","g_roi","g_roi_ex_top3","all_roi_2024","all_roi_2025","all_roi_2026","years_better","d_roi_lo","d_roi_hi"]
print(sal[cols].to_string(index=False))
# 払戻の性質
race=pd.read_csv(V+"missed_horse_profile_20270101/race_dataset.csv")
race["tri"]=race.pays.map(lambda s:max([p for c,p in json.loads(s)] or [np.nan]))
f=race[race.half>="2024前半"]
print(f.groupby("layer").tri.describe()[["count","25%","50%","75%","mean"]].round(0).to_string())
h=f[(f.hit==1)].groupby("layer").pay.agg(["count","mean","median"]); print(h.round(0).to_string())
e=pd.read_csv(O+"race_level/fixed__4頭BOX.csv"); e=e.merge(race[["rid","half"]],on="rid"); e=e[e.half>="2024前半"]
print(e[e.hit==1].sort_values("pay",ascending=False)[["rid","pay","horses"]].head(8).to_string(index=False), e[e.hit==1].pay.sum())
EOF=1
