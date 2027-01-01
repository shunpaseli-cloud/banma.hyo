import pandas as pd
from eval_common import *
S = pd.read_csv("phase12_scores.csv.gz")
C = pd.read_csv("phase12_bc_scores.csv.gz")
C = C[C.model.isin(["P12_B_layerchoice", "P12_stack", "P12_stack_mix"])]
S = pd.concat([S, C], ignore_index=True)
models = ["P4_layer_rule", "P12_A_selected", "P12_B_layerchoice", "P12_stack", "P12_stack_mix",
          "P12_qsm_bag", "P12_win_bag", "P12_pl_bag"] + sorted(m for m in S.model.unique() if m.startswith("P12_") and "_w" in m)
L, D, J = evaluate(S, models)
L.to_csv("phase12_eval_layers.csv", index=False, encoding="utf-8-sig")
D.to_csv("phase12_eval_diff_vs_p4.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 3000)
print(L[L.区分 == "合計"].to_string(index=False))
print(D[D.区分 == "合計"].to_string(index=False))
