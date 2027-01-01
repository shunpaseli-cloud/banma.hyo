#!/usr/bin/env python3
"""Random race-date block split validation for official moisture >=3.0%.
Reads only existing CSVs from high_moisture_3pct_analysis_20261220/work/. Writes only to this folder."""
import json
import numpy as np, pandas as pd

SRC = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220/work"
OUT = "/home/workdir/banma-hyo/validations/high_moisture_random_split_20261220/outputs"
SEED = 42
NREP = 500
NPERM = 5000

rt = pd.read_csv(f"{SRC}/race_table.csv")
rt["date"] = rt["date"].astype(str)
rt["year"] = rt.date.str[:4].astype(int)
rt["month"] = rt.date.str[5:7].astype(int)
# season: 冬(11-3月)=高水分が多い時期, 夏(5-8月), その他(4,9,10月)
rt["season"] = np.where(rt.month.isin([11, 12, 1, 2, 3]), "冬(11-3月)", np.where(rt.month.isin([5, 6, 7, 8]), "夏(5-8月)", "その他(4,9,10月)"))
rt["era"] = np.where(rt.date < "2025-01-01", "2023-24", "2025-26")

O_VAR = {"w0": "補正なし(w=0)", "w0.25": "w=0.25", "w0.5": "w=0.5", "w0.75": "w=0.75", "w1.0": "w=1.0",
         "rev-0.25": "逆符号-0.25", "rev-0.5": "逆符号-0.5", "prod": "現行(SEL_PICK)"}
Y_VAR = {"prod": "現行", "prod_nocu": "現行・昇級補正なし", "nos2_cu": "重切替なし＋昇級補正",
         "heavy": "重モデル常時", "rain": "雨モデル常時", "normal": "通常モデル常時"}

def perf(q, v):
    n = len(q); h = int(q[f"hit_{v}"].fillna(0).sum()); p = float(q[f"pay_{v}"].fillna(0).sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 2) if n else None, roi_pct=round(p / (n * 600) * 100, 2) if n else None)

# ---------- 0. descriptive: totals by era / year / season ----------
rows = []
for L, VAR in (("O_normal", O_VAR), ("Y", Y_VAR), ("O_graded", {"prod": "現行"})):
    d0 = rt[(rt.layer == L)]
    for band, bm in ((">=3.0", d0.official >= 3.0), ("<3.0", d0.official < 3.0)):
        for gk, groups in (("all", [("全期間", bm)]), ("era", [(g, bm & (d0.era == g)) for g in ("2023-24", "2025-26")]),
                           ("year", [(str(g), bm & (d0.year == g)) for g in sorted(d0.year.unique())]),
                           ("season", [(g, bm & (d0.season == g)) for g in ("冬(11-3月)", "夏(5-8月)", "その他(4,9,10月)")])):
            for gname, m in groups:
                q = d0[m]
                for v, lab in VAR.items():
                    rows.append(dict(layer=L, band=band, group_kind=gk, group=gname, variant=v, variant_ja=lab,
                                     dates=q.date.nunique(), **perf(q, v)))
desc = pd.DataFrame(rows)
desc.to_csv(f"{OUT}/desc_totals_by_era_year_season.csv", index=False)

# composition of the split universe (dates with >=3 races) by era/season
comp = []
for L in ("Y", "O_normal"):
    w = rt[(rt.layer == L) & (rt.official >= 3.0)]
    g = w.groupby("date").agg(races=("rid", "size"), era=("era", "first"), season=("season", "first"), year=("year", "first"),
                              hits_prod=("hit_prod", "sum")).reset_index()
    g.insert(0, "layer", L)
    comp.append(g)
comp = pd.concat(comp)
comp.to_csv(f"{OUT}/wet_dates_composition.csv", index=False)

# ---------- split helpers ----------
def block_splits(dates, rng, nrep=NREP):
    dates = np.array(sorted(dates)); n = len(dates); k = n // 2
    out = []
    for _ in range(nrep):
        p = rng.permutation(n)
        out.append((set(dates[p[:k]]), set(dates[p[k:]])))  # (A=train, B=test)
    return out

def agg_by_date(d, VAR):
    """per date: races, hits & payouts per variant"""
    g = d.groupby("date")
    res = pd.DataFrame({"n": g.size()})
    for v in VAR:
        res[f"h_{v}"] = g[f"hit_{v}"].sum()
        res[f"p_{v}"] = g[f"pay_{v}"].sum()
    return res

