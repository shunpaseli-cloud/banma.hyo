#!/usr/bin/env python3
"""Build per-race table: base A (SEL_PICK, S2 on) and base B (SEL_PICK, S2 off), 2023-01-02..2026-12-14.
Logic copied unchanged from v3_replay_20261108_1214/scripts/05_eval_replay.py. Inputs are read-only."""
import json, math, itertools
from collections import defaultdict
import numpy as np, pandas as pd

REP = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit"
OUT = "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220/outputs"
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)

_C = {n: np.array(list(itertools.combinations(range(n), 3))) for n in range(3, 17)}
_PERM = list(itertools.permutations(range(3)))
def pl_probs(u):
    p = np.exp(u - u.max()); p /= p.sum()
    C = _C[len(u)]; t = np.zeros(len(C))
    for a, b, c in _PERM:
        pa, pb, pc = p[C[:, a]], p[C[:, b]], p[C[:, c]]
        t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
    return C, t, p
def plbox(u):
    C, t, _ = pl_probs(u); return C[int(np.argmax(t))]
def conf(pbox, probs_sorted_desc, field):
    """Confidence features from model scores only (no odds/popularity)."""
    s = probs_sorted_desc
    gap14 = float(s[0] - s[3]) if len(s) > 3 else float(s[0])
    gap34 = float(s[2] - s[3]) if len(s) > 3 else float(s[2])
    ent = float(-(s * np.log(np.maximum(s, 1e-12))).sum() / np.log(len(s)))
    return dict(pbox=float(pbox), gap14=gap14, gap34=gap34, entropy=ent, top3mass=float(s[:3].sum()))

Y = np.load(f"{REP}/y_data_and_raw_20261214.npz", allow_pickle=True)
rid_y = Y["rid"]; u_y = Y["u"]; mem_y = Y["mem"]; hs_y = Y["hs"]; cu_y = Y["class_up"]
LAG_y = Y["LAG"]; S2_y = Y["S2_eff"]; rawN, rawR, rawH = Y["N"], Y["R"], Y["H"]
tmp = defaultdict(list)
for i, r in enumerate(rid_y): tmp[r].append(i)
by_rid = {r: np.array(v) for r, v in tmp.items()}
O = json.load(open(f"{REP}/o_scores_20261214.json"))
z_cu = np.zeros(len(rid_y))
for r, ix in by_rid.items():
    x = cu_y[ix]; ok = np.isfinite(x)
    if ok.sum() < 2: continue
    m = x[ok].mean(); sd = x[ok].std()
    if sd > 0: z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)

kit = pd.read_csv(f"{KIT}/races.csv")
yhat = dict(zip(kit["rid"], kit["pred_prevday_moisture"].astype(float)))
rp = pd.read_csv(f"{DS}/races_pre.csv")
mo = pd.read_csv(f"{DS}/race_moisture_official.csv")
dm = rp[["rid", "date", "race_no"]].merge(mo[["rid", "official_moisture_pct"]], on="rid", how="left")
last = dm.sort_values(["date", "race_no"]).groupby("date")["official_moisture_pct"].last()
days = list(last.index); prevL = {days[i]: float(last.iloc[i - 1]) for i in range(1, len(days))}
Wp = json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
bp = json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]
p0src = {}
for _, row in dm[dm["date"] >= "2026-11-08"].iterrows():
    d = row["date"]; L = prevL[d]
    if d in Wp: p0 = float(Wp[d]["precipitation_sum"]); s = "cache"
    elif d in bp: p0 = float(bp[d]["P0_mm"]); s = "band_prevday"
    else: p0 = 0.0; s = "assumed_0_rate_limit"
    yhat[row["rid"]] = round(COEF[0] + COEF[1] * L + COEF[2] * math.log1p(p0), 4)
    p0src[d] = (p0, s)
