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
m = jp
print("P4 hits", m.hit.sum(), "bench hits", m.bench_hit.sum(), "both", (m.hit & m.bench_hit).sum())
print("mean pay P4 hits", m.pay[m.hit==1].mean(), "bench hits", m.bench_pay[m.bench_hit==1].mean())
print("pay distribution of hits: quantiles P4", np.percentile(m.pay[m.hit==1],[25,50,75,90]), "bench", np.percentile(m.bench_pay[m.bench_hit==1],[25,50,75,90]))
# overlap in box horses
ov = [len(set(a.split("-")) & set(b.split("-"))) for a,b in zip(m.box, m.bench_box)]
print("box overlap dist", pd.Series(ov).value_counts().sort_index().to_dict())

# bench box horses: rank positions in P4 ordering, and their features vs P4 picks
hb = h[h.rid.isin(m.rid)][["rid","umaban","score"]].rename(columns={"score":"bs"})
pp = p.merge(hb, on=["rid","umaban"])
pp["p4rk"] = pp.sort_values(["rid","score","umaban"],ascending=[True,False,True]).groupby("rid").cumcount()+1
pp["bkrk"] = pp.sort_values(["rid","bs","umaban"],ascending=[True,False,True]).groupby("rid").cumcount()+1
print("bench top3 horses' P4 rank dist", pp[pp.bkrk<=3].p4rk.value_counts().sort_index().to_dict())
print("P4 top3 horses' bench rank dist", pp[pp.p4rk<=3].bkrk.value_counts().sort_index().to_dict())
# by hit type
for nm, sel in [("bench only", (m.bench_hit==1)&(m.hit==0)), ("P4 only", (m.bench_hit==0)&(m.hit==1)), ("both", (m.bench_hit==1)&(m.hit==1))]:
    print(nm, sel.sum(), "bench pay mean", round(m.bench_pay[sel].mean()), "P4 pay mean", round(m.pay[sel].mean()))
