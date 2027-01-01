#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""区分B補足: 1頭絡み密集日を k1>=8R（上位8.1%、上位10%に最も近い閾値）で再定義し、0頭絡み密集日（>=3R）と比較。
あわせて 1頭絡みレースの取りこぼし馬の前走大敗率、層内での年齢・履歴シグナルを確認。"""
import json, hashlib, pickle
import numpy as np, pandas as pd
from scipy import stats
V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/one_hit_vs_zero_hit_20261228'
rng = np.random.default_rng(20261228)
NSIM = 20000
D = pd.read_csv(f'{OUT}/daily_summary.csv')
R = pd.read_csv(f'{OUT}/race_level_h_prev_all3.csv')
H = pd.read_csv(f'{OUT}/_horse_level_h_prev_all3.csv')
S = pickle.load(open(f'{OUT}/_stage2.pkl', 'rb'))
HG = ['0的中日（全敗日）', '1的中日', '2+的中日']
R['k0'] = (R.cat == '0頭絡み').astype(int); R['k1'] = (R.cat == '1頭絡み').astype(int)
R['year'] = R.date.str[:4].astype(int)
for c in ['k0', 'k1']:
    R[f'p_{c}'] = R.groupby(['year', 'layer'])[c].transform('mean')
dates = list(D.date)
sims = {}
for c in ['k0', 'k1']:
    dr = rng.random((NSIM, len(R))) < R[f'p_{c}'].values
    sims[c] = np.stack([dr[:, np.where(R.date.values == d)[0]].sum(1) for d in dates], 1)

D['dense_k1_ge8'] = (D.k1 >= 8).astype(int)
D['dense_k1_ge7'] = (D.k1 >= 7).astype(int)
out = {}
for nm, flag, c, thr in [('1頭絡み≥8R（上位8.1%）', 'dense_k1_ge8', 'k1', 8), ('1頭絡み≥7R（上位21.1%）', 'dense_k1_ge7', 'k1', 7)]:
    s = (sims[c] >= thr).sum(1); o = int(D[flag].sum())
    out[nm] = dict(obs=o, share_pct=round(o/len(D)*100, 2), exp=round(float(s.mean()), 2), sd=round(float(s.std()), 2),
                   p=round(float((np.abs(s - s.mean()) >= abs(o - s.mean()) - 1e-9).mean()), 4))
print(out)
rows = []
groups = {'1頭絡み密集日（≥8R・上位8.1%）': D.dense_k1_ge8 == 1, '1頭絡み≥7R日（上位21.1%）': D.dense_k1_ge7 == 1, '1頭絡み≥6R日': D.dense_k1_6 == 1,
          '0頭絡み密集日（≥3R）': D.dense_k0_3 == 1, '全開催日': pd.Series(True, index=D.index)}
for nm, m in groups.items():
    s = D[m]
    rec = dict(区分=nm, 日数=len(s), 平均的中数=round(s.hits.mean(), 3))
    for g in HG:
        rec[g] = int((s.hit_group == g).sum()); rec[g + '_pct'] = round((s.hit_group == g).mean()*100, 2)
    rec.update(平均0頭絡み=round(s.k0.mean(), 3), 平均1頭絡み=round(s.k1.mean(), 3), 平均2頭絡み=round(s.k2.mean(), 3),
               日平均回収率_pct=round(s.roi_pct.mean(), 2), 日中央値回収率_pct=round(s.roi_pct.median(), 2),
               回収率100pct以上の日_pct=round((s.roi_pct >= 100).mean()*100, 2), 区分合計回収率_pct=round(s.pay.sum()/(s.n.sum()*600)*100, 2))
    for f in ['moist_mean', 'yhat', 'share_le3', 'field_mean', 'gap14_mean', 'gap34_mean']:
        rec[f] = round(float(s[f].mean()), 4)
    rows.append(rec)
DB = pd.DataFrame(rows)
tests = []
for nm, flag in [('1頭絡み密集日（≥8R・上位8.1%）', 'dense_k1_ge8'), ('1頭絡み≥7R日（上位21.1%）', 'dense_k1_ge7'), ('0頭絡み密集日（≥3R）', 'dense_k0_3')]:
    for f in ['moist_mean', 'moist_range', 'yhat', 'share_le3', 'field_mean', 'gap14_mean', 'gap34_mean', 'roi_pct', 'hits']:
        a = D.loc[D[flag] == 1, f].dropna(); b = D.loc[D[flag] == 0, f].dropna()
        rec = dict(密集区分=nm, feature=f, 密集平均=round(a.mean(), 4), その他平均=round(b.mean(), 4), MW_p=round(float(stats.mannwhitneyu(a, b).pvalue), 4))
        for per, m in [('train', D.year <= 2025), ('test2026', D.year == 2026)]:
            rec[f'{per}_差'] = round(float(D.loc[m & (D[flag] == 1), f].mean() - D.loc[m & (D[flag] == 0), f].mean()), 4)
        tests.append(rec)
    for col in ['moist_mean_band', 'season', 'dow', 'year', 'share_le3_band']:
        ct = pd.crosstab(D[col], D[flag]); chi2, p, _, _ = stats.chi2_contingency(ct)
        tests.append(dict(密集区分=nm, feature=f'{col}（均質性）', MW_p=round(float(p), 4)))
    # lag1
    x = D[flag].values.astype(float); obs = np.corrcoef(x[:-1], x[1:])[0, 1]; cnt = 0
    for _ in range(5000):
        xp = x.copy()
        for y in D.year.unique():
            m = (D.year == y).values; xp[m] = rng.permutation(xp[m])
        if abs(np.corrcoef(xp[:-1], xp[1:])[0, 1]) >= abs(obs): cnt += 1
    tests.append(dict(密集区分=nm, feature='lag1自己相関', 密集平均=round(float(obs), 4), MW_p=round((cnt+1)/5001, 4)))
    ov = pd.crosstab(D[flag], D.dense_k0_3)
    if flag != 'dense_k0_3':
        _, pf = stats.fisher_exact(ov)
        both = int(((D[flag] == 1) & (D.dense_k0_3 == 1)).sum())
        exp_both = float(D[flag].mean() * D.dense_k0_3.mean() * len(D))
        tests.append(dict(密集区分=nm, feature='0頭絡み密集日との重なり', 密集平均=both, その他平均=round(exp_both, 2), MW_p=round(float(pf), 4)))
DB.to_csv(f'{OUT}/day_dense_comparison.csv', index=False, encoding='utf-8-sig')
pd.DataFrame(tests).to_csv(f'{OUT}/day_dense_feature_tests.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 200)
print(DB.T.to_string()); print(pd.DataFrame(tests).to_string())

# 条件別密集率
tb = []
for col in ['moist_mean_band', 'season', 'year', 'dow', 'share_le3_band', 'yhat_band']:
    t = D.groupby(col, dropna=False).agg(days=('hits', 'size'), k1_ge8=('dense_k1_ge8', 'sum'), k1_ge7=('dense_k1_ge7', 'sum'), k1_ge6=('dense_k1_6', 'sum'), k0_ge3=('dense_k0_3', 'sum')).reset_index()
    for c in ['k1_ge8', 'k1_ge7', 'k1_ge6', 'k0_ge3']:
        t[c + '_pct'] = (t[c] / t.days * 100).round(2)
    t.insert(0, '軸', col); tb.append(t)
pd.concat(tb).to_csv(f'{OUT}/day_dense_by_condition.csv', index=False, encoding='utf-8-sig')

# AUC for k1>=8
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
morning = ['yhat', 'prev_meeting_moist', 'moist_change_prev', 'yhat_minus_prev_moist', 'share_le3', 'n_graded', 'field_mean', 'gap14_mean', 'day_in_meeting']
featsets = {'朝情報': morning, '朝情報＋前開催日の結果': morning + ['prev_day_allmiss', 'prev_day_k0_new', 'prev_day_k1', 'prev_day_hits'],
            '参考: 当日公式水分込み': morning + ['moist_mean', 'moist_range']}
tr = (D.year <= 2025).values; te = (D.year == 2026).values
auc_rows = []
y = D.dense_k1_ge8.values
for fn, fs in featsets.items():
    X = D[fs].astype(float).values
    pipe = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
    pipe.fit(X[tr], y[tr])
    pte = pipe.predict_proba(X[te])[:, 1]; yte = y[te]
    a_te = roc_auc_score(yte, pte)
    bs = []
    for _ in range(2000):
        ii = rng.integers(0, len(yte), len(yte))
        if 0 < yte[ii].sum() < len(ii): bs.append(roc_auc_score(yte[ii], pte[ii]))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    q1, q2 = np.quantile(pte, [1/3, 2/3])
    auc_rows.append(dict(目的='1頭絡み密集日（≥8R・上位8.1%）', 特徴量=fn, 陽性日数_全体=int(y.sum()), 学習AUC=round(roc_auc_score(y[tr], pipe.predict_proba(X[tr])[:, 1]), 3),
                         確認2026AUC=round(a_te, 3), CI95_low=round(float(lo), 3), CI95_high=round(float(hi), 3),
                         確認2026陽性率_pct=round(float(yte.mean())*100, 2), 高リスク1_3_該当率_pct=round(float(yte[pte >= q2].mean())*100, 2), 低リスク1_3_該当率_pct=round(float(yte[pte <= q1].mean())*100, 2)))
A = pd.read_csv(f'{OUT}/day_identification_auc.csv')
A = pd.concat([A, pd.DataFrame(auc_rows)], ignore_index=True)
A.to_csv(f'{OUT}/day_identification_auc.csv', index=False, encoding='utf-8-sig')
print(pd.DataFrame(auc_rows).to_string())

# 取りこぼし馬の前走大敗（結果側の記述）
miss = H[(H.placed == 1) & (H.in_box == 0)].copy()
miss['period'] = np.where(miss.year <= 2025, 'train', 'test2026')
rows = []
for per in ['全期間', 'train', 'test2026']:
    for c in ['0頭絡み', '1頭絡み', '2頭絡み']:
        s = miss[(miss.cat == c) & ((miss.period == per) if per != '全期間' else True)]
        known = s[s.prev_bad.notna()]
        byrace = s.groupby('rid').prev_bad.sum()
        rows.append(dict(期間=per, 区分=c, 取りこぼし馬=len(s), 前走あり=len(known), 取りこぼし馬の前走大敗率_pct=round(known.prev_bad.mean()*100, 2),
                         レースあたり取りこぼし前走大敗数=round(byrace.mean(), 3), 取りこぼし前走大敗2頭以上のレース_pct=round((byrace >= 2).mean()*100, 2)))
MP = pd.DataFrame(rows); print(MP.to_string())
MP.to_csv(f'{OUT}/missed_horse_prev_bad.csv', index=False, encoding='utf-8-sig')

# 1頭絡みの「当たった1頭」の前走・騎手（記述）
hit1 = H[(H.cat == '1頭絡み') & (H.in_box == 1) & (H.placed == 1)]
boxmiss1 = H[(H.cat == '1頭絡み') & (H.in_box == 1) & (H.placed == 0)]
print('hit1 prev_bad', round(hit1.prev_bad.mean(), 3), 'box missed prev_bad', round(boxmiss1.prev_bad.mean(), 3))

D.to_csv(f'{OUT}/daily_summary.csv', index=False, encoding='utf-8-sig')
S['dense_ge8'] = out
pickle.dump(S, open(f'{OUT}/_stage2.pkl', 'wb'))

# integrity
PROT = [f'{V}/{repo}/frontend/src/data/{f}' for repo in ['pipeline_deploy_20261228/repo', 'proposal1_prod_20261227/repo', 'prev_weight_prod_deploy_20261228/repo']
        for f in ['learned_model.json', 'learned_model_y_signals_p9.json', 'learned_model_rain.json']]
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
exp = {'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
       'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
       'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
integ = {p: dict(sha256=sha(p), expected=exp[p.split('/')[-1]], unchanged=sha(p) == exp[p.split('/')[-1]]) for p in PROT}
json.dump(integ, open(f'{OUT}/protected_check.json', 'w'), ensure_ascii=False, indent=1)
print('protected all unchanged:', all(v['unchanged'] for v in integ.values()))