pay = defaultdict(dict)
for _, row in pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv").iterrows():
    cs = frozenset(int(x) for x in str(row["combo_set"]).split("-"))
    pay[row["rid"]][cs] = pay[row["rid"]].get(cs, 0) + int(row["yen_per_100"])

def y_raw_vec(use_s2):
    raw = rawN.copy()
    rc = (LAG_y >= 1.8) & np.isfinite(rawR); raw[rc] = rawR[rc]
    if use_s2:
        hc = (S2_y >= 3.0) & np.isfinite(rawH); raw[hc] = rawH[hc]
    return raw
raw_s2 = y_raw_vec(True); raw_nos2 = y_raw_vec(False)
sel_y = list(kit[(kit.period == "sel") & (kit.layer == "Y")]["rid"])
S0 = np.maximum(raw_s2, 0.001) - np.where(mem_y == 1, 0.0, 0.05 * np.minimum(hs_y, 3.0))
SCALE_Y = float(np.median([np.std(S0[by_rid[r]]) for r in sel_y]))
SD_Y = float(np.std(z_cu[np.concatenate([by_rid[r] for r in sel_y])]))
sel_o = list(kit[(kit.period == "sel") & (kit.layer == "O_normal")]["rid"])
SCALE_O = float(np.median([np.std([O["PROD"][r][str(int(u))] for u in u_y[by_rid[r]]]) for r in sel_o]))
SD_O = float(np.std(z_cu[np.concatenate([by_rid[r] for r in sel_o])]))
print("consts", SCALE_Y, SD_Y, SCALE_O, SD_O)

def score_Y(rid, raw_vec):
    ix = by_rid[rid]
    S = np.maximum(raw_vec[ix], 0.001) - np.where(mem_y[ix] == 1, 0.0, 0.05 * np.minimum(hs_y[ix], 3.0))
    yh = yhat.get(rid, np.nan)
    if np.isfinite(yh) and yh >= 2.7: S = S + 0.5 * SCALE_Y * z_cu[ix] / SD_Y
    S = np.where(np.isnan(S), 0.0, S)
    u = u_y[ix]; mem = mem_y[ix]
    o = np.lexsort((u, -S))
    if np.any(mem == 1): o = np.array([k for k in o if mem[k] == 1] + [k for k in o if mem[k] != 1], dtype=int)
    box = frozenset(int(u[k]) for k in o[:3])
    # PL probs over the ordered score (score scale normalized by SCALE_Y)
    C, t, p = pl_probs(S / max(SCALE_Y, 1e-9))
    top3 = tuple(sorted(o[:3]))
    ib = [i for i, c in enumerate(C) if tuple(sorted(c)) == top3][0]
    cf = conf(t[ib], np.sort(p)[::-1], len(u))
    return box, cf, [int(u[k]) for k in o]

def score_O(rid, variant="O_H50"):
    ix = by_rid[rid]; u = u_y[ix]
    base = np.array([O[variant][rid][str(int(uu))] for uu in u], dtype=float)
    yh = yhat.get(rid, np.nan)
    w = 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)
    sc = base - w * SCALE_O * z_cu[ix] / SD_O
    C, t, p = pl_probs(sc); ib = int(np.argmax(t))
    box = frozenset(int(u[k]) for k in C[ib])
    cf = conf(t[ib], np.sort(p)[::-1], len(u))
    order = np.lexsort((u, -sc))
    return box, cf, [int(u[k]) for k in order]

graded_new = {"20261108-R11": frozenset([2, 5, 9]), "20261122-R11": frozenset([5, 6, 8])}
kidx = kit.set_index("rid")
rp_new = rp[rp.date >= "2026-11-08"].sort_values(["date", "race_no"])
meta = []
for _, r in kit.sort_values(["date", "race_no"]).iterrows():
    meta.append(dict(rid=r.rid, date=r.date, race_no=int(r.race_no), layer=r.layer, field=int(r.field), lag=r.lag,
                     race_name=""))
