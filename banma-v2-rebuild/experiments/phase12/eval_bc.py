import pandas as pd
from eval_common import *
S = pd.read_csv("phase12_bc_scores.csv.gz")
L, D, J = evaluate(S, ["P4_layer_rule", "P12_B_layerchoice", "P12_stack", "P12_stack_mix"])
L.to_csv("phase12_bc_eval_layers.csv", index=False, encoding="utf-8-sig")
D.to_csv("phase12_bc_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(L[L.区分.isin(["合計"])].to_string(index=False))
print(L[(L.区分!="合計") & (L.期間.isin(["OOS連結","確認期間"]))].to_string(index=False))
print(D[D.区分=="合計"].to_string(index=False))
