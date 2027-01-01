#!/usr/bin/env python3
"""Feature sign stability of 3着内AUC差 (>=3.0% minus <3.0%) under race-date block 50/50 splits. Read-only on inputs."""
import numpy as np, pandas as pd
SRC = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220/work"
OUT = "/home/workdir/banma-hyo/validations/high_moisture_random_split_20261220/outputs"
SEED = 42; NREP = 500
h = pd.read_csv(f"{SRC}/horse_features.csv", low_memory=False)
h["date"] = h["date"].astype(str)
h["umaban_rel"] = h.no / h.field
h["era"] = np.where(h.date < "2025-01-01", "2023-24", "2025-26")
FEATS = [("昇級", "class_up"), ("降級", "class_down"), ("自己ベストスピード", "speed_best"), ("近5走3着内率", "top3_rate_last5"),
         ("過去≥1.8%3着内率", "wet18_top3_rate"), ("過去≥3.0%出走数", "wet3_n"), ("Elo", "elo"), ("斤量", "sled"),
         ("馬齢", "age"), ("馬番(相対)", "umaban_rel"), ("枠", "gate")]
for _, c in FEATS:
    h[c + "_pct"] = h.groupby("rid")[c].rank(pct=True, method="average")

def auc_from_stats(pos_rank_sum, npos, nneg):
    if npos == 0 or nneg == 0: return np.nan
    return (pos_rank_sum - npos * (npos + 1) / 2) / (npos * nneg)

rows = []; raw_rows = []
for L in ("Y", "O_normal"):
    d0 = h[h.layer == L].copy()
    dates = np.array(sorted(d0.date.unique())); nd = len(dates)
    didx = {d: i for i, d in enumerate(dates)}
    d0["di"] = d0.date.map(didx)
    rng = np.random.default_rng(SEED)
    # split assignment matrix: rep x date -> True if in half B (the "subsample" half)
    M = np.zeros((NREP, nd), bool)
    for r in range(NREP):
        p = rng.permutation(nd); M[r, p[nd // 2:]] = True
    for fname, c in FEATS:
        pc = c + "_pct"
        d = d0[d0[pc].notna()]
        # per-date sufficient stats for each band: we need pooled ranks within subset -> ranks depend on subset.
        # Use per-race contribution is not valid for pooled AUC; instead compute ranks per subset directly (fast enough).
        wet = (d.official >= 3.0).values
        vals = d[pc].values; t3 = (d.top3 == 1).values; di = d.di.values
        def auc_sub(mask):
            out = {}
            for w, wm in (("wet", wet), ("dry", ~wet)):
                m = mask & wm
                v = vals[m]; y = t3[m]
                if y.sum() == 0 or (~y).sum() == 0: out[w] = np.nan; continue
                rk = pd.Series(v).rank().values
                out[w] = (rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())
            return out["wet"] - out["dry"], out["wet"], out["dry"]
        full = auc_sub(np.ones(len(d), bool))
        era_d = {e: auc_sub((d.era == e).values)[0] for e in ("2023-24", "2025-26")}
        diffs = []; diffsA = []
        for r in range(NREP):
            inB = M[r, di]
            db = auc_sub(inB)[0]; da = auc_sub(~inB)[0]
            diffs.append(db); diffsA.append(da)
            raw_rows.append(dict(layer=L, feature=fname, rep=r, diff_halfB=db, diff_halfA=da))
        diffs = np.array(diffs); diffsA = np.array(diffsA)
        allhalf = np.concatenate([diffs, diffsA])
        sgn = np.sign(full[0])
        ok = np.isfinite(diffs)
        cons = float((np.sign(diffs[ok]) == sgn).mean() * 100) if sgn != 0 else np.nan
        ok2 = np.isfinite(allhalf)
        cons2 = float((np.sign(allhalf[ok2]) == sgn).mean() * 100) if sgn != 0 else np.nan
        pos = float((diffs[ok] > 0).mean() * 100)
        # both halves same sign (internal agreement of a split)
        both = np.isfinite(diffs) & np.isfinite(diffsA)
        agree = float((np.sign(diffs[both]) == np.sign(diffsA[both])).mean() * 100)
        rows.append(dict(layer=L, feature=fname, column=c, n_dates=nd,
                         full_auc_ge3=round(full[1], 4), full_auc_lt3=round(full[2], 4), full_auc_diff=round(full[0], 4),
                         era_2023_24_diff=round(era_d["2023-24"], 4), era_2025_26_diff=round(era_d["2025-26"], 4),
                         era_signs_agree=bool(np.sign(era_d["2023-24"]) == np.sign(era_d["2025-26"])),
                         split_median_diff=round(float(np.nanmedian(diffs)), 4),
                         split_lo95=round(float(np.nanpercentile(diffs, 2.5)), 4), split_hi95=round(float(np.nanpercentile(diffs, 97.5)), 4),
                         pct_positive=round(pos, 1), pct_consistent_with_full_sign=round(cons, 1),
                         pct_consistent_both_halves=round(cons2, 1), pct_halves_same_sign=round(agree, 1),
                         ci_excludes_zero=bool(np.nanpercentile(diffs, 2.5) > 0 or np.nanpercentile(diffs, 97.5) < 0)))
res = pd.DataFrame(rows)
def label(r):
    c = r.pct_consistent_with_full_sign
    if c >= 90 and r.ci_excludes_zero: return "本物っぽい(符号安定・区間が0をまたがない)"
    if c >= 80: return "やや安定"
    if c >= 65: return "弱い傾向"
    return "ノイズっぽい(符号が半々で反転)"
res["judgement"] = res.apply(label, axis=1)
res.to_csv(f"{OUT}/feature_sign_stability.csv", index=False)
pd.DataFrame(raw_rows).to_csv(f"{OUT}/feature_sign_stability_raw.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40)
print(res.to_string())
