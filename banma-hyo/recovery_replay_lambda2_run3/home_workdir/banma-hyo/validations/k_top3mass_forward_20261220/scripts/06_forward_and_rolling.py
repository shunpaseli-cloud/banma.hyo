#!/usr/bin/env python3
"""06: reproduce K_top3mass_q60_all, score new unseen 12/19, rolling/period stability 2025-01..2026-12-19,
leak check, and pre-race forward pick log for 12/20-12/21. Read-only on inputs."""
import json, hashlib
import numpy as np, pandas as pd

V = "/home/workdir/banma-hyo/validations"
MY = f"{V}/k_top3mass_forward_20261220"; W = f"{MY}/work"; OUT = f"{MY}/outputs"
RF = f"{V}/roi_filter_selpick_20261220/outputs"
STAKE = 600; SEED = 20261206; NB = 1000
LAYERS = ("Y", "O_normal", "O_graded")

hist = pd.read_csv(f"{RF}/races_bases.csv"); hist["date"] = hist["date"].astype(str)
new_fc = pd.read_csv(f"{W}/bases_new_fc.csv"); new_as = pd.read_csv(f"{W}/bases_new_asis.csv")
for d in (new_fc, new_as): d["date"] = d["date"].astype(str)
cols = list(hist.columns)
df = pd.concat([hist, new_fc[cols]], ignore_index=True).sort_values(["date", "race_no"]).reset_index(drop=True)
df_as = pd.concat([hist, new_as[cols]], ignore_index=True).sort_values(["date", "race_no"]).reset_index(drop=True)
res = {}

def thresholds(d, base, refmask):
    thr = {}
    for L in ("Y", "O_normal"):
        v = d[f"top3mass_{base}"].to_numpy(float); m = (d.layer == L).to_numpy() & refmask
        ref = v[m]; ref = ref[np.isfinite(ref)]
        thr[L] = float(np.quantile(ref, 0.6))
    return thr
def apply_thr(d, base, thr):
    v = d[f"top3mass_{base}"].to_numpy(float); lay = d.layer.to_numpy()
    bet = np.ones(len(d), bool)
    for L in ("Y", "O_normal"):
        m = lay == L; bet[m] = v[m] >= thr[L]
    return bet

selm = (df.date <= "2024-12-31").to_numpy()
THR = {}; BET = {}
for base in ("A", "B"):
    THR[base] = thresholds(df, base, selm)
    BET[base] = apply_thr(df, base, THR[base])
res["fixed_thresholds_2023_24"] = THR

# ---- reproduction vs roi_filter bets ----
bt = pd.read_csv(f"{RF}/bets_all_candidates.csv")
rep = {}
for base in ("A", "B"):
    m = df.rid.isin(bt.rid).to_numpy()
    ref = bt.set_index("rid").loc[df.rid[m], f"{base}|K_top3mass_q60_all"].to_numpy().astype(bool)
    rep[base] = dict(n=int(m.sum()), flag_mismatch=int((ref != BET[base][m]).sum()))
res["reproduction"] = rep
print("reproduction", rep, THR)

def summ(d, base, bet, m):
    m = np.asarray(m, bool); b = bet[m]
    hit = d[f"hit_{base}"].to_numpy(float)[m]; pay = d[f"pay_{base}"].to_numpy(float)[m]
    n_all = int(m.sum()); nb = int(b.sum())
    h_all = int(hit.sum()); h = int((hit * b).sum()); P_all = float(pay.sum()); P = float((pay * b).sum())
    pays = sorted([x for x, bb in zip(pay, b) if bb and x > 0], reverse=True)
    return dict(races=n_all, bets=nb, purchase_rate=round(nb / n_all, 4) if n_all else None,
                hits_all=h_all, hits=h, hit_retention=round(h / h_all, 4) if h_all else None,
                roi_all=round(P_all / (n_all * STAKE) * 100, 2) if n_all else None,
                roi=round(P / (nb * STAKE) * 100, 2) if nb else None,
                roi_diff_pt=round(P / (nb * STAKE) * 100 - P_all / (n_all * STAKE) * 100, 2) if nb and n_all else None,
                roi_ex_top1=round((P - sum(pays[:1])) / (nb * STAKE) * 100, 2) if nb else None,
                roi_ex_top3=round((P - sum(pays[:3])) / (nb * STAKE) * 100, 2) if nb else None,
                stake_all=n_all * STAKE, ret_all=P_all, stake_bet=nb * STAKE, ret_bet=P,
                by_layer={L: dict(races=int((m & (d.layer == L).to_numpy()).sum()), bets=int((b & (d.layer.to_numpy()[m] == L)).sum()),
                                  hits_all=int(hit[d.layer.to_numpy()[m] == L].sum()), hits=int((hit * b)[d.layer.to_numpy()[m] == L].sum()),
                                  ret_all=float(pay[d.layer.to_numpy()[m] == L].sum()), ret_bet=float((pay * b)[d.layer.to_numpy()[m] == L].sum()))
                          for L in LAYERS})
