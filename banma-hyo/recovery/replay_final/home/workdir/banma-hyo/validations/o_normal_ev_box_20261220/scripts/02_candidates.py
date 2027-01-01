#!/usr/bin/env python3
"""Build >=4 age normal (O_normal) candidate boxes. Writes outputs/candidates.pkl"""
import json, pickle, itertools
from collections import defaultdict
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor

OUT = "outputs"
STAKE = 600
B = pickle.load(open(f"{OUT}/base.pkl", "rb"))["races"]
CARD = json.load(open(f"{OUT}/card_features_20261214.json"))
HR = json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/horse_rows_20261214.json"))
FE = HR["features"]; fi = {f: i for i, f in enumerate(FE)}
hrow = {(x["rid"], int(x["u"])): x["x"] for x in HR["rows"]}
UNI = {u["rid"]: u for u in json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/races_unified_20261214.json"))}

PERM = list(itertools.permutations(range(3)))
def pl_box_probs(scores, combos):
    s = np.asarray(scores, float); p = np.exp(s - s.max()); p /= p.sum()
    out = []
    for c in combos:
        t = 0.0
        for a, b, d in PERM:
            pa, pb, pc = p[c[a]], p[c[b]], p[c[d]]
            t += pa * pb / max(1 - pa, 1e-12) * pc / max(1 - pa - pb, 1e-12)
        out.append(t)
    return np.array(out)

C4 = list(itertools.combinations(range(4), 3))   # 4 combos
C5 = list(itertools.combinations(range(5), 3))   # 10 combos
CLASSES = ["B1", "B2", "B3", "B4", "C1", "C2", "A1", "A2", "オー", "選抜"]

def cls_of(rid):
    c = (UNI[rid].get("craw") or "")[:2]
    return c if c in CLASSES else "選抜"

O = [r for r in B if r["layer"] == "O_normal"]
O.sort(key=lambda r: (r["date"], r["rid"]))

def race_feats(r):
    order = r["order_sel"]; sc = np.array(r["score_sel"]); n = len(order)
    pos = {u: k for k, u in enumerate(order)}  # umaban -> rank index
    sled = {}; body = {}; std5 = {}; elo = {}
    for u in order:
        x = hrow.get((r["rid"], u))
        sled[u] = x[fi["sled_weight"]] if x and x[fi["sled_weight"]] is not None else np.nan
        body[u] = x[fi["body_weight"]] if x and x[fi["body_weight"]] is not None else np.nan
        std5[u] = x[fi["last5_fin_std"]] if x and x[fi["last5_fin_std"]] is not None else np.nan
        cf = CARD.get(r["rid"], {}).get("rows", {}).get(u, {})
        e0 = cf.get("R5_elo_0"); e1 = cf.get("R5_elo_1")
        elo[u] = np.nan if e0 is None or e1 is None else (e0 + e1) / 2
    def rel(dct, u):
        v = np.array([dct[w] for w in order], float); m = np.nanmean(v) if np.isfinite(v).any() else 0.0
        return 0.0 if not np.isfinite(dct[u]) else dct[u] - m
    k5 = min(5, n)
    combos5 = [c for c in C5 if max(c) < n]
    p5 = pl_box_probs(sc, combos5); p5n = p5 / p5.sum()
    ent = float(-(p5n * np.log(p5n + 1e-15)).sum())
    g = lambda i, j: float(sc[i] - sc[j]) if j < n else 0.0
    base = [n, r["yhat"] if np.isfinite(r["yhat"]) else 1.6, ent, g(0, 2), g(2, 3), g(2, 4), g(0, 4)]
    for dct in (sled, body, std5, elo):
        for k in range(5):
            base.append(rel(dct, order[k]) if k < n else 0.0)
    cl = cls_of(r["rid"]); base += [1.0 if cl == c else 0.0 for c in CLASSES]
    # box-dependent
    rows = {}
    allc = [c for c in C5 if max(c) < n]
    probs = dict(zip(allc, pl_box_probs(sc, allc)))
    p123 = probs[(0, 1, 2)]
    for c in allc:
        bd = [max(c), sum(c), np.log(probs[c] + 1e-15), np.log(probs[c] + 1e-15) - np.log(p123 + 1e-15)]
        bd += [1.0 if c == cc else 0.0 for cc in C5]
        rows[c] = np.array(base + bd, float)
    return dict(rows=rows, probs=probs, p123=p123, combos=allc, gap34=g(2, 3), n=n)

FEAT = {r["rid"]: race_feats(r) for r in O}

def target(r):
    return float(np.log(np.mean(list(r["pays"].values()))))

# ---------- monthly walk-forward payout models ----------
months = sorted(set(r["date"][:7] for r in O))
PRED = {"ridge": {}, "hgb": {}}
train_info = {}
for mo in months:
    tr = [r for r in O if r["date"] < mo + "-01"]
    ev = [r for r in O if r["date"][:7] == mo]
    train_info[mo] = len(tr)
    if len(tr) < 150:
        for r in ev:
            for m in PRED: PRED[m][r["rid"]] = None
        continue
    X = []; y = []
    for r in tr:
        t = target(r)
        for c, v in FEAT[r["rid"]]["rows"].items():
            X.append(v); y.append(t)
    X = np.array(X); y = np.array(y)
    mu = X.mean(0); sd = X.std(0); sd[sd == 0] = 1
    rg = Ridge(alpha=10.0).fit((X - mu) / sd, y)
    hg = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200, random_state=20261206).fit(X, y)
    for r in ev:
        f = FEAT[r["rid"]]
        cs = f["combos"]; XX = np.array([f["rows"][c] for c in cs])
        PRED["ridge"][r["rid"]] = dict(zip(cs, rg.predict((XX - mu) / sd)))
        PRED["hgb"][r["rid"]] = dict(zip(cs, hg.predict(XX)))

