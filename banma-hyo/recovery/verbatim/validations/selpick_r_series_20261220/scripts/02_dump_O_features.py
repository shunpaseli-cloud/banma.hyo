#!/usr/bin/env python3
"""Dump O card features (17 + R5_elo) with band/finish/status for PL walk-forward. Read-only inputs."""
import sys, os, json, pickle
os.environ.setdefault("OMP_NUM_THREADS", "1")
for p in ["/workspace/banma_band_winner_profiles/shared","/workspace/banma_heavy_track/explore_loop_20261201/scripts","/workspace/banma_fieldlevel/scripts","/workspace/banma_card_horse_score_experiment"]:
    sys.path.insert(0, p)
import numpy as np, pipeline as P, fl_features as F
SRC = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
uni = json.load(open(f"{SRC}/races_unified_20261214.json"))
fr = P.build_features(uni)
_, rel = F.build(uni)
elo_cols = F.colnames("R5_elo")
for r in fr:
    for x in r["rows"]:
        v = rel[(r["rid"], int(x["no"]))]["R5_elo"]
        for k, val in zip(elo_cols, v):
            x["f"][k] = float(val)
FEATS = list(P.F1) + elo_cols
pickle.dump(dict(fr=fr, feats=FEATS), open("../outputs/o_features_20261214.pkl", "wb"))
r = [r for r in fr if r["rtype"] == "pure_O"][-1]
print(len(fr), FEATS, r["rid"], r["rows"][0])
