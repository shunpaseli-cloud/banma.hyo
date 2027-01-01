#!/usr/bin/env python3
"""Supplementary: paired date-block bootstrap CI of full-period hit difference, sign reversal frequency across random halves,
train-selection evaluated on the 500 test halves only, and optimism (train advantage vs test advantage)."""
import numpy as np, pandas as pd
SRC = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220/work"
OUT = "/home/workdir/banma-hyo/validations/high_moisture_random_split_20261220/outputs"
rt = pd.read_csv(f"{SRC}/race_table.csv")
rng = np.random.default_rng(42)
NB = 5000
rows = []
for L, keys, refs in (("O_normal", ['w0', 'w0.25', 'w0.5', 'w0.75', 'w1.0', 'rev-0.25', 'rev-0.5', 'prod'], ['w0', 'prod']),
                      ("Y", ['prod', 'prod_nocu', 'nos2_cu', 'heavy', 'rain', 'normal'], ['prod'])):
    d = rt[(rt.layer == L) & (rt.official >= 3.0)]
    bd = d.groupby("date")[[f"hit_{v}" for v in keys]].sum()
    nd = len(bd)
    idx = rng.integers(0, nd, (NB, nd))
    R = pd.read_csv(f"{OUT}/split_{L}_replicates_raw.csv")
    S = pd.read_csv(f"{OUT}/split_{L}_train_select_raw.csv")
    for v in keys:
        for ref in refs:
            if v == ref: continue
            dd = (bd[f"hit_{v}"] - bd[f"hit_{ref}"]).values
            bs = dd[idx].sum(axis=1)
            a = np.sign(R[f"train_h_{v}"] - R[f"train_h_{ref}"]); b = np.sign(R[f"test_h_{v}"] - R[f"test_h_{ref}"])
            rows.append(dict(layer=L, variant=v, reference=ref, full_hit_diff=int(dd.sum()),
                             boot_lo95=float(np.percentile(bs, 2.5)), boot_hi95=float(np.percentile(bs, 97.5)),
                             boot_p_diff_le_0=round(float((bs <= 0).mean()), 4), boot_p_diff_ge_0=round(float((bs >= 0).mean()), 4),
                             dates_variant_better=int((dd > 0).sum()), dates_variant_worse=int((dd < 0).sum()), n_dates=nd,
                             random_halves_opposite_sign_pct=round(float(((a * b) < 0).mean() * 100), 1)))
    S5 = S[S.side == "train"]
    for ref in refs:
        dh = S5.sel_test_h - S5[f"test_h_{ref}"]
        droi = (S5.sel_test_p - S5[f"test_p_{ref}"]) / (S5.test_n * 600) * 100
        rows.append(dict(layer=L, variant="TRAIN_SELECTED(500 test halves)", reference=ref, full_hit_diff=None,
                         mean_test_hit_diff=round(float(dh.mean()), 3), lo95=float(np.percentile(dh, 2.5)), hi95=float(np.percentile(dh, 97.5)),
                         win_pct=round(float((dh > 0).mean() * 100), 1), tie_pct=round(float((dh == 0).mean() * 100), 1),
                         lose_pct=round(float((dh < 0).mean() * 100), 1), mean_roi_diff_pp=round(float(droi.mean()), 2)))
    # optimism: advantage of selected on train half minus its advantage on test half
    for ref in refs:
        opt = []
        for _, s in S.iterrows():
            rr = R[R.rep == s.rep].iloc[0]
            tr_side, te_side = ("train", "test") if s.side == "train" else ("test", "train")
            tr_adv = rr[f"{tr_side}_h_{s.selected}"] - rr[f"{tr_side}_h_{ref}"]
            te_adv = rr[f"{te_side}_h_{s.selected}"] - rr[f"{te_side}_h_{ref}"]
            # per-race normalize
            opt.append((tr_adv / rr[f"{tr_side}_n"] - te_adv / rr[f"{te_side}_n"]) * 100)
        rows.append(dict(layer=L, variant="OPTIMISM selected: train adv - test adv (pp hit rate, 1000 evals)", reference=ref,
                         mean_test_hit_diff=round(float(np.mean(opt)), 3)))
out = pd.DataFrame(rows)
out.to_csv(f"{OUT}/supplement_bootstrap_reversal_selection.csv", index=False)
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40)
print(out.to_string())