def summarize(x):
    x = np.asarray(x, float)
    return dict(mean=round(float(x.mean()), 3), median=round(float(np.median(x)), 3),
                lo95=round(float(np.percentile(x, 2.5)), 3), hi95=round(float(np.percentile(x, 97.5)), 3))

def run_layer(L, VAR, base_refs, rng):
    d = rt[(rt.layer == L) & (rt.official >= 3.0)].copy()
    bd = agg_by_date(d, VAR)
    dates = list(bd.index)
    splits = block_splits(dates, rng)
    keys = list(VAR)
    recs = []
    sel_recs = []
    era_of = d.groupby("date").era.first()
    split_comp = []
    for i, (A, B) in enumerate(splits):
        a = bd.loc[sorted(A)]; b = bd.loc[sorted(B)]
        rec = {"rep": i}
        for v in keys:
            rec[f"train_h_{v}"] = a[f"h_{v}"].sum(); rec[f"test_h_{v}"] = b[f"h_{v}"].sum()
            rec[f"train_p_{v}"] = a[f"p_{v}"].sum(); rec[f"test_p_{v}"] = b[f"p_{v}"].sum()
        rec["train_n"] = a.n.sum(); rec["test_n"] = b.n.sum()
        recs.append(rec)
        split_comp.append(dict(rep=i, train_dates_2023_24=int((era_of.loc[sorted(A)] == "2023-24").sum()),
                               test_dates_2023_24=int((era_of.loc[sorted(B)] == "2023-24").sum()),
                               train_dates=len(A), test_dates=len(B)))
    R = pd.DataFrame(recs)
    # evaluate both halves as test halves (A and B) -> 1000 test halves; also B only
    halves = []
    for i in range(len(R)):
        for side, other in (("train", "test"), ("test", "train")):
            halves.append(dict(rep=i, side=side, **{f"h_{v}": R.loc[i, f"{side}_h_{v}"] for v in keys},
                               **{f"p_{v}": R.loc[i, f"{side}_p_{v}"] for v in keys}, n=R.loc[i, f"{side}_n"],
                               **{f"oh_{v}": R.loc[i, f"{other}_h_{v}"] for v in keys},
                               **{f"op_{v}": R.loc[i, f"{other}_p_{v}"] for v in keys}, on=R.loc[i, f"{other}_n"]))
    Hh = pd.DataFrame(halves)
    # per-candidate test-side summary (test = B side, 500)
    rows = []
    for v in keys:
        tot = perf(d, v)
        row = dict(layer=L, variant=v, variant_ja=VAR[v], total_races=tot["races"], total_hits=tot["hits"],
                   total_hit_rate_pct=tot["hit_rate_pct"], total_roi_pct=tot["roi_pct"])
        for ref in base_refs:
            dh = R[f"test_h_{v}"] - R[f"test_h_{ref}"]
            dr = (R[f"test_h_{v}"] / R["test_n"] - R[f"test_h_{ref}"] / R["test_n"]) * 100
            droi = (R[f"test_p_{v}"] - R[f"test_p_{ref}"]) / (R["test_n"] * 600) * 100
            s = summarize(dh)
            row.update({f"vs_{ref}_mean_hit_diff": s["mean"], f"vs_{ref}_median_hit_diff": s["median"],
                        f"vs_{ref}_lo95": s["lo95"], f"vs_{ref}_hi95": s["hi95"],
                        f"vs_{ref}_win_pct": round(float((dh > 0).mean() * 100), 1),
                        f"vs_{ref}_tie_pct": round(float((dh == 0).mean() * 100), 1),
                        f"vs_{ref}_lose_pct": round(float((dh < 0).mean() * 100), 1),
                        f"vs_{ref}_mean_hitrate_diff_pp": round(float(dr.mean()), 3),
                        f"vs_{ref}_mean_roi_diff_pp": round(float(droi.mean()), 2),
                        f"vs_{ref}_roi_win_pct": round(float((droi > 0).mean() * 100), 1)})
        # probability the candidate is best on the test half (ties split)
        best = np.zeros(len(R))
        M = R[[f"test_h_{k}" for k in keys]].values
        mx = M.max(axis=1, keepdims=True); isb = M == mx
        best = isb[:, keys.index(v)] / isb.sum(axis=1)
        row["test_best_share_pct"] = round(float(best.mean() * 100), 1)
        rows.append(row)
    cand = pd.DataFrame(rows)

    # train-select -> test evaluate. selection on train half by hits, tie-break by payout, then by total-period hits (fixed prior)
    order_prior = sorted(keys, key=lambda v: (-int(d[f"hit_{v}"].sum()), -float(d[f"pay_{v}"].sum())))
    sel_rows = []
    for _, r in Hh.iterrows():
        bestv = None
        for v in order_prior:
            if bestv is None or (r[f"h_{v}"], r[f"p_{v}"]) > (r[f"h_{bestv}"], r[f"p_{bestv}"]):
                bestv = v
        # random tie-break variant: among ties choose uniformly
        ties = [v for v in keys if (r[f"h_{v}"], r[f"p_{v}"]) == (r[f"h_{bestv}"], r[f"p_{bestv}"])]
        sel_rows.append(dict(rep=r.rep, side=r.side, selected=bestv, n_tied=len(ties),
                             **{f"test_h_{v}": r[f"oh_{v}"] for v in keys}, **{f"test_p_{v}": r[f"op_{v}"] for v in keys}, test_n=r.on))
    S = pd.DataFrame(sel_rows)
    S["sel_test_h"] = [r[f"test_h_{r.selected}"] for _, r in S.iterrows()]
    S["sel_test_p"] = [r[f"test_p_{r.selected}"] for _, r in S.iterrows()]
    tsel = []
    for ref in base_refs:
        dh = S["sel_test_h"] - S[f"test_h_{ref}"]
        droi = (S["sel_test_p"] - S[f"test_p_{ref}"]) / (S["test_n"] * 600) * 100
        s = summarize(dh)
        tsel.append(dict(layer=L, reference=ref, n_evals=len(S), mean_hit_diff=s["mean"], lo95=s["lo95"], hi95=s["hi95"],
                         win_pct=round(float((dh > 0).mean() * 100), 1), tie_pct=round(float((dh == 0).mean() * 100), 1),
                         lose_pct=round(float((dh < 0).mean() * 100), 1), mean_roi_diff_pp=round(float(droi.mean()), 2),
                         roi_win_pct=round(float((droi > 0).mean() * 100), 1)))
    freq = S.selected.value_counts()
    freq = pd.DataFrame(dict(layer=L, selected=freq.index, selected_ja=[VAR[v] for v in freq.index], count=freq.values,
                             pct=np.round(freq.values / len(S) * 100, 1)))
    # how often the selected candidate's TRAIN advantage over ref survives on test (optimism)
    opt = []
    for ref in base_refs:
        tr_adv = []; te_adv = []
        for _, r in Hh.iterrows():
            pass
    return cand, pd.DataFrame(tsel), freq, R, S, pd.DataFrame(split_comp), bd

