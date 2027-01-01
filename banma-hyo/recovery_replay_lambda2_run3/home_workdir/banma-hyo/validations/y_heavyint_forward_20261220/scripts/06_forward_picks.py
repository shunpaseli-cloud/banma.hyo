#!/usr/bin/env python3
"""Regenerate detail_20261219.json (dtype=str) and compute 12/20-12/21 forward picks of the Y heavy-int top-10 vs current SEL_PICK. Read-only."""
import sys, json, hashlib, os
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/scripts")
from importlib import import_module
import numpy as np, pandas as pd
E = import_module("03_eval_lib")

MY = E.MY
KW = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
TOP10 = ["#625", "#628", "#651", "#656", "#657", "#658", "#678", "#679", "#688", "#689"]
BASES = ["v3", "SEL_PICK", "SEL_PICK_nos2"]

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

# ---------- 1. regenerate detail_20261219.json ----------
d = pd.read_csv(f"{MY}/outputs/per_race_all_candidates.csv", dtype=str)
s19 = d[d.date == "2026-12-19"]
det = []
for rid in sorted(s19.rid.unique()):
    row = {"rid": rid}
    for base in BASES:
        q = s19[s19.base == base].set_index("cand")
        row[base] = q.loc["BASE", "box"]
        row[base + "_hit"] = int(q.loc["BASE", "hit"]); row[base + "_pay"] = int(q.loc["BASE", "pay"])
        for c in TOP10: row[f"{base}|{c}"] = q.loc[c, "box"]
    row["layer"] = s19[s19.rid == rid].layer.iloc[0]
    det.append(row)
old = json.load(open(f"{MY}/outputs/detail_20261219.json"))
old_bad = sum(1 for x in old for k, v in x.items() if k not in ("rid", "layer") and not k.endswith(("_hit", "_pay")) and v == "1-8-10")
old_tot = sum(1 for x in old for k in x if k not in ("rid", "layer") and not k.endswith(("_hit", "_pay")))
json.dump(det, open(f"{MY}/outputs/detail_20261219.json", "w"), indent=1, ensure_ascii=False)
new = json.load(open(f"{MY}/outputs/detail_20261219.json"))
n_diff_cells = sum(1 for x in det for c in TOP10 for b in BASES if x[f"{b}|{c}"] != x[b])
print("detail regen: old cells == 1-8-10:", old_bad, "/", old_tot, "| new rows", len(new), "| candidate-vs-base diff cells on 12/19:", n_diff_cells)
print("detail sha256", sha(f"{MY}/outputs/detail_20261219.json"))

# ---------- 2. forward picks 12/20-12/21 ----------
trials = pd.read_csv("/home/workdir/banma-hyo/validations/v3_weight_sweep_20261213/outputs/all_trials_REFERENCE_con_included.csv")
yh = trials[trials.family == "F4_coef_OAT_Y_H"].copy(); yh["p"] = yh.params.apply(json.loads)
params = {f"#{int(t.order)}": dict(feat=t.p["feat"], k=int(t.p["k"]), m=float(t.p["m"])) for _, t in yh.iterrows()}
fwd = list(E.fwd_rids)
graded_k = pd.read_csv(f"{KW}/bases_new_asis.csv", dtype=str).set_index("rid")

def boxes(base, k=None, m=1.0, force_s2=False, moisture="asis"):
    """returns {rid: box}; moisture 'fc' = k_top3mass forecast-filled LAG/S2 (12/20 2.1%, 12/21 2.2%)."""
    use_s2, ov = E.BASES[base]
    S2_save, LAG_save = E.S2.copy(), E.LAG.copy()
    if moisture == "fc":
        for i, r in enumerate(E.rid_y):
            dt = str(E.date_y[i])
            if dt == "2026-12-20" and r != "20261220-R01": E.LAG[i] = 2.1
            if dt == "2026-12-21": E.LAG[i] = 2.1 if r == "20261221-R01" else 2.2
        E.S2[:] = np.where(np.isfinite(z_s2raw), z_s2raw, E.LAG)
    if force_s2:
        for i, r in enumerate(E.rid_y):
            if r in fwd_set: E.S2[i] = 3.0
    try:
        raw = E.raw_y(use_s2, k, m)
        out = {}
        for rid in fwd:
            L = E.layer[rid]
            if L == "Y": box = E.ybox(rid, raw)
            elif L == "O_normal": box = E.obox(rid, ov)
            else:
                box = E.graded_new.get(rid)
                if box is None: box = frozenset(int(x) for x in graded_k.loc[rid, "box_A"].split("-"))
            out[rid] = "-".join(map(str, sorted(box)))
        return out
    finally:
        E.S2[:] = S2_save; E.LAG[:] = LAG_save