def add_layer_roi(s):
    for L, x in s["by_layer"].items():
        x["roi_all"] = round(x["ret_all"] / (x["races"] * STAKE) * 100, 2) if x["races"] else None
        x["roi"] = round(x["ret_bet"] / (x["bets"] * STAKE) * 100, 2) if x["bets"] else None
    return s

PER = {"sel": ("2023-01-02", "2024-12-31"), "con": ("2025-01-01", "2026-11-07"), "rec": ("2026-11-08", "2026-12-14"),
       "post_sel_to_1214": ("2025-01-01", "2026-12-14"), "fwd_1219": ("2026-12-19", "2026-12-19"),
       "post_sel_to_1219": ("2025-01-01", "2026-12-19")}
pm = lambda d, p: ((d.date >= PER[p][0]) & (d.date <= PER[p][1])).to_numpy()

periods = {}
for base in ("A", "B"):
    periods[base] = {}
    for p in PER:
        m = pm(df, p)
        periods[base][p] = dict(all=add_layer_roi(summ(df, base, np.ones(len(df), bool), m)), K=add_layer_roi(summ(df, base, BET[base], m)))
res["periods_fixed_thr"] = periods

# ---- 12/19 race-level detail ----
d19 = df[df.date == "2026-12-19"]
det = []
for i, r in d19.iterrows():
    det.append(dict(rid=r.rid, layer=r.layer, name=r.race_name, box_A=r.box_A, hit_A=int(r.hit_A), pay_A=int(r.pay_A),
                    top3mass_A=None if pd.isna(r.top3mass_A) else round(float(r.top3mass_A), 4),
                    thr_A=THR["A"].get(r.layer), buy_K_A=bool(BET["A"][i]),
                    box_B=r.box_B, hit_B=int(r.hit_B), pay_B=int(r.pay_B),
                    top3mass_B=None if pd.isna(r.top3mass_B) else round(float(r.top3mass_B), 4),
                    thr_B=THR["B"].get(r.layer), buy_K_B=bool(BET["B"][i])))
res["detail_1219"] = det
res["R10_deadheat"] = dict(winning_sets=["1-4-10 (4-1-10 60,980円)", "1-4-10 (4-10-1 68,870円)"],
    note="2着同着のため三連単払戻は同一3頭 {1,4,10} の2通り。3頭BOXは6通り全てを含むので、BOX={1,4,10} なら両方の払戻（計129,850円）を受け取る。",
    box_A=str(d19[d19.rid == "20261219-R10"].box_A.iloc[0]), box_B=str(d19[d19.rid == "20261219-R10"].box_B.iloc[0]),
    hit_A=int(d19[d19.rid == "20261219-R10"].hit_A.iloc[0]), pay_A=int(d19[d19.rid == "20261219-R10"].pay_A.iloc[0]))

# ---- (a) expanding monthly q60 ----
months = sorted(set(df[df.date >= "2025-01-01"].date.str[:7]))
EXP = {}; exp_thr = {}
for base in ("A", "B"):
    bet = np.ones(len(df), bool); exp_thr[base] = {}
    for mo in months:
        refm = (df.date < mo + "-01").to_numpy()
        thr = thresholds(df, base, refm); exp_thr[base][mo] = thr
        mm = (df.date.str[:7] == mo).to_numpy()
        bet[mm] = apply_thr(df, base, thr)[mm]
    bet[(df.date <= "2024-12-31").to_numpy()] = BET[base][(df.date <= "2024-12-31").to_numpy()]
    EXP[base] = bet
