#!/usr/bin/env python3
"""Common library: Y (<=3yo) nos2 base + PIT alternative heavy gates. Read-only inputs."""
import json, math, itertools
from collections import defaultdict
import numpy as np
import pandas as pd

REPLAY = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit"
STAKE = 600
SEED = 20261206
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)

class Data:
    def __init__(self):
        Y = np.load(f"{REPLAY}/y_data_and_raw_20261214.npz", allow_pickle=True)
        self.rid_y = Y["rid"]; self.date_y = Y["date"]; self.layer_y = Y["layer"]
        self.u_y = Y["u"]; self.mem_y = Y["mem"]; self.hs_y = Y["hs"]; self.cu_y = Y["class_up"]
        self.LAG = Y["LAG"]; self.S2_eff = Y["S2_eff"]; self.S2_raw = Y["S2_raw"]; self.OWN = Y["OWN"]
        self.N, self.R, self.H = Y["N"], Y["R"], Y["H"]
        by_rid = defaultdict(list)
        for i, r in enumerate(self.rid_y):
            by_rid[r].append(i)
        self.by_rid = {r: np.array(ix, dtype=int) for r, ix in by_rid.items()}
        self.O_scores = json.load(open(f"{REPLAY}/o_scores_20261214.json"))
        z_cu = np.zeros(len(self.rid_y))
        for r, ix in self.by_rid.items():
            x = self.cu_y[ix]; ok = np.isfinite(x)
            if ok.sum() < 2: continue
            m = x[ok].mean(); sd = x[ok].std()
            if sd > 0: z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)
        self.z_cu = z_cu

        kit = pd.read_csv(f"{KIT}/races.csv")
        self.kit = kit
        yhat = dict(zip(kit["rid"], kit["pred_prevday_moisture"].astype(float)))
        L = dict(zip(kit["rid"], kit["prev_meeting_last_L"].astype(float)))
        P0 = dict(zip(kit["rid"], kit["fc_prevday_P0_mm"].astype(float)))
        rp = pd.read_csv(f"{DS}/races_pre.csv")
        mo = pd.read_csv(f"{DS}/race_moisture_official.csv")
        df_m = rp[["rid", "date", "race_no", "layer"]].merge(mo[["rid", "official_moisture_pct"]], on="rid", how="left")
        last_by_day = df_m.sort_values(["date", "race_no"]).groupby("date")["official_moisture_pct"].last()
        all_days = list(last_by_day.index)
        prev_L = {all_days[i]: float(last_by_day.iloc[i - 1]) for i in range(1, len(all_days))}
        W_prev = json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
        bp_json = json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]
        self.p0_source = {}
        for _, row in df_m[df_m["date"] >= "2026-11-08"].iterrows():
            d = row["date"]; rid = row["rid"]
            Lv = prev_L[d]
            if d in W_prev: p0 = float(W_prev[d]["precipitation_sum"]); src = "openmeteo_prevrun_d1_cache"
            elif d in bp_json: p0 = float(bp_json[d]["P0_mm"]); src = "band_prevday_json"
            else: p0 = 0.0; src = "assumed_0_rate_limit"
            yhat[rid] = round(COEF[0] + COEF[1] * Lv + COEF[2] * math.log1p(p0), 4)
            L[rid] = Lv; P0[rid] = p0
            self.p0_source[d] = dict(L=Lv, P0=p0, yhat=yhat[rid], source=src)
        self.yhat, self.L, self.P0 = yhat, L, P0

        # S1 (当日朝9時予測 stage1) raw %: <=11/07 shared kit R_s1 (selection-standardised) -> destandardise; >=11/08 rolling C / saved stage1 raw
        p = json.load(open("/workspace/banma_band_winner_profiles/shared/_r_R_s1_9am_moisture.json"))
        f = pd.read_csv("/workspace/banma_band_winner_profiles/shared/features.csv.gz", usecols=["rid", "R_s1_9am_moisture"]).drop_duplicates("rid")
        S1 = {r: float(v) * p["sd"] + p["mean"] for r, v in zip(f["rid"], f["R_s1_9am_moisture"])}
        self.s1_source = {}
        roll = pd.read_csv("/workspace/banma_moisture_v2/validation/rolling_predictions.csv")
        roll["rid"] = roll.date.str.replace("-", "") + "-R" + roll.race_no.astype(int).map("{:02d}".format)
        rollC = dict(zip(roll["rid"], roll["C"]))
        log = json.load(open("/workspace/banma-moisture-state/moisture_prediction_log.json"))["races"]
        for rid, d in zip(rp["rid"], rp["date"]):
            if d < "2026-11-08": continue
            v2 = (log.get(rid) or {}).get("v2") or {}
            st = v2.get("stage1") or {}
            if st.get("raw") is not None and v2.get("stage1_status", "saved") == "saved":
                S1[rid] = float(st["raw"]); self.s1_source[rid] = "saved_stage1_raw"
            elif rid in rollC and np.isfinite(rollC[rid]):
                S1[rid] = float(rollC[rid]); self.s1_source[rid] = "rolling_predictions_C"
            else:
                S1[rid] = np.nan; self.s1_source[rid] = "missing"
        self.S1 = S1

        # previous race official moisture on same day (2R+), NaN for 1R  [timing flag]
        prevsame = {}
        df_s = df_m.sort_values(["date", "race_no"])
        for d, g in df_s.groupby("date"):
            prev = np.nan
            for _, row in g.iterrows():
                prevsame[row["rid"]] = prev
                prev = row["official_moisture_pct"]
        self.prev_same_day = prevsame
        # LAG per rid (previous official reading incl. previous day for 1R)
        self.LAGr = {r: float(self.LAG[ix[0]]) for r, ix in self.by_rid.items()}

        # payouts
        pay_map = defaultdict(dict)
        lpk = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv")
        for _, row in lpk.iterrows():
            cs = frozenset(int(x) for x in str(row["combo_set"]).split("-"))
            pay_map[row["rid"]][cs] = pay_map[row["rid"]].get(cs, 0) + int(row["yen_per_100"])
        self.pay_map = pay_map
        self.kit_idx = kit.set_index("rid")

        # periods
        self.sel_rids = list(kit[kit["period"] == "sel"]["rid"])
        self.con_rids = list(kit[kit["period"] == "con"]["rid"])
        rp_new = rp[rp["date"] >= "2026-11-08"].sort_values(["date", "race_no"])
        self.new_rids = list(rp_new["rid"])
        self.layer = dict(zip(kit["rid"], kit["layer"])); self.layer.update(dict(zip(rp_new["rid"], rp_new["layer"])))
        self.date = dict(zip(kit["rid"], kit["date"])); self.date.update(dict(zip(rp_new["rid"], rp_new["date"])))
        self.graded_new = {"20261108-R11": frozenset([2, 5, 9]), "20261122-R11": frozenset([5, 6, 8])}

        # constants (identical to replay)
        raw_s2 = self.raw_base(True)
        S0 = np.maximum(raw_s2, 0.001) - np.where(self.mem_y == 1, 0.0, 0.05 * np.minimum(self.hs_y, 3.0))
        sel_y = [r for r in kit[(kit["period"] == "sel") & (kit["layer"] == "Y")]["rid"]]
        self.SCALE_Y = float(np.median([np.std(S0[self.by_rid[r]]) for r in sel_y]))
        self.SD_Y = float(np.std(z_cu[np.concatenate([self.by_rid[r] for r in sel_y])]))
        sel_o = [r for r in kit[(kit["period"] == "sel") & (kit["layer"] == "O_normal")]["rid"]]
        self.SCALE_O = float(np.median([np.std([self.O_scores["PROD"][r][str(int(u))] for u in self.u_y[self.by_rid[r]]]) for r in sel_o]))
        self.SD_O = float(np.std(z_cu[np.concatenate([self.by_rid[r] for r in sel_o])]))

    def raw_base(self, use_s2):
        raw = self.N.copy()
        rc = (self.LAG >= 1.8) & np.isfinite(self.R)
        raw[rc] = self.R[rc]
        if use_s2:
            hc = (self.S2_eff >= 3.0) & np.isfinite(self.H)
            raw[hc] = self.H[hc]
        return raw

    # race-level signals
    def sig(self, rid):
        d = self.date[rid]
        mon = int(d[5:7])
        return dict(yhat=self.yhat.get(rid, np.nan), L=self.L.get(rid, np.nan), P0=self.P0.get(rid, np.nan),
                    S1=self.S1.get(rid, np.nan), LAG=self.LAGr.get(rid, np.nan), PSD=self.prev_same_day.get(rid, np.nan),
                    winter=mon in (12, 1, 2), month=mon, race_no=int(rid.split("-R")[1]))

