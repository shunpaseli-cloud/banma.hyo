import pandas as pd, numpy as np, eval_harness as E
import warnings; warnings.filterwarnings("ignore")
h = pd.read_csv(E.F_HSCORE)
print(h.columns.tolist())
races = E.load_races()
y = h[h.layer=="≤3歳"]
print("mem share rows", y.mem.astype(bool).mean(), "races with mem", y.groupby("rid").mem.apply(lambda s: s.astype(bool).any()).mean())
# benchmark box composition vs our P4 in OOS ≤3歳
p = pd.read_csv("outputs/phase5y_rule_scores.csv.gz"); p = p[(p.model=="P4_layer_rule") & p.split.str.startswith("Split3_")]
p = p[p.layer=="≤3歳"]
jb = races[races.rid.isin(p.rid.unique())]
jp = E.judge(races, E.top3_from_scores(p, "score"))
m = jp.merge(jb[["rid","bench_box","bench_hit","bench_pay"]], on="rid")
print("P4 hits", m.hit.sum(), "bench hits", m.bench_hit.sum(), "both", (m.hit & m.bench_hit).sum())
print("mean pay P4 hits", m.pay[m.hit==1].mean(), "bench hits", m.bench_pay[m.bench_hit==1].mean())
print("pay distribution of hits: quantiles P4", np.percentile(m.pay[m.hit==1],[25,50,75,90]), "bench", np.percentile(m.bench_pay[m.bench_hit==1],[25,50,75,90]))
# overlap in box horses
ov = [len(set(a.split("-")) & set(b.split("-"))) for a,b in zip(m.box, m.bench_box)]
print("box overlap dist", pd.Series(ov).value_counts().sort_index().to_dict())
# mem horse inclusion in bench boxes and hits
yy = y[y.rid.isin(m.rid)]
memr = yy[yy.mem.astype(bool)]
print("mem horses in OOS ≤3歳", len(memr), "races", memr.rid.nunique())
