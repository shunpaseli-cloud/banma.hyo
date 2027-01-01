import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
f=pd.read_csv("outputs/a3_feature_trends.csv")
b=pd.read_csv("outputs/a3_feature_auc_diff_bootstrap.csv")
def g(x): return float(x) if pd.notna(x) else float("nan")
for L in ["Y","O_normal","O_graded"]:
  for pk in ["sel","con"]:
    q=f[(f.layer==L)&(f.period==pk)]
    print("==",L,pk, "races wet", q["races_>=3.0"].iloc[0], "n_missed", q["n_missed_>=3.0"].iloc[0])
    for _,r in q.iterrows():
        bb=b[(b.layer==L)&(b.period==pk)&(b.feature==r.feature)]
        ci=("[%+.3f,%+.3f]" % (bb.ci_lo.iloc[0],bb.ci_hi.iloc[0])) if len(bb) else ""
        print("%-18s top3AUC wet %.3f dry %.3f d %+.3f %-16s | missVScapt wet %.3f dry %.3f | selHit wet %.3f dry %.3f cov %.2f" % (r.feature[:16], g(r["auc_top3_vs_others_>=3.0"]), g(r["auc_top3_vs_others_<3.0"]), g(r["auc_diff_wet_minus_dry"]), ci, g(r["auc_missed_vs_captured_top3_>=3.0"]), g(r["auc_missed_vs_captured_top3_<3.0"]), g(r["auc_selected_hit_vs_selected_miss_>=3.0"]), g(r["auc_selected_hit_vs_selected_miss_<3.0"]), r["coverage_>=3.0"]))
