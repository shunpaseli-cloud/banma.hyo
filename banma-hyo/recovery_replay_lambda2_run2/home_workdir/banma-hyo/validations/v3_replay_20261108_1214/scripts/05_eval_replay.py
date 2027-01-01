#!/usr/bin/env python3
"""Step 5: Evaluate v3 vs SEL_PICK (O_H50) on <=2026-11-07 (consistency check) and 2026-11-08..12-14 / 2026-11-21..12-14."""
import json, math, itertools
from collections import defaultdict
import numpy as np
import pandas as pd

OUT = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit"
STAKE = 600
SEED = 20261206
NB = 1000
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)

_C = {n: np.array(list(itertools.combinations(range(n), 3))) for n in range(3, 17)}
_PERM = list(itertools.permutations(range(3)))

def plbox(u):
    p = np.exp(u - u.max()); p /= p.sum()
    C = _C[len(u)]; t = np.zeros(len(C))
    for a, b, c in _PERM:
        pa, pb, pc = p[C[:, a]], p[C[:, b]], p[C[:, c]]
        t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
    return C[int(np.argmax(t))]

def composite(hits, roi_pct):
    return float(hits) + 0.5 * float(roi_pct)

def block_bootstrap(dates, hb, ha, pb, pa, seed=SEED, nb=NB):
    days = sorted(set(dates))
    di = {d: k for k, d in enumerate(days)}
    G = np.zeros((len(days), 5))
    for d, x1, x2, y1, y2 in zip(dates, hb, ha, pb, pa):
        G[di[d]] += (1, x1, x2, y1, y2)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(G), (nb, len(G)))
    S = G[idx].sum(1)
    dh = S[:, 2] - S[:, 1]
    droi = (S[:, 4] - S[:, 3]) / (S[:, 0] * STAKE) * 100.0
    return dict(
        days=len(days),
        diff_hits=int(G[:, 2].sum() - G[:, 1].sum()),
        diff_hits_ci95=[float(np.percentile(dh, 2.5)), float(np.percentile(dh, 97.5))],
        p_one_sided_hits=float((dh <= 0).mean()),
        diff_roi_pt=float((G[:, 4].sum() - G[:, 3].sum()) / (G[:, 0].sum() * STAKE) * 100.0),
        diff_roi_ci95=[float(np.percentile(droi, 2.5)), float(np.percentile(droi, 97.5))],
    )

