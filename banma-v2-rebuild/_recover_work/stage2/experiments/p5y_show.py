import sys, pandas as pd
pre = sys.argv[3] if len(sys.argv) > 3 else "phase5y"
L = pd.read_csv(f"outputs/{pre}_comparison_layers.csv"); D = pd.read_csv(f"outputs/{pre}_comparison_paired_diff.csv")
models = sys.argv[1].split(",")
layers = sys.argv[2].split(",") if len(sys.argv) > 2 else ["合計"]
for lay in layers:
    print("##", lay)
    for c in L["カット"].unique():
        for m in ["H_prev_all3"] + models:
            r = L[(L["カット"] == c) & (L["モデル"] == m) & (L["層"] == lay)].iloc[0]
            s = f"{c}|{m}|{r['対象R']}|{r['的中数']}({r['的中率%']:.2f}% {r['的中率95%CI']})|{r['参考回収率%']:.2f}% {r['回収率95%CI']}|{r['0頭絡み']}"
            if m != "H_prev_all3":
                for cmp in ["vs本番", "vsP4"]:
                    d = D[(D["カット"] == c) & (D["モデル"] == m) & (D["層"] == lay) & (D["比較"] == cmp)].iloc[0]
                    s += f"|{cmp} hit{d.d_hit_pt:+.2f}[{d.d_hit_lo:+.2f},{d.d_hit_hi:+.2f}] ret{d.d_ret_pt:+.2f}[{d.d_ret_lo:+.2f},{d.d_ret_hi:+.2f}]"
            print(s)
