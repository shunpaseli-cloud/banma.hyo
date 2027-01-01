#!/usr/bin/env python3
"""Build Y (<=3yo) 36 features + moisture sources through 2026-12-21 and run daily walk-forward ridge (N/R/H)
saving per-feature contributions C_H[row, 36] for Y heavy-int OAT variants (#625 and top-10 + all 144).
Also supports --scramble (2025-01-01+ finish/y permutation) for time-leak check.
Strictly read-only on all upstream/production files."""
import sys, os, csv, json, time
from collections import defaultdict
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")

import numpy as np
import pandas as pd
import engine_base as B

EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
LIVE = "/home/workdir/banma-hyo/validations/losing_streak_20261215/outputs/race_level_live_20261108_1214.csv"
OUT = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/work"
Y_SUBS = ("pure_2", "pure_3", "mixed_3_4plus")
SCR_FROM = "2025-01-01"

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

def build_features():
    D = json.load(open(f"{EXT}/horse_rows_ext.json"))
    feats29 = D["features"]
    age_i = feats29.index("age")
    last5_i = feats29.index("last5_fin_mean")
    sled_i = feats29.index("sled_weight")
    uni = json.load(open(f"{EXT}/races_unified_ext.json"))
    canon = json.load(open(f"{EXT}/canonical_races_ext.json"))
    layers_new = json.load(open(f"{EXT}/layers_new.json"))

    # Extras strictly point-in-time by date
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
                    form_last1=form_last1, top3_streak=float(t3s),
                    class_up=class_up, class_down=class_down,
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

    # Layer map: <=11/07 race_index.csv, 11/08..12/14 races_pre.csv, 12/19..12/21 layers_new.json
    layer_of = {}
    for row in csv.DictReader(open("/workspace/banma_age_models/outputs/race_index.csv")):
        layer_of[row["rid"]] = row["layer"]
    rp = pd.read_csv(f"{DS}/races_pre.csv")
    for _, row in rp[rp["date"] >= "2026-11-08"].iterrows():
        layer_of[row["rid"]] = row["layer"]
    layer_of.update(layers_new)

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
    rid_arr, date_arr, sub_arr, layer_arr = [], [], [], []
    u_arr = np.zeros(n, dtype=int)
    mem_arr = np.zeros(n, dtype=int)
    hs_arr = np.zeros(n, dtype=float)
    m_arr = np.full(n, np.nan, dtype=float)
    y_arr = np.full(n, np.nan, dtype=float)
    fin_arr = np.full(n, np.nan, dtype=float)
    by_rid = defaultdict(list)

    for i, (r, x) in enumerate(tmp):
        rid = r["rid"]; u = int(r["u"])
        ex = extras_map.get((rid, u), {})
        last5 = x[last5_i]
        fl1 = ex.get("form_last1")
        if fl1 is not None: fl1 = float(fl1)
        fslope = (fl1 - last5) if (fl1 is not None and not np.isnan(last5)) else np.nan
        cu = ex.get("class_up"); cd = ex.get("class_down")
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
        rid_arr.append(rid); date_arr.append(r["d"]); sub_arr.append(race_sub[rid]); layer_arr.append(layer_of.get(rid, "warm"))
        u_arr[i] = u; mem_arr[i] = int(r["mem"]); hs_arr[i] = float(r["hs"] if r["hs"] is not None else 0.0)
        m_arr[i] = np.nan if moist is None else float(moist)
        y_arr[i] = np.nan if r["y"] is None else float(r["y"])
        fin_arr[i] = np.nan if r["fin"] is None else float(r["fin"])
        by_rid[rid].append(i)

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

    rid_arr = np.array(rid_arr); date_arr = np.array(date_arr)
    sub_arr = np.array(sub_arr); layer_arr = np.array(layer_arr)

    # Moisture sources: OWN, LAG, S2_raw, S2_eff
    off = {}
    for row in csv.DictReader(open("/workspace/banma_moisture_review/work/races_moisture.csv")):
        try: off[f"{row['date'].replace('-','')}-R{int(row['race_no']):02d}"] = float(row["moisture"])
        except (TypeError, ValueError): pass
    mo_df = pd.read_csv(f"{DS}/race_moisture_official.csv")
    for _, row in mo_df[mo_df["date"] >= "2026-11-08"].iterrows():
        if pd.notna(row["official_moisture_pct"]):
            off[row["rid"]] = float(row["official_moisture_pct"])
    for r in canon:
        if r["date"] >= "2026-12-19" and r["moisture"] is not None:
            off[r["race_id"]] = float(r["moisture"])

    OWN = np.array([off.get(r, np.nan) for r in rid_arr], dtype=float)
    LAG = m_arr.copy()
    OWNTR = np.where(np.isfinite(OWN), OWN, LAG)

    old_ms = np.load("/workspace/banma_heavy_track/explore_loop_20261201/outputs/moisture_sources.npz")
    n_old = len(old_ms["S2"])
    S2_raw = np.full(n, np.nan, dtype=float)
    S2_raw[:n_old] = old_ms["S2"]
    live_df = pd.read_csv(LIVE)
    s2_live_map = dict(zip(live_df["rid"], live_df["s2_eff"]))
    for i in range(n_old, n):
        v = s2_live_map.get(rid_arr[i], np.nan)
        if pd.notna(v): S2_raw[i] = float(v)
    # 12/20 stage1 from moisture_prediction_log.json (S2 not yet available prestart -> NaN, S2_eff falls back to LAG / stage1)
    S2_eff = np.where(np.isfinite(S2_raw), S2_raw, LAG)

    # Verify exact match vs <=2026-12-14 y_features_20261214.npz
    ref = np.load("/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs/y_features_20261214.npz", allow_pickle=True)
    n14 = len(ref["rid"])
    assert (rid_arr[:n14] == ref["rid"]).all() and (u_arr[:n14] == ref["u"]).all()
    for name, a, b in [("X29", X29[:n14], ref["X29"]), ("Xex", Xex[:n14], ref["Xex"]), ("LAG", LAG[:n14], ref["LAG"]), ("S2_eff", S2_eff[:n14], ref["S2_eff"])]:
        m = np.isfinite(a) & np.isfinite(b)
        d = float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0
        mm = int((np.isnan(a) != np.isnan(b)).sum())
        print(f"Verify <=12/14 {name}: maxdiff={d:.3e}, nan_mm={mm}", flush=True)
        assert d < 1e-12 and mm == 0

    feat_names = feats29 + ["form_last1", "form_slope", "top3_streak", "class_up", "class_down", "wet_x_class_up", "sled_rel_band"]
    return dict(X29=X29, Xex=Xex, y=y_arr, fin=fin_arr, rid=rid_arr, date=date_arr,
                subtype=sub_arr, layer=layer_arr, u=u_arr, mem=mem_arr, hs=hs_arr,
                m=m_arr, OWN=OWN, LAG=LAG, OWNTR=OWNTR, S2_raw=S2_raw, S2_eff=S2_eff,
                feat_names=np.array(feat_names))