def main():
    # 1. Load Y walk-forward arrays
    Y = np.load(f"{OUT}/y_data_and_raw_20261214.npz", allow_pickle=True)
    rid_y = Y["rid"]; date_y = Y["date"]; layer_y = Y["layer"]
    u_y = Y["u"]; mem_y = Y["mem"]; hs_y = Y["hs"]; cu_y = Y["class_up"]
    LAG_y = Y["LAG"]; S2_eff_y = Y["S2_eff"]; S2_raw_y = Y["S2_raw"]
    rawN, rawR, rawH = Y["N"], Y["R"], Y["H"]

    # Group horse rows by rid
    by_rid = defaultdict(list)
    for i, r in enumerate(rid_y):
        by_rid[r].append(i)
    by_rid = {r: np.array(ix, dtype=int) for r, ix in by_rid.items()}

    # 2. Load O walk-forward scores
    O_scores = json.load(open(f"{OUT}/o_scores_20261214.json"))

    # 3. Compute within-race z_class_up for every race (identical to kit F.z)
    z_cu = np.zeros(len(rid_y), dtype=float)
    for r, ix in by_rid.items():
        x = cu_y[ix]
        ok = np.isfinite(x)
        if ok.sum() < 2: continue
        m = x[ok].mean(); sd = x[ok].std()
        if sd > 0:
            z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)

    # 4. Build pred_prevday_moisture (yhat) for all races 2023-01-02..2026-12-14
    kit_races = pd.read_csv(f"{KIT}/races.csv")
    yhat_map = dict(zip(kit_races["rid"], kit_races["pred_prevday_moisture"].astype(float)))

    # For >= 2026-11-08: compute L from race_moisture_official.csv, P0 from weather_daily / band_prevday / 0.0
    rp = pd.read_csv(f"{DS}/races_pre.csv")
    mo = pd.read_csv(f"{DS}/race_moisture_official.csv")
    df_m = rp[["rid", "date", "race_no", "layer"]].merge(mo[["rid", "official_moisture_pct"]], on="rid", how="left")
    last_by_day = df_m.sort_values(["date", "race_no"]).groupby("date")["official_moisture_pct"].last()
    all_days = list(last_by_day.index)
    prev_L = {all_days[i]: float(last_by_day.iloc[i - 1]) for i in range(1, len(all_days))}

    W_prev = json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
    bp_json = json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]

    p0_source = {}
    for _, row in df_m[df_m["date"] >= "2026-11-08"].iterrows():
        d = row["date"]; rid = row["rid"]
        L = prev_L[d]
        if d in W_prev:
            p0 = float(W_prev[d]["precipitation_sum"]); src = "openmeteo_prevrun_d1_cache"
        elif d in bp_json:
            p0 = float(bp_json[d]["P0_mm"]); src = "band_prevday_json"
        else:
            p0 = 0.0; src = "assumed_0_rate_limit"
        yhat_map[rid] = round(COEF[0] + COEF[1] * L + COEF[2] * math.log1p(p0), 4)
        p0_source[d] = (L, p0, yhat_map[rid], src)

    # 5. Payouts and actual top3 for all races
    # <= 2026-11-07 from kit/payouts.csv and kit/races.csv; >= 2026-11-08 from labels_trifecta_payouts_kitformat.csv & labels_results_race.csv
    pay_map = defaultdict(dict)  # rid -> {frozenset(combo): yen}
    lpk = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv")
    for _, row in lpk.iterrows():
        cs = frozenset(int(x) for x in str(row["combo_set"]).split("-"))
        pay_map[row["rid"]][cs] = pay_map[row["rid"]].get(cs, 0) + int(row["yen_per_100"])

    # Also build kit race set for exact <=11/07 consistency check (3,175 con races, 3,576? sel races)
    kit_rids_con = set(kit_races[kit_races["period"] == "con"]["rid"])
    kit_rids_sel = set(kit_races[kit_races["period"] == "sel"]["rid"])
    kit_layer = dict(zip(kit_races["rid"], kit_races["layer"]))
    kit_date = dict(zip(kit_races["rid"], kit_races["date"]))

    # 6. Compute exact selection-period SCALE and SD constants (identical to 03_overlay_lib.py & kit/eval.py)
    # Y: S0 = max(raw_S2, 0.001) - streak_pen on selection Y races
    def y_raw_vec(use_s2=True, s2_arr=S2_eff_y):
        raw = rawN.copy()
        rc = (LAG_y >= 1.8) & np.isfinite(rawR)
        raw[rc] = rawR[rc]
        if use_s2:
            hc = (s2_arr >= 3.0) & np.isfinite(rawH)
            raw[hc] = rawH[hc]
        return raw

    raw_s2_base = y_raw_vec(True, S2_eff_y)
    S0_y = np.maximum(raw_s2_base, 0.001) - np.where(mem_y == 1, 0.0, 0.05 * np.minimum(hs_y, 3.0))

    sel_y_rids = [r for r in kit_races[(kit_races["period"] == "sel") & (kit_races["layer"] == "Y")]["rid"]]
    SCALE_Y = float(np.median([np.std(S0_y[by_rid[r]]) for r in sel_y_rids]))
    sel_y_rows = np.concatenate([by_rid[r] for r in sel_y_rids])
    SD_Y = float(np.std(z_cu[sel_y_rows]))

    sel_o_rids = [r for r in kit_races[(kit_races["period"] == "sel") & (kit_races["layer"] == "O_normal")]["rid"]]
    SCALE_O = float(np.median([np.std([O_scores["PROD"][r][str(int(u))] for u in u_y[by_rid[r]]]) for r in sel_o_rids]))
    sel_o_rows = np.concatenate([by_rid[r] for r in sel_o_rids])
    SD_O = float(np.std(z_cu[sel_o_rows]))
    print(f"Selection constants: SCALE_Y={SCALE_Y:.6f}, SD_Y={SD_Y:.6f}, SCALE_O={SCALE_O:.6f}, SD_O={SD_O:.6f}")

    # Helper to score a single race for Y, O_normal, O_graded
    def score_Y(rid, raw_vec, yh_override=None):
        ix = by_rid[rid]
        raw = raw_vec[ix]
        S = np.maximum(raw, 0.001) - np.where(mem_y[ix] == 1, 0.0, 0.05 * np.minimum(hs_y[ix], 3.0))
        yh = yhat_map.get(rid, np.nan) if yh_override is None else yh_override
        if np.isfinite(yh) and yh >= 2.7:
            S = S + 0.5 * SCALE_Y * z_cu[ix] / SD_Y
        S = np.where(np.isnan(S), 0.0, S)
        u = u_y[ix]; mem = mem_y[ix]
        o = np.lexsort((u, -S))
        if np.any(mem == 1):
            o = np.array([k for k in o if mem[k] == 1] + [k for k in o if mem[k] != 1])
        return frozenset(int(u[k]) for k in o[:3])

    def score_O(rid, variant="PROD"):
        ix = by_rid[rid]
        u = u_y[ix]
        base = np.array([O_scores[variant][rid][str(int(uu))] for uu in u], dtype=float)
        yh = yhat_map.get(rid, np.nan)
        w = 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)
        sc = base - w * SCALE_O * z_cu[ix] / SD_O
        b = plbox(sc)
        return frozenset(int(u[k]) for k in b)

    # 7. MANDATORY CONSISTENCY CHECK on 2025-01-01..2026-11-07 (3,175R)
    raw_s2 = y_raw_vec(True, S2_eff_y)
    raw_nos2 = y_raw_vec(False)
    raw_s2_strict = y_raw_vec(True, S2_raw_y)  # NaN -> does not trigger H

    def eval_rids(rids, layer_lookup, y_raw_arr, o_variant, graded_boxes=None, yh_overrides=None):
        rows = []
        for rid in rids:
            L = layer_lookup[rid]
            if L == "Y":
                yh_ov = yh_overrides.get(rid) if yh_overrides else None
                box = score_Y(rid, y_raw_arr, yh_override=yh_ov)
            elif L == "O_normal":
                box = score_O(rid, o_variant)
            elif L == "O_graded":
                if graded_boxes and rid in graded_boxes:
                    box = graded_boxes[rid]
                else:
                    # <=11/07 use kit prod_hit / prod_pay directly
                    box = None
            if box is not None:
                pay = int(pay_map[rid].get(box, 0))
                hit = 1 if pay > 0 else 0
            else:
                kr = kit_races_idx.loc[rid]
                hit = int(kr["prod_hit"]); pay = int(kr["prod_pay"])
            rows.append(dict(rid=rid, layer=L, box=box, hit=hit, pay=pay))
        return rows

    kit_races_idx = kit_races.set_index("rid")
    con_rids = list(kit_races[kit_races["period"] == "con"]["rid"])

    def summarize(rows):
        out = {}
        for L in ("Y", "O_normal", "O_graded", "ALL"):
            sub = rows if L == "ALL" else [r for r in rows if r["layer"] == L]
            n = len(sub); h = sum(r["hit"] for r in sub); p = sum(r["pay"] for r in sub)
            roi = (p / (n * STAKE) * 100.0) if n else 0.0
            hr = (h / n * 100.0) if n else 0.0
            out[L] = dict(races=n, hits=h, hit_rate_pct=round(hr, 4), pay=p, stake=n * STAKE,
                          roi_pct=round(roi, 4), composite=round(composite(h, roi), 3))
        return out

    con_v3 = eval_rids(con_rids, kit_layer, raw_s2, "PROD")
    con_sel = eval_rids(con_rids, kit_layer, raw_s2, "O_H50")
    con_v3_nos2 = eval_rids(con_rids, kit_layer, raw_nos2, "PROD")
    cons = dict(
        v3_s2=summarize(con_v3),
        sel_pick_s2=summarize(con_sel),
        v3_nos2=summarize(con_v3_nos2),
    )
    json.dump(cons, open(f"{OUT}/consistency_le1107.json", "w"), indent=2)
    print("\n=== CONSISTENCY CHECK (2025-01-01..2026-11-07, 3,175R) ===")
    for k, v in cons.items():
        print(f"  {k}: ALL={v['ALL']['hits']} ({v['Y']['hits']}/{v['O_normal']['hits']}/{v['O_graded']['hits']}), ROI={v['ALL']['roi_pct']:.2f}%, comp={v['ALL']['composite']:.3f}")

    # 8. EVALUATE 2026-11-08..2026-12-14 (192R) and 2026-11-21..2026-12-14 (144R)
    rp_new = rp[rp["date"] >= "2026-11-08"].sort_values(["date", "race_no"])
    new_rids = list(rp_new["rid"])
    new_layer = dict(zip(rp_new["rid"], rp_new["layer"]))
    new_date = dict(zip(rp_new["rid"], rp_new["date"]))
    # Graded boxes from gradedScoreAge4.js (verified earlier: 20261108-R11=[2,5,9], 20261122-R11=[5,6,8])
    graded_1108_1214 = {"20261108-R11": frozenset([2, 5, 9]), "20261122-R11": frozenset([5, 6, 8])}

    r_v3 = eval_rids(new_rids, new_layer, raw_s2, "PROD", graded_1108_1214)
    r_sel = eval_rids(new_rids, new_layer, raw_s2, "O_H50", graded_1108_1214)
    r_v3_nos2 = eval_rids(new_rids, new_layer, raw_nos2, "PROD", graded_1108_1214)
    r_sel_nos2 = eval_rids(new_rids, new_layer, raw_nos2, "O_H50", graded_1108_1214)
    r_v3_s2strict = eval_rids(new_rids, new_layer, raw_s2_strict, "PROD", graded_1108_1214)

    # Sensitivity: what if 12/05 and 12/06 (where JMA precip > 0) crossed yhat >= 2.7 for Y?
    yh_sens = {rid: 2.75 for rid in new_rids if new_date[rid] in ("2026-12-05", "2026-12-06")}
    r_v3_yhsens = eval_rids(new_rids, new_layer, raw_s2, "PROD", graded_1108_1214, yh_overrides=yh_sens)

    # Live operational baseline from losing_streak_20261215
    live_df = pd.read_csv("/home/workdir/banma-hyo/validations/losing_streak_20261215/outputs/race_level_live_20261108_1214.csv").set_index("rid")
    r_live = [dict(rid=rid, layer=new_layer[rid], box=live_df.loc[rid, "box"],
                   hit=int(live_df.loc[rid, "hit"]), pay=int(live_df.loc[rid, "pay"])) for rid in new_rids]

    def filt(rows, start_d):
        return [r for r in rows if new_date[r["rid"]] >= start_d]

    summary = {}
    for wname, start_d in (("1108_1214", "2026-11-08"), ("1121_1214", "2026-11-21")):
        v3_w = filt(r_v3, start_d); sel_w = filt(r_sel, start_d)
        v3n_w = filt(r_v3_nos2, start_d); seln_w = filt(r_sel_nos2, start_d)
        v3s_w = filt(r_v3_s2strict, start_d); v3y_w = filt(r_v3_yhsens, start_d)
        live_w = filt(r_live, start_d)
        dates_w = [new_date[r["rid"]] for r in v3_w]
        box_diff = [r1["rid"] for r1, r2 in zip(v3_w, sel_w) if r1["box"] != r2["box"]]
        hit_diff = [(r1["rid"], r1["hit"], r2["hit"], r1["pay"], r2["pay"]) for r1, r2 in zip(v3_w, sel_w) if r1["hit"] != r2["hit"]]
        boot = block_bootstrap(dates_w, [r["hit"] for r in v3_w], [r["hit"] for r in sel_w],
                               [r["pay"] for r in v3_w], [r["pay"] for r in sel_w])
        boot_O = block_bootstrap([new_date[r["rid"]] for r in v3_w if r["layer"] == "O_normal"],
                                 [r["hit"] for r in v3_w if r["layer"] == "O_normal"],
                                 [r["hit"] for r in sel_w if r["layer"] == "O_normal"],
                                 [r["pay"] for r in v3_w if r["layer"] == "O_normal"],
                                 [r["pay"] for r in sel_w if r["layer"] == "O_normal"])
        summary[wname] = dict(
            v3_s2=summarize(v3_w),
            sel_pick_s2=summarize(sel_w),
            v3_nos2=summarize(v3n_w),
            sel_pick_nos2=summarize(seln_w),
            v3_s2_strict_no_lag_fb=summarize(v3s_w),
            v3_yhat_1205_1206_ge27=summarize(v3y_w),
            live_operational=summarize(live_w),
            box_diff_count=len(box_diff),
            box_diff_rids=box_diff,
            hit_diff_races=hit_diff,
            bootstrap_all=boot,
            bootstrap_O_normal=boot_O,
        )

    summary["p0_by_date_1108_1214"] = {d: dict(L=v[0], P0=v[1], yhat=v[2], source=v[3]) for d, v in sorted(p0_source.items())}
    json.dump(summary, open(f"{OUT}/replay_summary.json", "w"), indent=2, ensure_ascii=False)

    # Save per-race CSV and daily CSV
    per_race = []
    for i, rid in enumerate(new_rids):
        d = new_date[rid]
        b_v3 = "-".join(str(x) for x in sorted(r_v3[i]["box"]))
        b_sel = "-".join(str(x) for x in sorted(r_sel[i]["box"]))
        b_nos2 = "-".join(str(x) for x in sorted(r_v3_nos2[i]["box"]))
        per_race.append(dict(
            date=d, rid=rid, layer=new_layer[rid], yhat=yhat_map[rid],
            v3_box=b_v3, v3_hit=r_v3[i]["hit"], v3_pay=r_v3[i]["pay"],
            sel_box=b_sel, sel_hit=r_sel[i]["hit"], sel_pay=r_sel[i]["pay"],
            box_changed=int(r_v3[i]["box"] != r_sel[i]["box"]),
            v3_nos2_box=b_nos2, v3_nos2_hit=r_v3_nos2[i]["hit"], v3_nos2_pay=r_v3_nos2[i]["pay"],
            live_box=r_live[i]["box"], live_hit=r_live[i]["hit"], live_pay=r_live[i]["pay"],
        ))
    pr_df = pd.DataFrame(per_race)
    pr_df.to_csv(f"{OUT}/replay_per_race_1108_1214.csv", index=False)

    daily = pr_df.groupby("date").agg(
        races=("rid", "count"),
        v3_hits=("v3_hit", "sum"), v3_pay=("v3_pay", "sum"),
        sel_hits=("sel_hit", "sum"), sel_pay=("sel_pay", "sum"),
        v3_nos2_hits=("v3_nos2_hit", "sum"), v3_nos2_pay=("v3_nos2_pay", "sum"),
        live_hits=("live_hit", "sum"), live_pay=("live_pay", "sum"),
        box_changed=("box_changed", "sum"),
    ).reset_index()
    for p in ("v3", "sel", "v3_nos2", "live"):
        daily[f"{p}_roi_pct"] = (daily[f"{p}_pay"] / (daily["races"] * STAKE) * 100.0).round(2)
    daily.to_csv(f"{OUT}/replay_daily_1108_1214.csv", index=False)

    for wname in ("1108_1214", "1121_1214"):
        s = summary[wname]
        print(f"\n=== WINDOW {wname} ===")
        for m in ("v3_s2", "sel_pick_s2", "v3_nos2", "sel_pick_nos2", "v3_s2_strict_no_lag_fb", "v3_yhat_1205_1206_ge27", "live_operational"):
            a = s[m]["ALL"]; y_ = s[m]["Y"]; o_ = s[m]["O_normal"]; g_ = s[m]["O_graded"]
            print(f"  {m:24s}: ALL={a['hits']:2d}/{a['races']} ({a['hit_rate_pct']:5.2f}%) ROI={a['roi_pct']:6.2f}% comp={a['composite']:6.3f} | Y={y_['hits']}/{y_['races']} ({y_['roi_pct']:5.1f}%) O={o_['hits']}/{o_['races']} ({o_['roi_pct']:5.1f}%) G={g_['hits']}/{g_['races']}")
        print(f"  box_diff_count={s['box_diff_count']}, hit_diff_races={s['hit_diff_races']}")
        print(f"  bootstrap_all={s['bootstrap_all']}")

    print("\n=== DAILY TABLE (11/08..12/14) ===")
    print(daily[["date", "races", "v3_hits", "v3_roi_pct", "sel_hits", "sel_roi_pct", "live_hits", "live_roi_pct", "box_changed"]].to_string(index=False))

if __name__ == "__main__":
    main()
