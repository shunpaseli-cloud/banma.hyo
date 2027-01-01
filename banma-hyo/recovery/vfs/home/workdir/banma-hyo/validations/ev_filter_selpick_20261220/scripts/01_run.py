#!/usr/bin/env python3
import json, sys, hashlib
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-hyo/validations/ev_filter_selpick_20261220/scripts")
from ev_lib import *
W = "/home/workdir/banma-hyo/validations/ev_filter_selpick_20261220"
d = load(); d["out_src"] = list(d.rid)
out, store = run(d)
# baseline check
base_chk = {}
for b in "AB":
    r = out[b]["results"]["BASE_all"]
    base_chk[b] = {p: (r[p]["bets"], r[p]["hits"], r[p]["roi"]) for p in PER}
    base_chk[b]["con_layers"] = {L: r["con_layers"][L]["hits"] for L in r["con_layers"]}
print(json.dumps(base_chk))
# feature check vs stored pbox
for b in "AB":
    F = store[b]["F"]; st = d["pbox_" + b].to_numpy()
    m = np.isfinite(st)
    print(b, "pbox maxdiff", float(np.max(np.abs(F.pbox.to_numpy()[m] - st[m]))))
# leak
ds = scramble(d)
out_s, store_s = run(ds)
past = (d.date < "2025-01-01").to_numpy()
leak = {}
for b in "AB":
    sd = {}
    for k in store[b]["S"]:
        a = store[b]["S"][k][past]; c = store_s[b]["S"][k][past]
        sd[k] = float(np.max(np.abs(a - c)))
    bd = {nm: int((store[b]["C"][nm]["bet"][past] != store_s[b]["C"][nm]["bet"][past]).sum()) for nm in store[b]["C"]}
    fut = {nm: int((store[b]["C"][nm]["bet"][~past] != store_s[b]["C"][nm]["bet"][~past]).sum()) for nm in store[b]["C"]}
    selstats_same = all(out[b]["results"][nm]["sel"] == out_s[b]["results"][nm]["sel"] for nm in out[b]["results"])
    leak[b] = dict(n_candidates=len(bd), max_abs_score_diff_before_2025=sd, candidates_with_changed_past_bets=sum(v > 0 for v in bd.values()),
                   changed_past_bet_total=int(sum(bd.values())), selection_period_stats_identical=selstats_same,
                   winners_identical=out[b]["winners"] == out_s[b]["winners"], winners=out[b]["winners"], winners_scrambled=out_s[b]["winners"],
                   future_bets_changed_total=int(sum(fut.values())),
                   future_outcomes_changed=int((d.pay_A.to_numpy()[~past] != ds.pay_A.to_numpy()[~past]).sum()))
leak["all_pass"] = all(all(v == 0 for v in leak[b]["max_abs_score_diff_before_2025"].values()) and leak[b]["changed_past_bet_total"] == 0
                       and leak[b]["selection_period_stats_identical"] and leak[b]["winners_identical"] for b in "AB")
leak["method"] = "outcomes (hit, pay, trifecta payout sets) of races dated >= 2025-01-01 permuted within layer (seed 777); models retrained monthly walk-forward, thresholds/B_ev/C tables recomputed"
json.dump(leak, open(f"{W}/outputs/leak_check.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({b: {k: v for k, v in leak[b].items() if k not in ('winners','winners_scrambled')} for b in 'AB'}, indent=1), leak["all_pass"])
# save
bt = pd.DataFrame({"rid": d.rid, "date": d.date, "layer": d.layer})
sc = pd.DataFrame({"rid": d.rid, "date": d.date, "layer": d.layer})
for b in "AB":
    for nm, c in store[b]["C"].items(): bt[f"{b}|{nm}"] = c["bet"].astype(int)
    for k, v in store[b]["S"].items(): sc[f"{b}|{k}"] = v
    bt[f"{b}|Bev_box"] = ["-".join(map(str, sorted(x))) for x in store[b]["bx"]]
bt.to_csv(f"{W}/outputs/bets_all_candidates.csv", index=False)
sc.to_csv(f"{W}/outputs/ev_scores.csv", index=False)
json.dump(dict(baseline=base_chk, **out), open(f"{W}/outputs/candidates_all.json", "w"), indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))
for b in "AB":
    print("=== base", b, "n_cand", len(out[b]["results"]))
    print(json.dumps(out[b]["winners"], ensure_ascii=False))
