import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import pandas as pd, numpy as np, eval_harness as E
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
df = pd.read_pickle(OUT + "phase9_horse_table.pkl")
races = E.load_races()
oos = df[df.p4.notna()].copy()
oos["p4rk"] = oos.sort_values(["rid", "p4", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
oos["bkrk"] = oos.sort_values(["rid", "bs", "umaban"], ascending=[True, False, True]).groupby("rid").cumcount() + 1
jp = E.judge(races, E.top3_from_scores(oos, "p4"))
b = pd.read_csv("outputs/benchmark_H_prev_all3_race_results.csv")[["rid", "box", "hit", "pay", "zero"]].rename(columns={"box": "bbox", "hit": "bhit", "pay": "bpay", "zero": "bzero"})
# 本番BOX再構成との一致確認
rec = E.benchmark_box_from_scores(pd.read_csv(E.F_HSCORE)).rename("brecon").rename_axis("rid").reset_index()
b = b.merge(rec, on="rid")
print("bench saved vs recon agree", (b.bbox == b.brecon).mean())
R = jp[["rid", "date", "layer", "box", "hit", "pay", "zero", "k_placed"]].rename(columns={"box": "pbox", "hit": "phit", "pay": "ppay", "zero": "pzero", "k_placed": "pk"})
R = R.merge(b, on="rid")
meta = oos.groupby("rid").agg(age2race=("age2race", "first"), n_runners=("umaban", "size"), month=("month", "first"),
    mean_starts=("career_starts", "mean"), n_debut=("career_starts", lambda s: (s == 0).sum()), mem_any=("mem", "sum")).reset_index()
R = R.merge(meta, on="rid")
R["year"] = R.date.str[:4]
R.to_pickle(OUT + "phase9_race_table.pkl")
oos.to_pickle(OUT + "phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race]
for nm, x in [("OOS", a2), ("確認", a2[(a2.date >= "2025-01-01") & (a2.date <= "2026-11-07")])]:
    print(nm, len(x), "P4", x.phit.sum(), round(x.ppay.sum()/len(x)/6, 2), "本番", x.bhit.sum(), round(x.bpay.sum()/len(x)/6, 2), "mem", x.mem_any.sum())
print(a2.groupby("year").size())