def walk_contrib(F, scramble=False):
    X = np.hstack([F["X29"], F["Xex"]])
    date = F["date"]; y_arr = F["y"].copy(); fin = F["fin"].copy()
    if scramble:
        rng = np.random.default_rng(20261206)
        idx = defaultdict(list)
        for i, r in enumerate(F["rid"]): idx[r].append(i)
        late = sorted(r for r in idx if date[idx[r][0]] >= SCR_FROM)
        for r in late:
            ix = np.array(idx[r]); p = rng.permutation(len(ix))
            fin[ix] = fin[ix][p]; y_arr[ix] = y_arr[ix][p]
    days = sorted(set(date.tolist())); di = {d: i for i, d in enumerate(days)}
    DN = np.array([di[d] for d in date])
    thr, lam, heavy, rl = 1.8, 0.92, 3.0, 1.0
    ok = np.isfinite(y_arr); tr = np.isin(F["subtype"], list(Y_SUBS)) & ok
    pred = F["layer"] == "Y"
    OWNTR = F["OWNTR"]; Xi = np.hstack([X, X * (OWNTR >= heavy)[:, None]])
    n = len(date); nf = X.shape[1]
    R = {k: np.full(n, np.nan) for k in "NRH"}
    CH = np.full((n, nf), np.nan, dtype=np.float32)
    IH = np.full(n, np.nan, dtype=np.float64)
    viol = 0
    with np.errstate(all="ignore"):
        for i in range(len(days)):
            cur = (DN == i) & pred
            if not np.any(cur): continue
            past = tr & (DN < i)
            viol = max(viol, int((DN[past] >= i).sum()))
            if len(np.unique(DN[past])) < B.WARM: continue
            w = lam ** (i - 1 - DN).astype(float)
            mn = B.fit_ridge(X[past], y_arr[past], w[past], lam=rl)
            if mn is None: continue
            R["N"][cur] = B.apply(mn, X[cur])
            pr = past & (OWNTR >= thr)
            if len(np.unique(DN[pr])) >= B.WARM:
                mr = B.fit_ridge(X[pr], y_arr[pr], w[pr], lam=rl)
                if mr is not None: R["R"][cur] = B.apply(mr, X[cur])
            if len(np.unique(DN[past & (OWNTR >= heavy)])) >= B.WARM:
                mh = B.fit_ridge(Xi[past], y_arr[past], w[past], lam=rl)
                if mh is not None:
                    Xc2 = np.hstack([X[cur], X[cur]])
                    R["H"][cur] = B.apply(mh, Xc2)
                    _, mu, sd, b = mh
                    Z = (np.where(np.isnan(Xc2), mu, Xc2) - mu) / np.maximum(sd, 1e-9)
                    CH[cur] = (Z[:, :nf] * b[1:nf + 1] + Z[:, nf:] * b[nf + 1:]).astype(np.float32)
                    IH[cur] = b[0]
    return R, CH, IH, viol

