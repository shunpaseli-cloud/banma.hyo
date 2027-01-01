#!/usr/bin/env python3
"""(1) 11月7日以前の一致確認（10月・11月1〜7日の ≥4歳平場） (2) 11月8日〜12月30日の点数CSV（前日帯 yhat 版＋朝S1版の参考列）と層別集計
凍結版の定義: H_prev ≥4歳平場 = o_base O_H50 + (o_boxes PROD.score − PROD.base)"""
import sys, json, pickle, math
import numpy as np, pandas as pd
sys.path.insert(0, "/workspace/banma_exp_age4_retrain/scripts")
from common import *
OUT = "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2"; sys.path.insert(0, OUT)
import age4flat_daily as AD
sys.path.insert(0, '/workspace/banma_band_winner_profiles/prevday_v2/kit'); import lib_frame as LF
D = pickle.load(open(f"{OUT}/fe_from_oct.pkl", "rb")); fe = {r["rid"]: r for r in D["fe_new"]}; moist = D["moist"]
MJ = json.load(open(f"{OUT}/frozen_model_oct_nov2026.json")); MOD = {mo: (np.array(v["mu"]), np.array(v["sd"]), np.array(v["beta"])) for mo, v in MJ.items()}
def score(r, mo): mu, sd, beta = MOD[mo]; return ((np.array([[x['f'][k] for k in FEATS_ELO] for x in r['rows']]) - mu) / sd) @ beta
ob = np.load("/workspace/banma_seasonal_v3_20261214/outputs/o_base.npz"); K = Kit(); LK = LF.Frame(); assert len(K.feat) == len(LK.u)
bx = pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl', 'rb')); delta = bx['PROD']['score'] - bx['PROD']['base']
KR = pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv').set_index('rid')
# ---- class_up は AD.class_up_map（age4ClassUpWet.js 定義）で全期間から再計算し、キットの class_up 列と照合
ALL, _, _, _ = AD.load_history(AD.DEFAULT_OFFICIAL); CU = AD.class_up_map(ALL)
rows = []; rr = []
for i, rid in enumerate(K.races.rid.values):
    d = K.date[i]
    if K.layer[i] != "O_normal" or d < "2026-10-01": continue
    s_, e_ = K.start[i], K.end[i]; r = fe[rid]; u = list(K.u[s_:e_]); assert u == [x["no"] for x in r["rows"]], rid
    sc = score(r, d[:7]); yh = float(KR.pred_prevday_moisture[rid]); w = AD.wv(yh)
    c = np.array([CU[(rid, no)] for no in u]); kc = LK.col('class_up')[s_:e_]
    fin = sc - AD.CU_COEF * w * AD.zin(c); fz = ob["O_H50"][s_:e_] + delta[s_:e_]
    be = sorted(u[j] for j in AD.plbox(fin)); bf = sorted(u[j] for j in AD.plbox(fz)); bp = sorted(int(x) for x in bx['PROD']['box'][i])
    for j, no in enumerate(u): rows.append(dict(date=d, rid=rid, no=no, ext_base=sc[j], frozen_base=ob["O_H50"][s_ + j], ext_final=fin[j], frozen_final=fz[j], class_up_ext=c[j], class_up_kit=kc[j]))
    rr.append(dict(date=d, rid=rid, yhat=yh, w=w, box_ext="-".join(map(str, be)), box_frozen="-".join(map(str, bf)), box_prod_pkl="-".join(map(str, bp)), same=be == bf))
A = pd.DataFrame(rows); AR = pd.DataFrame(rr)
A.to_csv(f"{OUT}/agree_horse_oct_nov7.csv", index=False); AR.to_csv(f"{OUT}/agree_race_oct_nov7.csv", index=False)
res = {}
for nm, m, mr in (("Nov1-7", A.date >= "2026-11-01", AR.date >= "2026-11-01"), ("Oct", A.date < "2026-11-01", AR.date < "2026-11-01")):
    a = A[m]; ar = AR[mr]
    res[nm] = dict(races=int(len(ar)), horses=int(len(a)), dates=sorted(ar.date.unique().tolist()) if nm == "Nov1-7" else f"{ar.date.min()}..{ar.date.max()}",
                   corr_base=float(np.corrcoef(a.ext_base, a.frozen_base)[0, 1]), maxdiff_base=float((a.ext_base - a.frozen_base).abs().max()),
                   corr_final=float(np.corrcoef(a.ext_final, a.frozen_final)[0, 1]), maxdiff_final=float((a.ext_final - a.frozen_final).abs().max()),
                   box_agree=float(ar.same.mean()), n_box_mismatch=int((~ar.same).sum()), class_up_agree=float(np.mean(np.isclose(a.class_up_ext, a.class_up_kit, equal_nan=True))))
print(json.dumps(res, ensure_ascii=False, indent=1), flush=True); json.dump(res, open(f"{OUT}/agree.json", "w"), ensure_ascii=False, indent=1)
# ---- 水分: L（前の開催日の最終R公式）, P0（Open-Meteo 前日発行）, 朝S1（本番ログ v2.stage1、発走前に保存されたもののみ。無ければ前開催日最終の公式）
last = {}
for rid, (d, n, m) in sorted(moist.items(), key=lambda x: (x[1][0], x[1][1])):
    if m is not None: last[d] = m
for rid, r in KR.iterrows():   # 11月7日以前の開催日の最終水分もキットから（公式実測）
    pass
ML = json.load(open('/workspace/banma_results_20261228_publish/live/moisture_prediction_log.json'))['races']
newr = sorted([rid for rid, r in fe.items() if rid >= "20261108" and r["rtype"] == "pure_O"])
# 層: 重賞（O_graded）の判定は本番キットと同じ規則が必要 → 出走表スクリプトの layer 判定関数を使う
import importlib.util
sp = importlib.util.spec_from_file_location("RC", "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/fetch_racecard_kit.py"); RC = importlib.util.module_from_spec(sp); sp.loader.exec_module(RC)
names = {r['rid']: r['name'] for r in ALL}
def layer_of(rid):
    r = fe[rid]; nm = names.get(rid, '')
    f = getattr(RC, 'layer_of', None) or getattr(RC, 'race_layer', None)
    return f(nm, [x for x in r['rows']]) if f else None
LAYERFN = [n for n in dir(RC) if 'layer' in n.lower() or 'grade' in n.lower()]
print("racecard layer fns", LAYERFN)
json.dump(dict(newr=newr, names={k: names.get(k) for k in newr}), open(f"{OUT}/_newr_tmp.json", "w"), ensure_ascii=False)