_C = {n: np.array(list(itertools.combinations(range(n), 3))) for n in range(3, 17)}
_PERM = list(itertools.permutations(range(3)))
def plbox(u):
    p = np.exp(u - u.max()); p /= p.sum()
    C = _C[len(u)]; t = np.zeros(len(C))
    for a, b, c in _PERM:
        pa, pb, pc = p[C[:, a]], p[C[:, b]], p[C[:, c]]
        t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
    return C[int(np.argmax(t))]

def y_box(D, rid, raw_vec, alpha_rows=None, cu_thr=2.7, cu_w=0.5):
    ix = D.by_rid[rid]
    raw = raw_vec[ix].astype(float).copy()
    if alpha_rows is not None:
        a = alpha_rows[ix]
        hok = np.isfinite(D.H[ix])
        m = (a > 0) & hok
        raw[m] = (1 - a[m]) * raw[m] + a[m] * D.H[ix][m]
    S = np.maximum(raw, 0.001) - np.where(D.mem_y[ix] == 1, 0.0, 0.05 * np.minimum(D.hs_y[ix], 3.0))
    yh = D.yhat.get(rid, np.nan)
    if cu_w != 0 and np.isfinite(yh) and yh >= cu_thr:
        S = S + cu_w * D.SCALE_Y * D.z_cu[ix] / D.SD_Y
    S = np.where(np.isnan(S), 0.0, S)
    u = D.u_y[ix]; mem = D.mem_y[ix]
    o = np.lexsort((u, -S))
    if np.any(mem == 1):
        o = np.array([k for k in o if mem[k] == 1] + [k for k in o if mem[k] != 1])
    return frozenset(int(u[k]) for k in o[:3])

