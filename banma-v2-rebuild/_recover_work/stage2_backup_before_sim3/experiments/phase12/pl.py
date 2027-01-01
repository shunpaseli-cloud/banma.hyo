import itertools, numpy as np, pandas as pd

def pl_set_probs(u, strength):
    """全3頭組について P(その3頭が上位3着を占める) を返す。strength>0。"""
    n = len(u)
    Z = strength.sum()
    out = {}
    for comb in itertools.combinations(range(n), 3):
        p = 0.0
        for perm in itertools.permutations(comb):
            a, b, c = perm
            p += strength[a] / Z * strength[b] / (Z - strength[a]) * strength[c] / (Z - strength[a] - strength[b])
        out[tuple(sorted(int(u[i]) for i in comb))] = p
    return out

def choose_box(g, score_col, beta, mode="prob"):
    g = g.sort_values("umaban")
    u = g.umaban.values
    s = g[score_col].values.astype(float)
    # 同点処理のため順位百分位を使う
    rp = pd.Series(s).rank(pct=True).values
    st = np.exp(beta * rp)
    probs = pl_set_probs(u, st)
    best = max(probs.items(), key=lambda kv: (kv[1], tuple(-x for x in kv[0])))
    return best[0], probs