z_s2raw = np.load(f"{MY}/work/y_walk_ext_20261221.npz", allow_pickle=True)["S2_raw"]
fwd_set = set(fwd)

# production displayed boxes (recommendations.json in the deployed repo, generated 2026-12-20 06:49 JST)
prod = {}
RP = "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/recommendations.json"
rj = json.load(open(RP))
for x in rj["races"]:
    if x["race_date"] >= "2026-12-20":
        prod[x["race_id"]] = dict(box="-".join(map(str, sorted(int(h.split("番")[0]) for h in x["selection_meta"]["box_horses"]))),
                                  moisture=x.get("moisture", {}).get("model_selection_pct"), recommended=x.get("recommended"))

kA = {f: pd.read_csv(f"{KW}/bases_new_{f}.csv", dtype=str).set_index("rid") for f in ("asis", "fc")}

res = dict(generated_note="Y heavy-int top-10 forward picks for 12/20-12/21 (pre-race, no results). Read-only.",
           top10={c: params[c] for c in TOP10}, races={}, scenarios={})
for moist in ("asis", "fc"):
    for force in (False, True):
        key = f"{moist}_{'S2forced3' if force else 'actualS2'}"
        sc = {}
        for base in BASES:
            b0 = boxes(base, force_s2=force, moisture=moist)
            cb = {c: boxes(base, params[c]["k"], params[c]["m"], force_s2=force, moisture=moist) for c in TOP10}
            sc[base] = dict(base_boxes=b0, cand_boxes=cb,
                            changed_vs_base={c: [r for r in fwd if cb[c][r] != b0[r]] for c in TOP10})
        # cross-check base vs k_top3mass bases (only meaningful for actual S2)
        if not force:
            sc["base_check_vs_k_top3mass"] = {
                "SEL_PICK_mismatch": [r for r in fwd if sc["SEL_PICK"]["base_boxes"][r] != kA[moist].loc[r, "box_A"]],
                "SEL_PICK_nos2_mismatch": [r for r in fwd if sc["SEL_PICK_nos2"]["base_boxes"][r] != kA[moist].loc[r, "box_B"]]}
        res["scenarios"][key] = sc

for r in fwd:
    ix = E.by_rid[r]
    res["races"][r] = dict(date=E.date[r], layer=E.layer[r], S2_eff_asis=float(E.S2[ix][0]), LAG_asis=float(E.LAG[ix][0]),
                           yhat=float(E.yhat.get(r, np.nan)), production_displayed_box=prod.get(r, {}).get("box"),
                           production_moisture_forecast_pct=prod.get(r, {}).get("moisture"),
                           production_recommended=prod.get(r, {}).get("recommended"))
res["s2_status"] = dict(
    S2_raw_recorded_forward=int(np.isfinite(z_s2raw[np.isin(E.rid_y, fwd)]).sum()),
    max_S2_eff_forward_asis=float(max(res["races"][r]["S2_eff_asis"] for r in fwd)),
    production_forecast_pct={"2026-12-20": 2.1, "2026-12-21": 2.2},
    note="12/20・12/21 は S2 実測が未記録で、S2_eff は LAG（asis 1.6〜2.4 / 予報補完 2.1〜2.4）。発走前予報 2.1%/2.2% < 3.0% のため S2≥3.0 は非発動見込み。'S2forced3' は 12/20-21 全レースで S2_eff=3.0 と仮定した感度分析。")
res["production_note"] = ("recommendations.json（本番表示）の3頭BOXは、≤3歳・≥4歳平場の多くで k_top3mass / 本検証の SEL_PICK 再構成BOXと一致しない（本番表示は SEL_PICK 適用前の旧構成の可能性）。"
                          "本検証の比較基準は SEL_PICK 再構成（box_A、k_top3mass_forward_20261220 と一致確認済み）。")
res["inputs_sha256"] = {p: sha(p) for p in [f"{MY}/outputs/per_race_all_candidates.csv", f"{MY}/work/y_walk_ext_20261221.npz",
                                             f"{MY}/work/o_scores_ext_20261221.json", f"{KW}/bases_new_asis.csv", f"{KW}/bases_new_fc.csv", RP,
                                             f"{MY}/outputs/candidates_table.csv"]}
outp = f"{MY}/outputs/forward_picks_20261220_1221.json"
json.dump(res, open(outp, "w"), indent=1, ensure_ascii=False)
open(outp + ".sha256", "w").write(f"{sha(outp)}  forward_picks_20261220_1221.json\n")

for key, sc in res["scenarios"].items():
    print("==", key, sc.get("base_check_vs_k_top3mass"))
    for base in BASES:
        print("  ", base, {c: sc[base]["changed_vs_base"][c] for c in TOP10})
print("forward sha256", sha(outp))