def o_box(D, rid, variant):
    ix = D.by_rid[rid]
    u = D.u_y[ix]
    base = np.array([D.O_scores[variant][rid][str(int(uu))] for uu in u], dtype=float)
    yh = D.yhat.get(rid, np.nan)
    w = 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)
    sc = base - w * D.SCALE_O * D.z_cu[ix] / D.SD_O
    b = plbox(sc)
    return frozenset(int(u[k]) for k in b)

def evaluate(D, rids, y_raw, alpha_rows=None, cu_thr=2.7, cu_w=0.5, o_variant="O_H50", y_boxes_cache=None):
    rows = []
    for rid in rids:
        Lr = D.layer[rid]
        if Lr == "Y":
            box = y_box(D, rid, y_raw, alpha_rows, cu_thr, cu_w)
        elif Lr == "O_normal":
            box = o_box(D, rid, o_variant)
        else:
            box = D.graded_new.get(rid) if rid in D.graded_new else None
        if box is not None:
            pay = int(D.pay_map[rid].get(box, 0)); hit = int(pay > 0)
        else:
            kr = D.kit_idx.loc[rid]; hit = int(kr["prod_hit"]); pay = int(kr["prod_pay"])
        rows.append(dict(rid=rid, date=D.date[rid], layer=Lr, box="-".join(map(str, sorted(box))) if box else None, hit=hit, pay=pay))
    return rows

def summarize(rows):
    out = {}
    for L in ("Y", "O_normal", "O_graded", "ALL"):
        sub = rows if L == "ALL" else [r for r in rows if r["layer"] == L]
        n = len(sub); h = sum(r["hit"] for r in sub); p = sum(r["pay"] for r in sub)
        roi = p / (n * STAKE) * 100.0 if n else 0.0
        out[L] = dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 4) if n else 0.0, pay=p, stake=n * STAKE,
                      roi_pct=round(roi, 4), composite=round(h + 0.5 * roi, 3))
    return out

def block_bootstrap(dates, hb, ha, pb, pa, seed=SEED, nb=1000):
    days = sorted(set(dates)); di = {d: k for k, d in enumerate(days)}
    G = np.zeros((len(days), 5))
    for d, x1, x2, y1, y2 in zip(dates, hb, ha, pb, pa):
        G[di[d]] += (1, x1, x2, y1, y2)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(G), (nb, len(G)))
    S = G[idx].sum(1)
    dh = S[:, 2] - S[:, 1]
    droi = (S[:, 4] - S[:, 3]) / (S[:, 0] * STAKE) * 100.0
    return dict(days=len(days), diff_hits=int(G[:, 2].sum() - G[:, 1].sum()),
                diff_hits_ci95=[float(np.percentile(dh, 2.5)), float(np.percentile(dh, 97.5))],
                p_one_sided_hits=float((dh <= 0).mean()),
                diff_roi_pt=round(float((G[:, 4].sum() - G[:, 3].sum()) / (G[:, 0].sum() * STAKE) * 100.0), 4),
                diff_roi_ci95=[round(float(np.percentile(droi, 2.5)), 4), round(float(np.percentile(droi, 97.5)), 4)])
