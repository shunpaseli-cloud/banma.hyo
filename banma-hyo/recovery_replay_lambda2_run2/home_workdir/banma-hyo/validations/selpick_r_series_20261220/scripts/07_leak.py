#!/usr/bin/env python3
"""Leak check: scramble finishes/targets/payouts of races >= 2025-01-01, retrain all R-series models,
compare raw scores / boxes / selection winners on dates < 2025-01-01."""
import sys, json, subprocess
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
import numpy as np, pandas as pd
MY = "/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs"
out = {}
Y = np.load("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/y_data_and_raw_20261214.npz", allow_pickle=True)
pre = Y["date"] < "2025-01-01"
for n in ["base","R_Y_logpay_a0.25","R_Y_logpay_a0.5","R_Y_logpay_a1.0","R_Y_sqrtpay","R_Y_linpay","R_Y_upset2","R_Y_paytarget","R_Y_upset2_m1.5"]:
    a = np.load(f"{MY}/yraw_{n}.npz"); b = np.load(f"{MY}/yraw_{n}_scr.npz"); d = {}; nn = 0
    for k in "NRH":
        x, y = a[k][pre], b[k][pre]; m = np.isfinite(x) & np.isfinite(y)
        d[k] = dict(max_abs_diff=float(np.abs(x[m] - y[m]).max()) if m.any() else 0.0, nan_mismatch=int((np.isnan(x) != np.isnan(y)).sum()))
    # check scramble actually changed later predictions
    post = ~pre; ch = max(float(np.nanmax(np.abs(a[k][post] - b[k][post]))) for k in "NRH")
    out[f"Y:{n}"] = dict(pre2025=d, post2025_max_abs_diff=ch)
for n in ["O_base","R_O_logpay_a0.25","R_O_logpay_a0.5","R_O_logpay_a1.0","R_O_sqrtpay","R_O_upset2","R_O_upset2_m1.5"]:
    a = json.load(open(f"{MY}/oscores_{n}.json")); b = json.load(open(f"{MY}/oscores_{n}_scr.json"))
    dp = max(abs(a[r][k] - b[r][k]) for r in a if r[:8] < "20250101" for k in a[r])
    dq = max(abs(a[r][k] - b[r][k]) for r in a if r[:8] >= "20250101" for k in a[r])
    out[f"O:{n}"] = dict(pre2025_max_abs_diff=float(dp), post2025_max_abs_diff=float(dq), same_race_set=set(a) == set(b))
subprocess.run([sys.executable, "05_select.py", "_scr"], check=True, capture_output=True)
A = pd.read_csv(f"{MY}/per_race_all.csv"); B = pd.read_csv(f"{MY}/per_race_all_scr.csv")
A = A[A.date < "2025-01-01"].sort_values(["s2", "model", "rid"]); B = B[B.date < "2025-01-01"].sort_values(["s2", "model", "rid"])
out["boxes_pre2025"] = dict(rows=int(len(A)), rows_scr=int(len(B)), box_mismatch=int((A.box.fillna("").values != B.box.fillna("").values).sum()),
                            models=int(A.model.nunique()))
Ap = pd.read_csv(f"{MY}/per_race_all.csv"); Bp = pd.read_csv(f"{MY}/per_race_all_scr.csv")
m = Ap.date >= "2025-01-01"
out["boxes_post2025_changed_rows"] = int((Ap[m].box.fillna("").values != Bp[m].box.fillna("").values).sum())
json.dump(out, open(f"{MY}/leak_check.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
