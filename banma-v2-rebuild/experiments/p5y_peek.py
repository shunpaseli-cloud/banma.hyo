import pandas as pd, numpy as np, eval_harness as E
import features_phase3 as F3
df = F3.load_phase3_table()
y = df[df.layer=="≤3歳"]
for c in ["prev_finish","prev_finish_ratio","career_mean_fin","career_fs_mean","p25_best_fin","p25_mean_fin","past_form","last5_fs_mean","prev_fs","jockey_change","jockey_upgrade","layer_change","days_since","sled_vs_first","sled_per_age","age"]:
    x=y[c].astype(float); print(c, round(x.mean(),3), round(x.isna().mean(),3), round(np.corrcoef(x.fillna(x.median()), y.y_top3)[0,1],3))
r = E.load_races()
r["tri"] = r.pays_parsed.apply(lambda p: max([v for _,v in p]) if p else np.nan)
print(r.groupby("layer").tri.describe())
print(len(df), df.date.min(), df.date.max())
