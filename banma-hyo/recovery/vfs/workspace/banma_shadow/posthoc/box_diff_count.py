#!/usr/bin/env python3
"""POST-HOC: how often shadow_live box differs from control_live (same inputs as realistic_inputs_backtest.py)."""
import sys, json, csv
from pathlib import Path
import numpy as np
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")
import engine_ex as E
OUT = Path(__file__).parent
CF = {"control_live": {"feats": ["29", "ex"], "msrc": "V1", "sw": "S2"},
      "shadow_live": {"feats": ["29", "ex"], "msrc": "V1", "sw": "S2", "tr_rain": "OWNTR", "heavy": 3.0, "hmode": "int", "hgate": "S2"}}
D = E.Data()
AM = Path("/workspace/banma_age_models/outputs")
races = list(csv.DictReader(open(AM / "race_index.csv"))); targets = json.load(open(AM / "race_targets.json"))
def pay(rid, box):
    b = frozenset(box); return sum(int(p["yen"]) for p in targets[rid]["trifecta"] if frozenset(int(x) for x in p["combo"]) == b)
boxes = {}
for name, cfg in CF.items():
    with np.errstate(all="ignore"): raw, used = E.run_pool(D, cfg, D.is_y, D.row_layer == "Y")
    ords = E.orders_from(D, raw, cfg, [r["rid"] for r in races if r["layer"] == "Y"])
    boxes[name] = {r["rid"]: ((ords.get(r["rid"]) if r["layer"] == "Y" else None) or [int(x) for x in r["current_order"].split("-")])[:3] for r in races}
out = {"label": "POST-HOC walk-forward (not pre-race)"}
for per, lo, hi in [("select_2023_24", "2023-01-02", "2024-12-31"), ("confirm_2025_26", "2025-01-01", "2026-11-07")]:
    st = {}
    for lay in ["ALL", "Y"]:
        rs = [r for r in races if lo <= r["date"] <= hi and (lay == "ALL" or r["layer"] == lay)]
        c = {"races": len(rs), "same_box": 0, "overlap2": 0, "overlap1": 0, "overlap0": 0, "only_control_hit": 0, "only_shadow_hit": 0, "both_hit": 0}
        for r in rs:
            a, b = boxes["control_live"][r["rid"]], boxes["shadow_live"][r["rid"]]
            ov = len(set(a) & set(b))
            c["same_box" if ov == 3 else f"overlap{ov}"] += 1
            ha, hb = pay(r["rid"], a) > 0, pay(r["rid"], b) > 0
            if ha and hb: c["both_hit"] += 1
            elif ha: c["only_control_hit"] += 1
            elif hb: c["only_shadow_hit"] += 1
        st[lay] = c
    out[per] = st
(OUT / "box_diff_count.json").write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps(out, ensure_ascii=False, indent=1))