rng = np.random.default_rng(SEED)
res = {}
for L, VAR, refs in (("O_normal", O_VAR, ["w0", "prod"]), ("Y", Y_VAR, ["prod"])):
    cand, tsel, freq, R, S, sc, bd = run_layer(L, VAR, refs, rng)
    res[L] = dict(cand=cand, tsel=tsel, freq=freq, R=R, S=S, sc=sc, bd=bd)
    cand.to_csv(f"{OUT}/split_{L}_candidates.csv", index=False)
    tsel.to_csv(f"{OUT}/split_{L}_train_select_test_eval.csv", index=False)
    freq.to_csv(f"{OUT}/split_{L}_train_selected_frequency.csv", index=False)
    R.to_csv(f"{OUT}/split_{L}_replicates_raw.csv", index=False)
    S.to_csv(f"{OUT}/split_{L}_train_select_raw.csv", index=False)
    sc.to_csv(f"{OUT}/split_{L}_era_mix.csv", index=False)

# ---------- period-shift permutation test ----------
# statistic: difference between eras in (candidate hits - reference hits) per race, and in candidate hit rate.
perm_rows = []
rngp = np.random.default_rng(SEED + 1)
for L, VAR, refs in (("O_normal", O_VAR, ["w0", "prod"]), ("Y", Y_VAR, ["prod"])):
    d = rt[(rt.layer == L) & (rt.official >= 3.0)].copy()
    bd = agg_by_date(d, VAR)
    era = d.groupby("date").era.first().loc[bd.index]
    is_late = (era == "2025-26").values
    n_early_dates = int((~is_late).sum())
    nd = len(bd)
    n_arr = bd.n.values.astype(float)
    perms = [rngp.permutation(nd) for _ in range(NPERM)]
    def stat_diff(hA, hB, mask):
        # (late rate of A - late rate of B) - (early rate of A - early rate of B)
        nl = n_arr[mask].sum(); ne = n_arr[~mask].sum()
        return ((hA[mask].sum() - hB[mask].sum()) / nl) - ((hA[~mask].sum() - hB[~mask].sum()) / ne)
    def stat_rate(hA, mask):
        nl = n_arr[mask].sum(); ne = n_arr[~mask].sum()
        return hA[mask].sum() / nl - hA[~mask].sum() / ne
    for v in VAR:
        hA = bd[f"h_{v}"].values.astype(float)
        obs = stat_rate(hA, is_late)
        null = np.array([stat_rate(hA, np.isin(np.arange(nd), p[:nd - n_early_dates])) for p in perms])
        # careful: choose late group size = number of late dates
        n_late_dates = int(is_late.sum())
        null = np.array([stat_rate(hA, np.isin(np.arange(nd), p[:n_late_dates])) for p in perms])
        p_two = (1 + (np.abs(null) >= abs(obs) - 1e-12).sum()) / (1 + NPERM)
        row = dict(layer=L, variant=v, variant_ja=VAR[v], test="hit_rate_late_minus_early",
                   early_hits=int(hA[~is_late].sum()), early_races=int(n_arr[~is_late].sum()),
                   late_hits=int(hA[is_late].sum()), late_races=int(n_arr[is_late].sum()),
                   observed_diff_pp=round(obs * 100, 2), null_sd_pp=round(float(null.std() * 100), 2), p_perm_two_sided=round(float(p_two), 4))
        perm_rows.append(row)
        for ref in refs:
            if ref == v: continue
            hB = bd[f"h_{ref}"].values.astype(float)
            obs = stat_diff(hA, hB, is_late)
            null = np.array([stat_diff(hA, hB, np.isin(np.arange(nd), p[:n_late_dates])) for p in perms])
            p_two = (1 + (np.abs(null) >= abs(obs) - 1e-12).sum()) / (1 + NPERM)
            e_d = int(hA[~is_late].sum() - hB[~is_late].sum()); l_d = int(hA[is_late].sum() - hB[is_late].sum())
            perm_rows.append(dict(layer=L, variant=v, variant_ja=VAR[v], test=f"hit_diff_vs_{ref}_late_minus_early",
                                  early_hits=e_d, early_races=int(n_arr[~is_late].sum()), late_hits=l_d, late_races=int(n_arr[is_late].sum()),
                                  observed_diff_pp=round(obs * 100, 2), null_sd_pp=round(float(null.std() * 100), 2), p_perm_two_sided=round(float(p_two), 4)))
    # ranking reversal: does the best candidate differ between eras? permutation: probability that the winner of the two
    # random groups differs, vs observed.
    keys = list(VAR)
    H = np.stack([bd[f"h_{v}"].values.astype(float) for v in keys], axis=1)
    def winners(mask):
        a = H[~mask].sum(axis=0); b = H[mask].sum(axis=0)
        return set(np.flatnonzero(a == a.max())), set(np.flatnonzero(b == b.max()))
    wa, wb = winners(is_late)
    obs_disjoint = len(wa & wb) == 0
    cnt = 0
    for p in perms:
        m = np.isin(np.arange(nd), p[:int(is_late.sum())])
        a, b = winners(m)
        cnt += len(a & b) == 0
    perm_rows.append(dict(layer=L, variant="(ranking)", variant_ja="期間ごとの1位候補が重ならない", test="winner_disjoint_between_groups",
                          early_hits=None, early_races=None, late_hits=None, late_races=None,
                          observed_diff_pp=None, null_sd_pp=None, p_perm_two_sided=round((1 + cnt) / (1 + NPERM), 4),
                          note=f"early_winners={[keys[i] for i in sorted(wa)]}; late_winners={[keys[i] for i in sorted(wb)]}; observed_disjoint={obs_disjoint}; share_random_splits_with_disjoint_winners={cnt / NPERM:.3f}"))
perm = pd.DataFrame(perm_rows)
perm.to_csv(f"{OUT}/period_shift_permutation.csv", index=False)

# era composition within random halves
for L in res:
    sc = res[L]["sc"]
    print(L, "dates", sc.train_dates.iloc[0] + sc.test_dates.iloc[0], "train 2023-24 dates share mean",
          round(float((sc.train_dates_2023_24 / sc.train_dates).mean()), 3))

pd.set_option("display.width", 300); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 200)
for L in res:
    print(res[L]["cand"].to_string()); print(res[L]["tsel"].to_string()); print(res[L]["freq"].to_string())
print(perm.to_string())
print(desc[(desc.band == ">=3.0") & (desc.group_kind != "all")][["layer", "group_kind", "group", "variant", "dates", "races", "hits", "roi_pct"]].to_string())