def ev_choice(r, model, k, alpha=None, margin=1.0, cap=None, gap_thr=None):
    f = FEAT[r["rid"]]; order = r["order_sel"]
    pr = PRED[model].get(r["rid"])
    base = (0, 1, 2)
    if pr is None or f["n"] < 4:
        return frozenset(order[:3])
    if gap_thr is not None and f["gap34"] > gap_thr:
        return frozenset(order[:3])
    cs = [c for c in f["combos"] if max(c) < k]
    if alpha is not None:
        cs = [c for c in cs if f["probs"][c] >= alpha * f["p123"]]
    def ev(c):
        pay = np.exp(pr[c]); pay = min(pay, cap) if cap else pay
        return f["probs"][c] * pay
    best = base
    for c in cs:
        if c == base: continue
        if ev(c) > ev(best) + 1e-12 or (best == base and False):
            best = c
    if best != base and ev(best) <= margin * ev(base):
        best = base
    return frozenset(order[i] for i in best)

# selection-period median gap
sel_gaps = [FEAT[r["rid"]]["gap34"] for r in O if r["period"] == "sel"]
GAP_MED = float(np.median(sel_gaps))

CAND = {}
def add(name, fn):
    CAND[name] = {r["rid"]: fn(r) for r in O}

add("SEL_PICK", lambda r: frozenset(r["order_sel"][:3]))
for m in ("ridge", "hgb"):
    add(f"PL4_{m}", lambda r, m=m: ev_choice(r, m, 4))
    add(f"PL5_{m}", lambda r, m=m: ev_choice(r, m, 5))
    for a in (0.5, 0.7, 0.85):
        add(f"PL4_{m}_a{int(a*100)}", lambda r, m=m, a=a: ev_choice(r, m, 4, alpha=a))
        add(f"PL5_{m}_a{int(a*100)}", lambda r, m=m, a=a: ev_choice(r, m, 5, alpha=a))
add("PL4_ridge_cap", lambda r: ev_choice(r, "ridge", 4, cap=50000))
add("PL4_ridge_m10", lambda r: ev_choice(r, "ridge", 4, margin=1.10))
add("PL4_ridge_gap", lambda r: ev_choice(r, "ridge", 4, gap_thr=GAP_MED))
add("PL5_ridge_gap", lambda r: ev_choice(r, "ridge", 5, gap_thr=GAP_MED))

