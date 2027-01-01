#!/usr/bin/env python3
"""11月8日〜12月30日の ≥4歳平場 点数CSV（前日帯 yhat 版＝本体、朝S1版＝参考列）、層別集計、1月2日・3日の結合CSVと12R追記CSV。"""
import sys, json, pickle, math, importlib.util
import numpy as np, pandas as pd
OUT = "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2"; sys.path.insert(0, OUT)
import age4flat_daily as AD
sp = importlib.util.spec_from_file_location("RC", "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/fetch_racecard_kit.py"); RC = importlib.util.module_from_spec(sp); sp.loader.exec_module(RC)
kws = RC.grade_keywords()
D = pickle.load(open(f"{OUT}/fe_from_oct.pkl", "rb")); fe = {r["rid"]: r for r in D["fe_new"]}; moist = D["moist"]
MJ = json.load(open(f"{OUT}/frozen_model_oct_nov2026.json"))["2026-11"]; mu, sd, beta = (np.array(MJ[k]) for k in ("mu", "sd", "beta"))
ALL, _, _, _ = AD.load_history(AD.DEFAULT_OFFICIAL); CU = AD.class_up_map(ALL); nm = {r['rid']: r['name'] for r in ALL}; src = {r['rid']: r for r in ALL}
# 層: キット（H_prev）と同じく、カウントダウン平場は O_normal。重賞 = is_graded かつ カウントダウンでない
def layer(rid):
    r = fe[rid]
    if r['rtype'] != 'pure_O': return 'Y' if r['rtype'] == 'pure_Y' else 'mixed'
    n = nm.get(rid, '') or ''
    if RC.is_graded(n, kws) and not AD.is_countdown(n): return 'O_graded'
    return 'O_normal(countdown)' if AD.is_countdown(n) else 'O_normal'
last = {}
for rid, (d, n, m) in sorted(moist.items(), key=lambda x: (x[1][0], x[1][1])):
    if m is not None: last[d] = m
dates_all = sorted(last)
ML = json.load(open('/workspace/banma_results_20261228_publish/live/moisture_prediction_log.json'))['races']
def morn(rid, d):
    e = ML.get(rid); s1 = ((e or {}).get('v2') or {}).get('stage1') or {}
    if s1.get('value') is not None and s1.get('saved_at') and e.get('scheduled_start_at') and s1['saved_at'] < e['scheduled_start_at']: return float(s1['value']), 'S1'
    prev = [x for x in dates_all if x < d]; return float(last[prev[-1]]), 'prev_meeting_final'
newr = sorted([rid for rid in fe if rid >= "20261108" and layer(rid) in ('O_normal', 'O_normal(countdown)')])
DAY = {}
for d in sorted({fe[r]['date'] for r in newr}):
    prev = [x for x in dates_all if x < d]; L = last[prev[-1]]; P0, u = AD.p0_fetch(d); DAY[d] = dict(prev_meeting=prev[-1], L=L, P0_mm=P0, yhat=AD.yhat_of(L, P0), P0_source=u)
out = []; rs = []
for rid in newr:
    r = fe[rid]; d = r['date']; u = [x['no'] for x in r['rows']]
    sc = ((np.array([[x['f'][k] for k in AD.FEATS] for x in r['rows']]) - mu) / sd) @ beta
    c = np.array([CU[(rid, no)] for no in u]); z = AD.zin(c); mm, msrc = morn(rid, d); res = {}
    for tag, m in (("yhat", DAY[d]['yhat']), ("morn", mm)):
        w = AD.wv(m); fin = sc - AD.CU_COEF * w * z; res[tag] = (m, w, fin, sorted(u[j] for j in AD.plbox(fin)))
    rk = np.argsort(-res['yhat'][2]).argsort() + 1
    for j, no in enumerate(u):
        out.append(dict(日付=d, レース=rid, 馬=no, スコア=round(float(res['yhat'][2][j]), 6), 順位=int(rk[j]), BOXの3頭='-'.join(map(str, res['yhat'][3])), O_H50基礎=round(float(sc[j]), 6),
                        class_up=c[j], 水分_前日帯yhat=round(res['yhat'][0], 4), 補正重み=res['yhat'][1], スコア_朝水分版=round(float(res['morn'][2][j]), 6), BOX_朝水分版='-'.join(map(str, res['morn'][3])),
                        朝水分=res['morn'][0], 朝水分の出所=msrc, 層=layer(rid)))
    sr = src[rid]; t3 = {h['no'] for h in sr['horses'] if h['finish'] in (1, 2, 3)}
    pay = lambda b: sum(y for c_, y in zip(sr['trifecta'], sr['tri_yen']) if set(c_) == set(b))
    rs.append(dict(date=d, rid=rid, layer=layer(rid), n=len(u), box='-'.join(map(str, res['yhat'][3])), box_morn='-'.join(map(str, res['morn'][3])), w=res['yhat'][1], w_morn=res['morn'][1], morn_src=msrc,
                   hit=int(pay(res['yhat'][3]) > 0), pay=pay(res['yhat'][3]), hit_morn=int(pay(res['morn'][3]) > 0), pay_morn=pay(res['morn'][3]), inbox_top3=len(set(res['yhat'][3]) & t3), off=moist[rid][2]))