res["expanding_thresholds_by_month"] = exp_thr
roll = {}
for base in ("A", "B"):
    roll[base] = {}
    for p in ("con", "rec", "fwd_1219", "post_sel_to_1214", "post_sel_to_1219"):
        m = pm(df, p)
        roll[base][p] = dict(fixed=add_layer_roi(summ(df, base, BET[base], m)), expanding=add_layer_roi(summ(df, base, EXP[base], m)),
                             flag_diff=int((BET[base][m] != EXP[base][m]).sum()))
res["rolling_compare"] = roll

# ---- (b) quarterly / monthly ----
def day_win(d, base, bet, m):
    dd = d[m]
    win = lose = tie = nobet = 0
    for day, g in dd.groupby("date"):
        idx = g.index.to_numpy(); b = bet[idx]
        if b.sum() == 0: nobet += 1; continue
        ra = g[f"pay_{base}"].sum() / (len(g) * STAKE); rk = (g[f"pay_{base}"].to_numpy() * b).sum() / (b.sum() * STAKE)
        if rk > ra + 1e-12: win += 1
        elif rk < ra - 1e-12: lose += 1
        else: tie += 1
    dec = win + lose
    return dict(days=int(dd.date.nunique()), win=win, lose=lose, tie=tie, no_bet_days=nobet,
                win_rate_excl_ties=round(win / dec, 4) if dec else None, win_rate_incl_ties=round((win + 0.5 * tie) / (win + lose + tie), 4) if (win + lose + tie) else None)