rn = dict(zip(rp.rid, rp.race_name_official)); rc_ = dict(zip(rp.rid, rp.race_type_raw))
for m in meta: m["race_name"] = rn.get(m["rid"], ""); m["race_type"] = rc_.get(m["rid"], "")
lagmap = {}
for rid, ix in by_rid.items(): lagmap[rid] = float(LAG_y[ix][0])
for _, r in rp_new.iterrows():
    meta.append(dict(rid=r.rid, date=r.date, race_no=int(r.race_no), layer=r.layer, field=len(by_rid[r.rid]),
                     lag=lagmap.get(r.rid, np.nan), race_name=r.race_name_official, race_type=r.race_type_raw))
rows = []
for m in meta:
    rid = m["rid"]; L = m["layer"]; row = dict(m)
    row["yhat"] = yhat.get(rid, np.nan); row["n_horses"] = len(by_rid[rid])
    row["s2_trigger"] = int(np.any((S2_y[by_rid[rid]] >= 3.0) & np.isfinite(rawH[by_rid[rid]]))) if L == "Y" else 0
    for tag, rv in (("A", raw_s2), ("B", raw_nos2)):
        if L == "Y":
            box, cf, od = score_Y(rid, rv)
        elif L == "O_normal":
            box, cf, od = score_O(rid)
        else:
            if rid in graded_new:
                box = graded_new[rid]; p = int(pay[rid].get(box, 0)); hit = int(p > 0)
            else:
                kr = kidx.loc[rid]; box = frozenset(int(x) for x in str(kr.prod_box).split("-"))
                p = int(kr.prod_pay); hit = int(kr.prod_hit)
            cf = dict(pbox=np.nan, gap14=np.nan, gap34=np.nan, entropy=np.nan, top3mass=np.nan); od = sorted(box)
        if L != "O_graded":
            p = int(pay[rid].get(box, 0)); hit = int(p > 0)
        row[f"box_{tag}"] = "-".join(str(x) for x in sorted(box)); row[f"hit_{tag}"] = hit; row[f"pay_{tag}"] = p
        row[f"order_{tag}"] = "-".join(map(str, od))
        for k_, v_ in cf.items(): row[f"{k_}_{tag}"] = v_
    rows.append(row)
df = pd.DataFrame(rows)
df.to_csv(f"{OUT}/races_bases.csv", index=False)
# consistency
def summ(d, col_h, col_p):
    n = len(d); h = int(d[col_h].sum()); roi = d[col_p].sum() / (n * 600) * 100
    return dict(races=n, hits=h, roi=round(roi, 4), comp=round(h + 0.5 * roi, 3),
                by_layer={L: int(d[d.layer == L][col_h].sum()) for L in ("Y", "O_normal", "O_graded")})
con = df[(df.date >= "2025-01-01") & (df.date <= "2026-11-07")]
rec = df[(df.date >= "2026-11-08") & (df.date <= "2026-12-14")]
rec2 = df[(df.date >= "2026-11-21") & (df.date <= "2026-12-14")]
sel = df[df.date <= "2024-12-31"]
chk = dict(n_total=len(df), date_min=df.date.min(), date_max=df.date.max(),
           sel_A=summ(sel, "hit_A", "pay_A"), sel_B=summ(sel, "hit_B", "pay_B"),
           con_A=summ(con, "hit_A", "pay_A"), con_B=summ(con, "hit_B", "pay_B"),
           rec_A=summ(rec, "hit_A", "pay_A"), rec_B=summ(rec, "hit_B", "pay_B"),
           rec2_A=summ(rec2, "hit_A", "pay_A"), rec2_B=summ(rec2, "hit_B", "pay_B"),
           p0_sources_after_1108=p0src)
print(json.dumps(chk, indent=1, ensure_ascii=False))
json.dump(chk, open(f"{OUT}/baseline_check.json", "w"), indent=1, ensure_ascii=False)