C = pd.DataFrame(out); C.to_csv(f"{OUT}/age4flat_scores_20261108_20261230.csv", index=False, encoding="utf-8-sig")
S = pd.DataFrame(rs); S.to_csv(f"{OUT}/age4flat_race_summary_20261108_20261230.csv", index=False)
def agg(g): return dict(R=len(g), 的中=int(g.hit.sum()), 的中率=round(g.hit.mean() * 100, 1), 回収率=round(g.pay.sum() / 600 / len(g) * 100, 1), 頭0=int((g.inbox_top3 == 0).sum()), 頭1=int((g.inbox_top3 == 1).sum()),
                        頭2=int((g.inbox_top3 == 2).sum()), 頭3=int((g.inbox_top3 == 3).sum()), 朝版的中=int(g.hit_morn.sum()), 朝版回収率=round(g.pay_morn.sum() / 600 / len(g) * 100, 1))
band = lambda m: 'normal(<1.8)' if m < 1.8 else ('rain(1.8-3.0)' if m < 3.0 else 'heavy(>=3.0)')
S['band_off'] = S.off.map(band)
ST = {'全体': agg(S), '従来83R（カウントダウン除く）': agg(S[S.layer == 'O_normal']), 'カウントダウン平場': agg(S[S.layer != 'O_normal']),
      'band_off': {k: agg(g) for k, g in S.groupby('band_off')}, 'w': {str(k): agg(g) for k, g in S.groupby('w')}, 'month': {k: agg(g) for k, g in S.groupby(S.date.str[:7])},
      'box_differ_morn': int((S.box != S.box_morn).sum()), 'morn_src': S.morn_src.value_counts().to_dict(), 'days': DAY}
json.dump(ST, open(f"{OUT}/strata_20261108_20261230.json", "w"), ensure_ascii=False, indent=1)
print("CSV", len(C), "rows", len(S), "races", S.date.nunique(), "days", S.date.min(), S.date.max(), "layers", S.layer.value_counts().to_dict())
for k in ('全体', '従来83R（カウントダウン除く）', 'カウントダウン平場'): print(k, ST[k])
for k in ('band_off', 'w'):
    for kk, v in ST[k].items(): print(k, kk, v)
print('box_differ_morn', ST['box_differ_morn'], ST['morn_src'])
# ---- 1月2日・3日
J = pd.concat([pd.read_csv(f"{OUT}/daily_20270102/age4flat_scores.csv"), pd.read_csv(f"{OUT}/daily_20270103_copy/age4flat_scores.csv")])
J.to_csv(f"{OUT}/age4flat_scores_20270102_20270103_provisional.csv", index=False, encoding="utf-8-sig")
A = J[J.レース.str.endswith('-R12')].copy(); A['層の扱い'] = 'ばんえい記念カウントダウン平場（出走表ではO_graded）→≥4歳平場として凍結版で点数化'
A.to_csv(f"{OUT}/age4flat_scores_20270102_20270103_R12_addendum.csv", index=False, encoding="utf-8-sig")
print(J.groupby('日付').レース.nunique().to_dict(), len(J)); print(A.groupby('レース').agg(n=('馬', 'size'), box=('BOXの3頭', 'first'), y=('水分_前日帯yhat', 'first'), w=('補正重み', 'first')).to_string())
O = pd.read_csv('/workspace/banma-hyo/ops/h_daily/out/20270103/age4flat_scores.csv'); Cc = pd.read_csv(f"{OUT}/daily_20270103_copy/age4flat_scores.csv")
print('ops vs copy maxdiff', float((O.スコア - Cc.スコア).abs().max()), (O.BOXの3頭 == Cc.BOXの3頭).all())
