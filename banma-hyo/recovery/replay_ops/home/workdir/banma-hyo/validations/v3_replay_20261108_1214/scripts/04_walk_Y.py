#!/usr/bin/env python3
"""Step 4: Build Y (<=3yo) 29+ex arrays + moisture sources through 2026-12-14 and run daily walk-forward ridge (N/R/H)."""
import sys, os, csv, json, time
from collections import defaultdict
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")

import numpy as np
import pandas as pd
import engine_base as B

OUT = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
Y_SUBS = ("pure_2", "pure_3", "mixed_3_4plus")

def subtype_of(ages):
    ages = [int(a) for a in ages if a is not None]
    if not ages: return "unknown"
    has2 = any(a <= 2 for a in ages)
    has3 = any(a == 3 for a in ages)
    has4 = any(a >= 4 for a in ages)
    if has2 and not has3 and not has4: return "pure_2"
    if has3 and not has2 and not has4: return "pure_3"
    if has3 and has4 and not has2: return "mixed_3_4plus"
    if has2 and (has3 or has4): return "mixed_2_plus"
    if has4 and not has2 and not has3: return "pure_O"
    return "other"

def main():
    t0 = time.time()
    D = json.load(open(f"{OUT}/horse_rows_20261214.json"))
    feats29 = D["features"]
    age_i = feats29.index("age")
    last5_i = feats29.index("last5_fin_mean")
    sled_i = feats29.index("sled_weight")

    uni = json.load(open(f"{OUT}/races_unified_20261214.json"))

    # Walk history strictly by date (identical to banma_age_models/scripts/01_build_dataset.py)
    hist = defaultdict(list)
    class_hist = {}
    extras_map = {}
    bydate = defaultdict(list)
    for r in uni:
        bydate[r["date"]].append(r)

    for date in sorted(bydate):
        pending = []
        for race in bydate[date]:
            starters = [h for h in race["horses"] if h.get("starter")]
            for h in starters:
                key = h["key"]
                H = hist[key]
                last = H[-1] if H else None
                form_last1 = last["nf"] if last and last["nf"] is not None else None
                t3s = 0
                if H:
                    for x in reversed(H):
                        if x["top3"]: t3s += 1
                        else: break
                prev_c = class_hist.get(key)
                class_up = class_down = None
                if prev_c and race.get("ctype") and prev_c[1] == race.get("ctype") and prev_c[2] is not None and race.get("cval") is not None:
                    if race["cval"] < prev_c[2]:
                        class_up, class_down = 1.0, 0.0
                    elif race["cval"] > prev_c[2]:
                        class_up, class_down = 0.0, 1.0
                    else:
                        class_up, class_down = 0.0, 0.0
                extras_map[(race["rid"], int(h["no"]))] = dict(
                    form_last1=form_last1,
                    top3_streak=float(t3s),
                    class_up=class_up,
                    class_down=class_down,
                )
            pending.append((race, starters))
        for race, starters in pending:
            n = max(len(starters), 1)
            for h in starters:
                dnf = h.get("status") in ("did_not_finish", "disqualified") or h.get("finish") is None
                fin = None if dnf else h.get("finish")
                if dnf:
                    nf = None; top3 = False
                else:
                    nf = (n - fin) / (n - 1) if n > 1 else 1.0
                    top3 = fin is not None and fin <= 3
                hist[h["key"]].append(dict(date=date, nf=nf, top3=top3, dnf=dnf))
                class_hist[h["key"]] = (date, race.get("ctype"), race.get("cval"))

    # Layer map: existing race_index.csv for <=2026-11-07, races_pre.csv for >=2026-11-08
    layer_of = {}
    for row in csv.DictReader(open("/workspace/banma_age_models/outputs/race_index.csv")):
        layer_of[row["rid"]] = row["layer"]
    rp = pd.read_csv(f"{DS}/races_pre.csv")
    for _, row in rp[rp["date"] >= "2026-11-08"].iterrows():
        layer_of[row["rid"]] = row["layer"]

    # Assemble horse rows
    race_ages = defaultdict(list)
    tmp = []
    for r in D["rows"]:
        x = [np.nan if v is None else float(v) for v in r["x"]]
        race_ages[r["rid"]].append(x[age_i] if not np.isnan(x[age_i]) else None)
        tmp.append((r, x))
    race_sub = {rid: subtype_of(ages) for rid, ages in race_ages.items()}

    n = len(tmp)
    X29 = np.zeros((n, len(feats29)), dtype=float)
    Xex = np.full((n, 7), np.nan, dtype=float)
    rid_arr = []
    date_arr = []
    sub_arr = []
    layer_arr = []
    u_arr = np.zeros(n, dtype=int)
    mem_arr = np.zeros(n, dtype=int)
    hs_arr = np.zeros(n, dtype=float)
    m_arr = np.full(n, np.nan, dtype=float)
    y_arr = np.full(n, np.nan, dtype=float)
    fin_arr = np.full(n, np.nan, dtype=float)

    by_rid = defaultdict(list)
    for i, (r, x) in enumerate(tmp):
        rid = r["rid"]; u = int(r["u"])
        sub = race_sub[rid]
        layer = layer_of.get(rid, "warm")
        ex = extras_map.get((rid, u), {})
        last5 = x[last5_i]
        fl1 = ex.get("form_last1")
        if fl1 is not None: fl1 = float(fl1)
        fslope = (fl1 - last5) if (fl1 is not None and not np.isnan(last5)) else np.nan
        cu = ex.get("class_up")
        cd = ex.get("class_down")
        moist = r["m"]
        wet = moist is not None and moist >= 1.8
        wet_x = np.nan if cu is None else (1.0 if (wet and cu == 1.0) else 0.0)

        X29[i] = x
        Xex[i, 0] = np.nan if fl1 is None else fl1
        Xex[i, 1] = fslope
        Xex[i, 2] = ex.get("top3_streak", 0.0)
        Xex[i, 3] = np.nan if cu is None else float(cu)
        Xex[i, 4] = np.nan if cd is None else float(cd)
        Xex[i, 5] = wet_x

        rid_arr.append(rid); date_arr.append(r["d"]); sub_arr.append(sub); layer_arr.append(layer)
        u_arr[i] = u; mem_arr[i] = int(r["mem"]); hs_arr[i] = float(r["hs"] if r["hs"] is not None else 0.0)
        m_arr[i] = np.nan if moist is None else float(moist)
        y_arr[i] = np.nan if r["y"] is None else float(r["y"])
        fin_arr[i] = np.nan if r["fin"] is None else float(r["fin"])
        by_rid[rid].append(i)

    # sled_rel_band (col 6 of Xex)
    for rid, idxs in by_rid.items():
        bands = defaultdict(list)
        for i in idxs:
            a = X29[i, age_i]
            b = "unk" if np.isnan(a) else ("Y" if a <= 3 else "O")
            sl = X29[i, sled_i]
            if not np.isnan(sl): bands[b].append(sl)
        means = {b: float(np.mean(vs)) for b, vs in bands.items() if vs}
        for i in idxs:
            a = X29[i, age_i]
            b = "unk" if np.isnan(a) else ("Y" if a <= 3 else "O")
            sl = X29[i, sled_i]
            if b in means and not np.isnan(sl):
                Xex[i, 6] = float(sl - means[b])

    rid_arr = np.array(rid_arr)
    date_arr = np.array(date_arr)
    sub_arr = np.array(sub_arr)
    layer_arr = np.array(layer_arr)

    # Verify X29 & Xex on <=2026-11-07 against existing horse_arrays.npz
    old_a = np.load("/workspace/banma_age_models/outputs/horse_arrays.npz")
    n_old = len(old_a["y"])
    def maxdiff_nan(a, b):
        m = np.isfinite(a) & np.isfinite(b)
        nan_mm = int((np.isnan(a) != np.isnan(b)).sum())
        return float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0, nan_mm
    d29, mm29 = maxdiff_nan(X29[:n_old], old_a["X29"])
    dex, mmex = maxdiff_nan(Xex[:n_old], old_a["Xex"])
    print(f"Verify <=11/07 (n={n_old}): X29 maxdiff={d29:.3e} nan_mm={mm29}, Xex maxdiff={dex:.3e} nan_mm={mmex}", flush=True)

    # Moisture sources: OWN, LAG, S2_raw, S2_eff
    off = {}
    for row in csv.DictReader(open("/workspace/banma_moisture_review/work/races_moisture.csv")):
        try: off[f"{row['date'].replace('-','')}-R{int(row['race_no']):02d}"] = float(row["moisture"])
        except (TypeError, ValueError): pass
    mo_df = pd.read_csv(f"{DS}/race_moisture_official.csv")
    for _, row in mo_df[mo_df["date"] >= "2026-11-08"].iterrows():
        if pd.notna(row["official_moisture_pct"]):
            off[row["rid"]] = float(row["official_moisture_pct"])
    OWN = np.array([off.get(r, np.nan) for r in rid_arr], dtype=float)
    LAG = m_arr.copy()
    OWNTR = np.where(np.isfinite(OWN), OWN, LAG)

    # S2: <=11/07 from moisture_sources.npz, >=11/08 from race_level_live_20261108_1214.csv['s2_eff']
    old_ms = np.load("/workspace/banma_heavy_track/explore_loop_20261201/outputs/moisture_sources.npz")
    S2_raw = np.full(n, np.nan, dtype=float)
    S2_raw[:n_old] = old_ms["S2"]
    live_df = pd.read_csv("/home/workdir/banma-hyo/validations/losing_streak_20261215/outputs/race_level_live_20261108_1214.csv")
    s2_live_map = dict(zip(live_df["rid"], live_df["s2_eff"]))
    for i in range(n_old, n):
        v = s2_live_map.get(rid_arr[i], np.nan)
        if pd.notna(v): S2_raw[i] = float(v)
    S2_eff = np.where(np.isfinite(S2_raw), S2_raw, LAG)

    # Daily walk-forward ridge (N, R, H) - exact production algorithm
    days = sorted(set(date_arr.tolist()))
    di = {d: i for i, d in enumerate(days)}
    DN = np.array([di[d] for d in date_arr])
    X = np.hstack([X29, Xex])
    thr, lam, heavy, rl = 1.8, 0.92, 3.0, 1.0
    ok = np.isfinite(y_arr)
    is_y = np.isin(sub_arr, list(Y_SUBS))
    tr = is_y & ok
    pred = layer_arr == "Y"
    Xi = np.hstack([X, X * (OWNTR >= heavy)[:, None]])

    R = {k: np.full(n, np.nan) for k in "NRH"}
    nfit = {k: 0 for k in "NRH"}
    viol = 0
    ntrain = {}
    with np.errstate(all="ignore"):
        for i in range(len(days)):
            cur = (DN == i) & pred
            if not np.any(cur): continue
            past = tr & (DN < i)
            viol = max(viol, int((DN[past] >= i).sum()))
            if len(np.unique(DN[past])) < B.WARM: continue
            w = lam ** (i - 1 - DN).astype(float)
            ntrain[days[i]] = int(past.sum())
            mn = B.fit_ridge(X[past], y_arr[past], w[past], lam=rl)
            if mn is None: continue
            R["N"][cur] = B.apply(mn, X[cur]); nfit["N"] += 1
            pr = past & (OWNTR >= thr)
            if len(np.unique(DN[pr])) >= B.WARM:
                mr = B.fit_ridge(X[pr], y_arr[pr], w[pr], lam=rl)
                if mr is not None: R["R"][cur] = B.apply(mr, X[cur]); nfit["R"] += 1
            if len(np.unique(DN[past & (OWNTR >= heavy)])) >= B.WARM:
                mh = B.fit_ridge(Xi[past], y_arr[past], w[past], lam=rl)
                if mh is not None: R["H"][cur] = B.apply(mh, np.hstack([X[cur], X[cur]])); nfit["H"] += 1

    # Compare vs /workspace/banma_moisture_4band/outputs/comp_Y.npz on <=11/07
    z = np.load("/workspace/banma_moisture_4band/outputs/comp_Y.npz")
    cmp_info = {}
    for k in "NRH":
        d, mm = maxdiff_nan(R[k][:n_old], z[k])
        cmp_info[k] = dict(maxdiff=d, nan_mm=mm)
        print(f"Compare Y {k} vs prod comp_Y (<=11/07): maxdiff={d:.3e}, nan_mm={mm}", flush=True)

    np.savez_compressed(
        f"{OUT}/y_data_and_raw_20261214.npz",
        N=R["N"], R=R["R"], H=R["H"],
        rid=rid_arr, date=date_arr, layer=layer_arr, subtype=sub_arr,
        u=u_arr, mem=mem_arr, hs=hs_arr, fin=fin_arr,
        class_up=Xex[:, 3], LAG=LAG, OWN=OWN, S2_raw=S2_raw, S2_eff=S2_eff,
    )
    info = dict(
        n_rows=n, n_old=n_old, data_last_date=str(days[-1]),
        fitted_days=nfit, train_rows_on_or_after_pred_day=viol,
        ntrain_first=list(ntrain.items())[0], ntrain_last=list(ntrain.items())[-1],
        cmp_vs_comp_Y_le1107=cmp_info,
        X29_le1107_maxdiff=d29, Xex_le1107_maxdiff=dex,
        secs=round(time.time() - t0, 1)
    )
    json.dump(info, open(f"{OUT}/y_walk_info_20261214.json", "w"), indent=1)
    print(f"Done Y walk-forward in {time.time()-t0:.1f}s, viol={viol}, nfit={nfit}", flush=True)

if __name__ == "__main__":
    main()
