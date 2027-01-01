#!/usr/bin/env python3
"""Dump card 17 features + R5_elo (read-only reuse of 03_walk_O.py upstream)."""
import sys, os, json
os.environ.setdefault("OMP_NUM_THREADS","1")
for p in ["/workspace/banma_band_winner_profiles/shared","/workspace/banma_heavy_track/explore_loop_20261201/scripts","/workspace/banma_fieldlevel/scripts","/workspace/banma_card_horse_score_experiment"]:
    sys.path.insert(0,p)
import numpy as np, pipeline as P, fl_features as F
SRC="/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
uni=json.load(open(f"{SRC}/races_unified_20261214.json"))
fr=P.build_features(uni)
_,rel=F.build(uni)
elo_cols=F.colnames("R5_elo")
out={}
for r in fr:
    rows={}
    for x in r["rows"]:
        f={k:(None if x["f"].get(k) is None or not np.isfinite(float(x["f"][k])) else float(x["f"][k])) for k in P.F1 if k in x["f"]}
        v=rel[(r["rid"],int(x["no"]))]["R5_elo"]
        for k,val in zip(elo_cols,v): f[k]=float(val)
        rows[int(x["no"])]=f
    out[r["rid"]]=dict(date=r["date"],rtype=r.get("rtype"),rows=rows)
json.dump(out,open("outputs/card_features_20261214.json","w"))
k=next(iter(out)); print(len(out), k, out[k]["rtype"], list(out[k]["rows"].items())[0])