stab = {}
df["quarter"] = df.date.str[:4] + "Q" + (((df.date.str[5:7].astype(int) - 1) // 3) + 1).astype(str)
df["month"] = df.date.str[:7]
for base in ("A", "B"):
    stab[base] = {}
    for gran in ("quarter", "month"):
        rows = []
        for key, g in df[df.date >= "2025-01-01"].groupby(gran):
            m = df.index.isin(g.index)
            s = summ(df, base, BET[base], m); se = summ(df, base, EXP[base], m)
            rows.append(dict(period=key, races=s["races"], bets=s["bets"], purchase_rate=s["purchase_rate"], hits_all=s["hits_all"], hits=s["hits"],
                             hit_retention=s["hit_retention"], roi_all=s["roi_all"], roi=s["roi"], roi_diff_pt=s["roi_diff_pt"],
                             exp_bets=se["bets"], exp_hits=se["hits"], exp_roi=se["roi"], exp_roi_diff_pt=se["roi_diff_pt"],
                             day=day_win(df, base, BET[base], m)))
        stab[base][gran] = rows
    for p in ("con", "rec", "post_sel_to_1214", "post_sel_to_1219"):
        stab[base][f"day_{p}"] = day_win(df, base, BET[base], pm(df, p))
        stab[base][f"day_expanding_{p}"] = day_win(df, base, EXP[base], pm(df, p))
res["stability"] = stab

# ---- (c) bootstrap ----
def boot(d, base, bet, m):
    m = np.asarray(m, bool); dd = d.date.to_numpy()[m]
    days = sorted(set(dd)); di = {x: k for k, x in enumerate(days)}
    G = np.zeros((len(days), 6))
    hit = d[f"hit_{base}"].to_numpy(float)[m]; pay = d[f"pay_{base}"].to_numpy(float)[m]; b = bet[m]
    for i in range(len(dd)):
        G[di[dd[i]]] += (1, b[i], hit[i], hit[i] * b[i], pay[i], pay[i] * b[i])
    rng = np.random.default_rng(SEED); idx = rng.integers(0, len(G), (NB, len(G))); S = G[idx].sum(1)
    roi_all = S[:, 4] / np.maximum(S[:, 0], 1) / STAKE * 100; roi_k = S[:, 5] / np.maximum(S[:, 1], 1) / STAKE * 100
    ci = lambda v: [round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)]
    T = G.sum(0)
    return dict(days=len(days), roi_K=round(T[5] / max(T[1], 1) / STAKE * 100, 2), roi_K_ci95=ci(roi_k),
                roi_all=round(T[4] / max(T[0], 1) / STAKE * 100, 2), roi_all_ci95=ci(roi_all),
                roi_diff_pt=round(T[5] / max(T[1], 1) / STAKE * 100 - T[4] / max(T[0], 1) / STAKE * 100, 2), roi_diff_ci95=ci(roi_k - roi_all),
                p_diff_le0=round(float(((roi_k - roi_all) <= 0).mean()), 4),
                hits_K=int(T[3]), hits_K_ci95=ci(S[:, 3]), hit_rate_per_bet_K=round(T[3] / max(T[1], 1) * 100, 2),
                hit_rate_per_bet_K_ci95=ci(S[:, 3] / np.maximum(S[:, 1], 1) * 100))
bs = {}
for base in ("A", "B"):
    bs[base] = {}
    for p in ("sel", "con", "rec", "post_sel_to_1214", "post_sel_to_1219"):
        bs[base][p] = dict(fixed=boot(df, base, BET[base], pm(df, p)), expanding=boot(df, base, EXP[base], pm(df, p)))
    for L in LAYERS:
        m = pm(df, "post_sel_to_1219") & (df.layer == L).to_numpy()
        bs[base][f"post_sel_to_1219_{L}"] = dict(fixed=boot(df, base, BET[base], m))
res["bootstrap"] = bs

# ---- (d) leak check: scramble outcomes >= 2025-01-01 ----
def scramble(d, seed=777):
    rng = np.random.default_rng(seed); s = d.copy(); fut = (d.date >= "2025-01-01").to_numpy()
    for L in d.layer.unique():
        idx = d.index[fut & (d.layer == L).to_numpy()].to_numpy(); perm = rng.permutation(idx)
        for c in ("hit_A", "pay_A", "hit_B", "pay_B"):
            s.loc[idx, c] = d.loc[perm, c].to_numpy()
    return s
ds = scramble(df)
leak = {}
past = (df.date < "2025-01-01").to_numpy()
for base in ("A", "B"):
    thr_s = thresholds(ds, base, (ds.date <= "2024-12-31").to_numpy()); bet_s = apply_thr(ds, base, thr_s)
    exp_s = np.ones(len(ds), bool)
    for mo in months:
        mm = (ds.date.str[:7] == mo).to_numpy(); exp_s[mm] = apply_thr(ds, base, thresholds(ds, base, (ds.date < mo + "-01").to_numpy()))[mm]
    fut_changed = int(((ds[f"hit_{base}"] != df[f"hit_{base}"]) | (ds[f"pay_{base}"] != df[f"pay_{base}"])).sum())
    leak[base] = dict(thresholds_identical=thr_s == THR[base], past_flags_changed=int((bet_s[past] != BET[base][past]).sum()),
                      expanding_flags_changed_all=int((exp_s != EXP[base]).sum()), future_outcomes_changed_rows=fut_changed,
                      top3mass_changed=int((~np.isclose(ds[f"top3mass_{base}"].fillna(-1), df[f"top3mass_{base}"].fillna(-1))).sum()))
leak["note"] = "K thresholds use only model top3mass and the reference window; outcomes are not inputs. future_outcomes_changed_rows>0 confirms the scramble was effective."
res["leak_check"] = leak

# ---- forward picks 12/20, 12/21 ----
fwd = {"generated_for": "pre-race forward log of K_top3mass_q60_all (fixed 2023-24 q60 thresholds per layer, graded always bought)",
       "primary_variant": "forecast_filled",
       "variant_notes": {
         "forecast_filled": "12/20 R02以降・12/21 の LAG（直前レース公式実測）は未確定のため、本番 recommendations の発走前予報水分（12/20 2.1%, 12/21 2.2%）で代用。",
         "asis_dump": "前半の特徴ダンプのまま（未確定水分が既定値1.6%になり、≤3歳は通常モデルNを使用）。"},
       "s2_note": "S2（当日1R補正）は12/19〜12/21とも未記録。土台Aは S2_eff=LAG 代用で、いずれも3.0%未満のため heavy-int 非発動（土台A=土台B）。",
       "thresholds": THR, "days": {}}
for tag, dd_, bets_cache in (("forecast_filled", df, None), ("asis_dump", df_as, None)):
    fwd[tag] = {}
    for base in ("A", "B"):
        thr = THR[base]; bet = apply_thr(dd_, base, thr)
        for day in ("2026-12-20", "2026-12-21"):
            rows = []
            for i, r in dd_[dd_.date == day].iterrows():
                rows.append(dict(rid=r.rid, race_no=int(r.race_no), layer=r.layer, box=r[f"box_{base}"],
                                 top3mass=None if pd.isna(r[f"top3mass_{base}"]) else round(float(r[f"top3mass_{base}"]), 6),
                                 threshold=thr.get(r.layer), buy=bool(bet[i])))
            fwd[tag].setdefault(day, {})[base] = dict(races=len(rows), buy_races=int(sum(x["buy"] for x in rows)),
                                                     buy_list=[x["rid"] for x in rows if x["buy"]], picks=rows)
fp = f"{OUT}/forward_picks_20261220_1221.json"
json.dump(fwd, open(fp, "w"), indent=1, ensure_ascii=False)
sha = hashlib.sha256(open(fp, "rb").read()).hexdigest()
open(fp + ".sha256", "w").write(f"{sha}  forward_picks_20261220_1221.json\n")
res["forward_picks_sha256"] = sha
res["forward_summary"] = {tag: {day: {b: dict(races=fwd[tag][day][b]["races"], buy=fwd[tag][day][b]["buy_races"], list=fwd[tag][day][b]["buy_list"]) for b in ("A", "B")} for day in fwd[tag]} for tag in ("forecast_filled", "asis_dump")}
# box differences between variants
res["variant_box_diff"] = {b: [r for r, x, y in zip(new_fc.rid, new_fc[f"box_{b}"], new_as[f"box_{b}"]) if x != y] for b in ("A", "B")}

# save per-race flags
out = df[["rid", "date", "layer"]].copy()
for base in ("A", "B"):
    out[f"box_{base}"] = df[f"box_{base}"]; out[f"hit_{base}"] = df[f"hit_{base}"]; out[f"pay_{base}"] = df[f"pay_{base}"]
    out[f"top3mass_{base}"] = df[f"top3mass_{base}"]; out[f"K_fixed_{base}"] = BET[base].astype(int); out[f"K_expanding_{base}"] = EXP[base].astype(int)
for base in ("A", "B"):
    out[f"box_{base}_asis"] = df_as[f"box_{base}"].to_numpy(); out[f"top3mass_{base}_asis"] = df_as[f"top3mass_{base}"].to_numpy()
    out[f"K_fixed_{base}_asis"] = apply_thr(df_as, base, THR[base]).astype(int)
out.to_csv(f"{OUT}/races_flags_forward.csv", index=False)
json.dump(res, open(f"{W}/forward_rolling_results.json", "w"), indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print(json.dumps(dict(reproduction=rep, fwd=res["forward_summary"], leak=leak, variant_diff=res["variant_box_diff"], R10=res["R10_deadheat"]), ensure_ascii=False, indent=0))
for base in ("A", "B"):
    for p in PER:
        a = periods[base][p]["all"]; k = periods[base][p]["K"]
        print(base, p, "all", a["races"], a["hits_all"], a["roi_all"], "| K", k["bets"], k["purchase_rate"], k["hits"], k["hit_retention"], k["roi"], k["roi_diff_pt"], k["roi_ex_top1"], k["roi_ex_top3"], {L: (x["bets"], x["hits"], x["roi"]) for L, x in k["by_layer"].items()})
    for p, x in roll[base].items():
        e = x["expanding"]; print(base, "EXP", p, e["bets"], e["hits"], e["roi"], e["roi_diff_pt"], "diff", x["flag_diff"])
for x in det: print(x)