# ---------- faithful 12/1 B-series transplant (walk-forward avg payout by rank combo, O_normal only) ----------
def hit_ranks(r):
    pos = {u: k for k, u in enumerate(r["order_sel"])}
    res = []
    for combo in r["pays"]:
        rk = tuple(sorted(pos.get(u, 99) for u in combo))
        if len(rk) == 3: res.append((rk, r["pays"][combo]))
    return res
def field_band(r):
    n = len(r["order_sel"]); return "<=8" if n <= 8 else ("9" if n == 9 else "10")
def wf_choice(k=4, cellf=lambda r: 0, cap=None, margin=1.0, minn=150):
    combos = list(itertools.combinations(range(k), 3))
    S = defaultdict(lambda: defaultdict(float)); N = defaultdict(int)
    boxes = {}; days = sorted(set(r["date"] for r in O)); byd = defaultdict(list)
    for r in O: byd[r["date"]].append(r)
    for d in days:
        for r in byd[d]:
            c = cellf(r); o = r["order_sel"]
            if N[c] < minn or len(o) < k: boxes[r["rid"]] = frozenset(o[:3]); continue
            ev = {cb: S[c][cb] / N[c] for cb in combos}
            best = max(combos, key=lambda cb: (ev[cb], -combos.index(cb)))
            if ev[best] <= margin * ev[(0, 1, 2)]: best = (0, 1, 2)
            boxes[r["rid"]] = frozenset(o[i] for i in best)
        for r in byd[d]:
            c = cellf(r); N[c] += 1
            for rk, p in hit_ranks(r):
                if max(rk) < k: S[c][rk] += min(p, cap) if cap else p
    return boxes
CAND["WF4"] = wf_choice(4)
CAND["WF5"] = wf_choice(5)
CAND["WF4_cap"] = wf_choice(4, cap=50000)
CAND["WF4_field"] = wf_choice(4, cellf=field_band, minn=150)
CAND["WF4_m10"] = wf_choice(4, margin=1.10)
def fixed(idx):
    def f(r):
        o = r["order_sel"]
        return frozenset(o[i] for i in idx) if len(o) > max(idx) else frozenset(o[:3])
    return f
add("FIX_124", fixed((0, 1, 3))); add("FIX_134", fixed((0, 2, 3)))
add("FIX_125", fixed((0, 1, 4))); add("FIX_234", fixed((1, 2, 3)))

# sanity: base box equals stored sel box
mism = sum(CAND["SEL_PICK"][r["rid"]] != r["box_sel"] for r in O)
print("SEL_PICK box mismatch vs stored", mism)
pickle.dump(dict(CAND=CAND, GAP_MED=GAP_MED, train_info=train_info,
                 probs={r["rid"]: {str(k): v for k, v in FEAT[r["rid"]]["probs"].items()} for r in O}),
            open(f"{OUT}/candidates.pkl", "wb"))
for n, bx in CAND.items():
    ch = sum(bx[r["rid"]] != CAND["SEL_PICK"][r["rid"]] for r in O if r["period"] == "sel")
    print(f"{n:18s} changed_sel={ch}")
print("gap median", GAP_MED)

# diagnostic only
import statistics
rr=[r for r in O if PRED["ridge"].get(r["rid"]) is not None]
sw=0; ratios=[]
for r in rr:
    f=FEAT[r["rid"]]; pr=PRED["ridge"][r["rid"]]
    ev={c:f["probs"][c]*np.exp(pr[c]) for c in f["combos"]}
    b=max(ev,key=ev.get); sw+= b!=(0,1,2)
    c5=[c for c in f["combos"]]
    ratios.append(max(pr[c] for c in c5)-min(pr[c] for c in c5))
print("diag ridge races",len(rr),"argmax EV != top123",sw,"median logpay range across combos",statistics.median(ratios))
