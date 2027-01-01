import sys, numpy as np, pandas as pd
from pl import pl_set_probs
W = pd.read_pickle("components.pkl")
beta=4
rows=[]
for (sp, rs, rid), g in W.groupby(["split", "rule_split", "rid"]):
    g = g.sort_values("umaban")
    rp = g.P4_layer_rule.rank(pct=True).values
    st = np.exp(beta * rp)
    probs = pl_set_probs(g.umaban.values, st)
    best = max(probs, key=lambda k: probs[k])
    gs = g.sort_values(["P4_layer_rule", "umaban"], ascending=[False, True])
    top3 = tuple(sorted(gs.umaban.head(3).astype(int)))
    if best != top3:
        srt = gs.P4_layer_rule.values
        rows.append(dict(sp=sp, rs=rs, rid=rid, n=len(g), best=best, top3=top3, s3=srt[2], s4=srt[3], tie34=srt[2]==srt[3], ntied=int((g.P4_layer_rule==srt[2]).sum()), pbest=probs[best], ptop=probs[top3]))
d=pd.DataFrame(rows)
print(len(d), "tie34", d.tie34.sum())
print(d.head(20).to_string())
print(d.n.value_counts())