def main():
    t0 = time.time()
    F = build_features()
    print(f"Built features in {time.time()-t0:.1f}s, n={len(F['rid'])}", flush=True)
    t1 = time.time()
    R, CH, IH, viol = walk_contrib(F, scramble=False)
    print(f"Walk normal done in {time.time()-t1:.1f}s, viol={viol}", flush=True)

    # Verify reconstruction: IH + sum(CH) == R["H"] and match <=12/14 y_data_and_raw_20261214.npz
    recon = IH + np.nansum(CH.astype(float), axis=1)
    m = np.isfinite(R["H"])
    rec_diff = float(np.max(np.abs(recon[m] - R["H"][m])))
    print(f"Verify H recon (IH + sum CH vs H): maxdiff={rec_diff:.3e}", flush=True)
    assert rec_diff < 1e-6

    refY = np.load("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/y_data_and_raw_20261214.npz", allow_pickle=True)
    n14 = len(refY["rid"])
    for k in "NRH":
        mk = np.isfinite(R[k][:n14]) & np.isfinite(refY[k])
        dk = float(np.max(np.abs(R[k][:n14][mk] - refY[k][mk])))
        mmk = int((np.isnan(R[k][:n14]) != np.isnan(refY[k])).sum())
        print(f"Verify <=12/14 raw {k} vs replay: maxdiff={dk:.3e}, nan_mm={mmk}", flush=True)
        assert dk < 1e-12 and mmk == 0

    t2 = time.time()
    Rs, CHs, IHs, viols = walk_contrib(F, scramble=True)
    print(f"Walk scramble done in {time.time()-t2:.1f}s, viol={viols}", flush=True)

    # Time leak check: pre-2025 predictions & CH must be bit-identical
    pre = F["date"] < SCR_FROM
    leak = {}
    for k in "NRH":
        mp = pre & np.isfinite(R[k])
        leak[f"raw_{k}_pre2025_maxdiff"] = float(np.max(np.abs(R[k][mp] - Rs[k][mp])))
        leak[f"raw_{k}_pre2025_nan_mm"] = int((np.isnan(R[k][pre]) != np.isnan(Rs[k][pre])).sum())
    mp = pre & np.isfinite(IH)
    leak["CH_pre2025_maxdiff"] = float(np.max(np.abs(CH[mp] - CHs[mp])))
    leak["IH_pre2025_maxdiff"] = float(np.max(np.abs(IH[mp] - IHs[mp])))
    post = (F["date"] >= SCR_FROM) & (F["date"] <= "2026-12-19") & np.isfinite(R["H"])
    leak["raw_H_post2025_maxdiff"] = float(np.max(np.abs(R["H"][post] - Rs["H"][post])))
    leak["train_rows_on_or_after_pred_day"] = int(viol)
    print("LEAK CHECK:", json.dumps(leak), flush=True)
    json.dump(leak, open("/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/outputs/leak_check.json", "w"), indent=1)

    np.savez_compressed(
        f"{OUT}/y_walk_ext_20261221.npz",
        N=R["N"], R=R["R"], H=R["H"], CH=CH, IH=IH,
        rid=F["rid"], date=F["date"], layer=F["layer"], subtype=F["subtype"],
        u=F["u"], mem=F["mem"], hs=F["hs"], fin=F["fin"],
        class_up=F["Xex"][:, 3], LAG=F["LAG"], OWN=F["OWN"], S2_raw=F["S2_raw"], S2_eff=F["S2_eff"],
        feat_names=F["feat_names"],
    )
    print(f"Saved {OUT}/y_walk_ext_20261221.npz (total {time.time()-t0:.1f}s)", flush=True)

if __name__ == "__main__":
    main()
