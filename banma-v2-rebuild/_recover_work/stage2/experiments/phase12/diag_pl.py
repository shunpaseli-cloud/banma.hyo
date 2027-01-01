import sys, numpy as np, pandas as pd
sys.path.insert(0, ".")
from pl import pl_set_probs
W = pd.read_pickle("components.pkl")
for beta in [1, 2, 4, 8]:
    diff = 0; tot = 0
    for (sp, rs, rid), g in W.groupby(["split", "rule_split", "rid"]):
        g = g.sort_values("umaban")
        rp = g.P4_layer_rule.rank(pct=True).values
        st = np.exp(beta * rp)
        probs = pl_set_probs(g.umaban.values, st)
        best = max(probs, key=lambda k: probs[k])
        top3 = tuple(sorted(g.sort_values(["P4_layer_rule", "umaban"], ascending=[False, True]).umaban.head(3).astype(int)))
        tot += 1; diff += best != top3
    print(beta, diff, tot)
