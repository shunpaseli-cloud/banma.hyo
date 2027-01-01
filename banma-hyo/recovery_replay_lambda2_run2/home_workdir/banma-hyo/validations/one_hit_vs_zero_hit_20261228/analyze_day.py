#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""1頭的中日・1頭絡みレース vs 0頭絡み の比較分析（現行本番 H_prev_all3、2023年1月2日〜2026年12月21日）
入力は読み取り専用。出力は本フォルダのみ。人気は事後参考のみ。当日測定馬体重・当日馬体重増減は使わない。
"""
import json, hashlib, os
import numpy as np, pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/one_hit_vs_zero_hit_20261228'
STAKE = 600
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
LOWJ = {'中山直樹', '松本秀克', '村上章'}
TOPJ = {'鈴木恵介', '阿部優哉', '今井千尋'}
rng = np.random.default_rng(20261228)
NSIM = 20000

PROT = [f'{V}/{repo}/frontend/src/data/{f}' for repo in ['pipeline_deploy_20261228/repo', 'proposal1_prod_20261227/repo', 'prev_weight_prod_deploy_20261228/repo']
        for f in ['learned_model.json', 'learned_model_y_signals_p9.json', 'learned_model_rain.json']]
INPUTS = [f'{OUT}/_baseline_horse_scores.csv', f'{OUT}/_baseline_race.csv',
          f'{V}/zero_hit_deep_dive_20261227/_horse_level.csv', f'{V}/zero_hit_deep_dive_20261227/_race_level.csv',
          f'{V}/zero_hit_day_cluster_20261227/daily_summary.csv']
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
before = {p: sha(p) for p in PROT + INPUTS}
S = {}  # summary

# ---------------- load ----------------
BH = pd.read_csv(f'{OUT}/_baseline_horse_scores.csv')
BR = pd.read_csv(f'{OUT}/_baseline_race.csv')
OH = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_horse_level.csv', low_memory=False)
OR = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_race_level.csv')
OD = pd.read_csv(f'{V}/zero_hit_day_cluster_20261227/daily_summary.csv')

attr = ['race_id', 'umaban', 'horse', 'jockey', 'age', 'sex', 'sled', 'field', 'career_starts', 'prev_finish', 'prev_bad',
        'last5_mean', 'last3_top3_n', 'hist_top3_rate', 'days_since', 'prev_bw', 'prev_jockey_hist', 'jockey_change',
        'debut_in_data', 'shallow', 'popularity', 'sled_change']
H = BH.merge(OH[attr], left_on=['rid', 'umaban'], right_on=['race_id', 'umaban'], how='left').drop(columns=['race_id'])
assert H.horse.notna().all()
H = H.sort_values(['rid', 'score', 'umaban'], ascending=[True, False, True]).reset_index(drop=True)
H['model_rank'] = H.groupby('rid').cumcount() + 1
H['lowj'] = H.jockey.isin(LOWJ).astype(int)
H['topj'] = H.jockey.isin(TOPJ).astype(int)

rows = []
for _, r in BR.iterrows():
    pays = json.loads(r.pays)
    placed = set()
    for c, y in pays: placed.update(int(x) for x in c)
    box = set(int(x) for x in r.box.split('-'))
    k = len(box & placed)
    if r.hit: cat = '的中'
    elif r.deadheat: cat = '同着例外'
    else: cat = f'{k}頭絡み'
    rows.append(dict(rid=r.rid, placed='-'.join(map(str, sorted(placed))), k_placed=k, n_placed=len(placed), cat=cat,
                     trifecta_pay=max(y for c, y in pays)))
BR = BR.merge(pd.DataFrame(rows), on='rid')
BR['race_no'] = BR.rid.str[-2:].astype(int)
BR['year'] = BR.date.str[:4].astype(int)
BR['hit'] = BR.hit.astype(int)
BR = BR.merge(OR[['race_id', 'moisture', 'yhat_prevday', 'moist_band6']].rename(columns={'race_id': 'rid'}), on='rid', how='left')
BR = BR.merge(H.groupby('rid').size().rename('field').reset_index(), on='rid')

# score gaps
def gaps(g):
    s = g.score.values; sd = float(np.std(s)); n = len(s)
    return pd.Series(dict(sd=sd,
        gap14_sd=(s[0]-s[3])/sd if n > 3 and sd > 0 else np.nan,
        gap13_sd=(s[0]-s[2])/sd if n > 2 and sd > 0 else np.nan,
        gap34_sd=(s[2]-s[3])/sd if n > 3 and sd > 0 else np.nan,
        top3_vs_46_sd=(np.mean(s[:3]) - np.mean(s[3:6]))/sd if n >= 4 and sd > 0 else np.nan))
G = H.sort_values(['rid', 'model_rank']).groupby('rid').apply(gaps).reset_index()
BR = BR.merge(G, on='rid')

H['in_box'] = [int(u in set(int(x) for x in b.split('-'))) for u, b in zip(H.umaban, H.rid.map(BR.set_index('rid').box))]
placed_map = BR.set_index('rid').placed.map(lambda s: set(int(x) for x in s.split('-')))
H['placed'] = [int(u in placed_map[rid]) for rid, u in zip(H.rid, H.umaban)]
H['cat'] = H.rid.map(BR.set_index('rid').cat)
S['baseline'] = dict(races=len(BR), days=int(BR.date.nunique()), hits=int(BR.hit.sum()), cat=BR.cat.value_counts().to_dict(),
                     roi_pct=round(BR.pay.sum()/(len(BR)*STAKE)*100, 2),
                     box_ne_score_top3=BR[BR.rid == '20261219-R12'][['rid', 'box']].values.tolist())
print(S['baseline'])

# =====================================================================
# 1. 日単位
# =====================================================================
BR['k0'] = (BR.cat == '0頭絡み').astype(int)
BR['k1'] = (BR.cat == '1頭絡み').astype(int)
BR['k2'] = (BR.cat == '2頭絡み').astype(int)
BR['kdh'] = (BR.cat == '同着例外').astype(int)
def dagg(g):
    return pd.Series(dict(n=len(g), hits=int(g.hit.sum()), k0=int(g.k0.sum()), k1=int(g.k1.sum()), k2=int(g.k2.sum()),
                          kdh=int(g.kdh.sum()), pay=float(g.pay.sum()),
                          n_le3=int((g.layer == '≤3歳').sum()), n_ge4=int((g.layer == '≥4歳平場').sum()), n_graded=int((g.layer == '重賞').sum()),
                          field_mean=g.field.mean(), gap14_mean=g.gap14_sd.mean(), gap34_mean=g.gap34_sd.mean()))
D = BR.groupby('date').apply(dagg).reset_index()
for c in D.columns[1:]: D[c] = D[c].astype(float)
keep = ['date', 'year', 'month', 'season', 'dow', 'meeting_id', 'day_in_meeting', 'meeting_len', 'moist_mean', 'moist_max', 'moist_range',
        'yhat', 'prev_meeting_moist', 'moist_change_prev', 'yhat_minus_prev_moist', 'moist_mean_band', 'yhat_band', 'moist_change_band',
        'share_le3_band', 'prev_day_allmiss']
D = D.merge(OD[keep], on='date', how='left')
assert len(D) == 583 and D.year.notna().all()
D['share_le3'] = D.n_le3 / D.n
D['roi_pct'] = D.pay / (D.n * STAKE) * 100
D['hit_group'] = np.where(D.hits == 0, '0的中日（全敗日）', np.where(D.hits == 1, '1的中日', '2+的中日'))
D['k1_share'] = D.k1 / D.n
D['k0_share'] = D.k0 / D.n
HG = ['0的中日（全敗日）', '1的中日', '2+的中日']

# --- 区分A: 分布と独立期待 ---
BR['p_hit_yl'] = BR.groupby(['year', 'layer']).hit.transform('mean')
BR['p_hit_g'] = BR.hit.mean()
for c in ['k0', 'k1', 'k2']:
    BR[f'p_{c}_yl'] = BR.groupby(['year', 'layer'])[c].transform('mean')
    BR[f'p_{c}_g'] = BR[c].mean()

dates = list(D.date)
idx_by_date = {d: np.where(BR.date.values == d)[0] for d in dates}
def sim_daily(col_p, nsim=NSIM):
    """レース独立（年×層別確率）で各日の件数を nsim 回シミュレート"""
    p = BR[col_p].values
    out = np.zeros((nsim, len(dates)), int)
    draws = rng.random((nsim, len(BR))) < p
    for j, d in enumerate(dates):
        out[:, j] = draws[:, idx_by_date[d]].sum(1)
    return out
sim_hits = sim_daily('p_hit_yl')
sim_k0 = sim_daily('p_k0_yl')
sim_k1 = sim_daily('p_k1_yl')

def pois_binom_day_probs(p, nmax):
    """独立だが確率が異なる場合の日次件数分布（畳み込み）"""
    dist = np.zeros(nmax + 1); dist[0] = 1
    for q in p:
        dist = np.convolve(dist, [1 - q, q])[:nmax + 1]
    return dist
exp_hit_dist = np.zeros(8)
for d in dates:
    p = BR.loc[idx_by_date[d], 'p_hit_yl'].values
    dd = pois_binom_day_probs(p, 7)
    exp_hit_dist[:len(dd)] += dd
obs_hit_dist = np.array([(D.hits == k).sum() for k in range(7)] + [(D.hits >= 7).sum()])
distA = []
for k in range(6):
    o = int((D.hits == k).sum()) if k < 5 else int((D.hits >= 5).sum())
    e = float(exp_hit_dist[k]) if k < 5 else float(exp_hit_dist[5:].sum())
    distA.append(dict(一日の的中数=('5+' if k == 5 else str(k)), 観測日数=o, 観測割合_pct=round(o/len(D)*100, 2), 独立期待日数_年層別=round(e, 2)))
pd.DataFrame(distA).to_csv(f'{OUT}/day_hitcount_distribution.csv', index=False, encoding='utf-8-sig')
S['day_hit_dist'] = distA

# 区分A の各区分日数 vs 期待
grp_defs = {'0的中日（全敗日）': lambda h: h == 0, '1的中日': lambda h: h == 1, '2+的中日': lambda h: h >= 2}
rowsA = []
for gname, f in grp_defs.items():
    obs = int(f(D.hits.values).sum())
    sims = f(sim_hits).sum(1)
    rowsA.append(dict(区分=gname, 観測日数=obs, 観測割合_pct=round(obs/len(D)*100, 2), 独立期待日数=round(float(sims.mean()), 2),
                      期待SD=round(float(sims.std()), 2), z=round((obs - sims.mean())/sims.std(), 2),
                      両側p=round(float((np.abs(sims - sims.mean()) >= abs(obs - sims.mean()) - 1e-9).mean()), 4)))
# 適合度
obs_c = np.array([int((D.hits == 0).sum()), int((D.hits == 1).sum()), int((D.hits >= 2).sum())])
exp_c = np.array([exp_hit_dist[0], exp_hit_dist[1], exp_hit_dist[2:].sum()])
chi = float(((obs_c - exp_c)**2/exp_c).sum())
sim_c = np.stack([(sim_hits == 0).sum(1), (sim_hits == 1).sum(1), (sim_hits >= 2).sum(1)], 1)
chi_sim = ((sim_c - exp_c)**2/exp_c).sum(1)
p_gof = float((chi_sim >= chi - 1e-9).mean())
# 分散
vh_obs = float(D.hits.var(ddof=1)); vh_sim = sim_hits.var(axis=1, ddof=1)
p_var = float((np.abs(vh_sim - vh_sim.mean()) >= abs(vh_obs - vh_sim.mean()) - 1e-12).mean())
S['day_group_vs_expected'] = rowsA
S['day_hit_gof'] = dict(chi2=round(chi, 3), p_mc=round(p_gof, 4), var_obs=round(vh_obs, 4), var_sim=round(float(vh_sim.mean()), 4),
                        var_ratio=round(vh_obs/float(vh_sim.mean()), 3), p_var=round(p_var, 4))
pd.DataFrame(rowsA).to_csv(f'{OUT}/day_hitgroup_vs_expected.csv', index=False, encoding='utf-8-sig')
print(pd.DataFrame(distA).to_string()); print(pd.DataFrame(rowsA).to_string()); print(S['day_hit_gof'])

# 連日相関（年内順列）
def lag1(x):
    x = np.asarray(x, float); return float(np.corrcoef(x[:-1], x[1:])[0, 1])
def lag1_p(x, years, nperm=5000):
    obs = lag1(x); cnt = 0; x = np.asarray(x, float)
    for _ in range(nperm):
        xp = x.copy()
        for y in np.unique(years):
            m = years == y; xp[m] = rng.permutation(xp[m])
        if abs(lag1(xp)) >= abs(obs) - 1e-12: cnt += 1
    return obs, (cnt + 1)/(nperm + 1)
yrs = D.year.values
serial = {}
for nm, x in [('一日の的中数', D.hits), ('0的中日フラグ', (D.hits == 0).astype(int)), ('1的中日フラグ', (D.hits == 1).astype(int)),
              ('2+的中日フラグ', (D.hits >= 2).astype(int)), ('一日の0頭絡み数', D.k0), ('一日の1頭絡み数', D.k1)]:
    r_, p_ = lag1_p(x.values, yrs)
    serial[nm] = dict(lag1=round(r_, 4), p=round(p_, 4))
# 前日区分 → 当日区分 遷移
D['prev_group'] = D.hit_group.shift(1)
D['consec'] = D.date.astype('datetime64[ns]').diff().dt.days.eq(1) | True  # 開催日間の並び（前開催日）
trans = pd.crosstab(D.prev_group, D.hit_group, normalize='index').reindex(index=HG, columns=HG)
trans_n = pd.crosstab(D.prev_group, D.hit_group).reindex(index=HG, columns=HG)
chi_t, p_t, _, _ = stats.chi2_contingency(trans_n.fillna(0))
S['serial'] = serial
S['transition'] = dict(chi2=round(float(chi_t), 3), p=round(float(p_t), 4), counts=trans_n.fillna(0).astype(int).to_dict(), share=trans.round(4).to_dict())
print(serial); print(trans.round(3)); print(trans_n); print(p_t)

# 区分A 特徴比較
def band_table(col, order=None):
    t = D.groupby(col).agg(days=('hits', 'size')).reset_index()
    for g in HG:
        t[g] = D.groupby(col).hit_group.apply(lambda s, g=g: int((s == g).sum())).values
        t[g + '_pct'] = (t[g] / t.days * 100).round(2)
    ct = t[[g for g in HG]].values
    ct = ct[ct.sum(1) > 0]
    try:
        chi2, p, dof, _ = stats.chi2_contingency(ct)
    except Exception:
        chi2, p, dof = np.nan, np.nan, np.nan
    t['均質性chi2'] = round(float(chi2), 3); t['均質性p'] = round(float(p), 4)
    t.insert(0, '軸', col)
    if order: t['_o'] = t[col].map({v: i for i, v in enumerate(order)}); t = t.sort_values('_o').drop(columns='_o')
    return t
moist_order = ['<1.0%', '1.0〜<1.5%', '1.5〜<2.0%', '2.0〜<2.5%', '2.5〜<3.0%', '≥3.0%', '公式水分なし']
tabs = [band_table('moist_mean_band', moist_order), band_table('yhat_band'), band_table('season', ['冬(12〜2月)', '春(3〜5月)', '夏(6〜8月)', '秋(9〜11月)']),
        band_table('dow'), band_table('year'), band_table('share_le3_band'), band_table('day_in_meeting'), band_table('moist_change_band')]
TA = pd.concat(tabs, ignore_index=True)
TA.to_csv(f'{OUT}/day_hitgroup_by_condition.csv', index=False, encoding='utf-8-sig')

feats_day = ['moist_mean', 'moist_range', 'yhat', 'prev_meeting_moist', 'moist_change_prev', 'share_le3', 'field_mean', 'gap14_mean', 'gap34_mean', 'n_graded', 'k0', 'k1', 'k2', 'roi_pct']
rows = []
for f in feats_day:
    rec = dict(feature=f)
    groups = [D.loc[D.hit_group == g, f].dropna() for g in HG]
    for g, s in zip(HG, groups):
        rec[f'{g}_平均'] = round(float(s.mean()), 4); rec[f'{g}_中央値'] = round(float(s.median()), 4)
    rec['kruskal_p'] = round(float(stats.kruskal(*groups).pvalue), 4)
    rec['MW_1的中_vs_0的中_p'] = round(float(stats.mannwhitneyu(groups[1], groups[0]).pvalue), 4)
    rec['MW_1的中_vs_2+_p'] = round(float(stats.mannwhitneyu(groups[1], groups[2]).pvalue), 4)
    # train/test 方向
    for per, m in [('train', D.year <= 2025), ('test2026', D.year == 2026)]:
        a = D.loc[m & (D.hit_group == HG[1]), f].mean(); b = D.loc[m & (D.hit_group == HG[0]), f].mean()
        rec[f'{per}_1的中−0的中'] = round(float(a - b), 4)
    rows.append(rec)
FA = pd.DataFrame(rows)
FA.to_csv(f'{OUT}/day_hitgroup_feature_comparison.csv', index=False, encoding='utf-8-sig')
print(FA.to_string())

# 回収率分布
rows = []
for g in HG:
    s = D[D.hit_group == g]
    rows.append(dict(区分=g, 日数=len(s), 平均回収率_pct=round(s.roi_pct.mean(), 2), 中央値回収率_pct=round(s.roi_pct.median(), 2),
                     p25=round(s.roi_pct.quantile(.25), 2), p75=round(s.roi_pct.quantile(.75), 2), 最大=round(s.roi_pct.max(), 2),
                     回収率100pct以上の日=int((s.roi_pct >= 100).sum()), 回収率100pct以上の日_pct=round((s.roi_pct >= 100).mean()*100, 2),
                     平均払戻=round(s.pay.mean(), 0), 合計払戻=round(s.pay.sum(), 0), 合計投資=int(s.n.sum()*STAKE),
                     区分合計回収率_pct=round(s.pay.sum()/(s.n.sum()*STAKE)*100, 2),
                     平均0頭絡み=round(s.k0.mean(), 3), 平均1頭絡み=round(s.k1.mean(), 3), 平均2頭絡み=round(s.k2.mean(), 3)))
ROI_A = pd.DataFrame(rows)
ROI_A.to_csv(f'{OUT}/day_hitgroup_roi.csv', index=False, encoding='utf-8-sig')
print(ROI_A.to_string())

# 年別
yr = D.groupby('year').hit_group.value_counts().unstack().reindex(columns=HG)
yr['開催日'] = yr.sum(1)
print(yr)

# --- 区分B: 1頭絡み密集日 vs 0頭絡み密集日 ---
q90_k1 = float(D.k1.quantile(0.90))
S['k1_dist'] = D.k1.value_counts().sort_index().to_dict()
S['k0_dist'] = D.k0.value_counts().sort_index().to_dict()
S['q90_k1'] = q90_k1
# 上位10%の閾値: k1 >= 閾値 となる最小の整数で上位が約10%
thr_top = int(np.min(D.k1[D.k1 >= q90_k1]))
D['dense_k1_top10'] = (D.k1 >= thr_top).astype(int)
D['dense_k1_6'] = (D.k1 >= 6).astype(int)
D['dense_k0_3'] = (D.k0 >= 3).astype(int)
D['dense_k0_top10'] = 0
S['thr_top10_k1'] = thr_top
S['dense_counts'] = dict(k1_top10=int(D.dense_k1_top10.sum()), k1_ge6=int(D.dense_k1_6.sum()), k0_ge3=int(D.dense_k0_3.sum()),
                         share_top10=round(float(D.dense_k1_top10.mean())*100, 2))
print(S['k1_dist'], S['k0_dist'], S['dense_counts'])

def dist_vs_sim(obs_counts, sim, maxk, label):
    rows = []
    for k in range(maxk + 1):
        if k < maxk:
            o = int((obs_counts == k).sum()); e = float((sim == k).sum(1).mean())
        else:
            o = int((obs_counts >= k).sum()); e = float((sim >= k).sum(1).mean())
        rows.append(dict(区分=label, 一日の件数=(f'{k}+' if k == maxk else str(k)), 観測日数=o, 独立期待日数=round(e, 2)))
    return rows
rowsB = dist_vs_sim(D.k1.values, sim_k1, 8, '1頭絡み') + dist_vs_sim(D.k0.values, sim_k0, 4, '0頭絡み')
pd.DataFrame(rowsB).to_csv(f'{OUT}/day_involvement_count_distribution.csv', index=False, encoding='utf-8-sig')
disp = {}
for nm, obs, sim in [('1頭絡み', D.k1.values, sim_k1), ('0頭絡み', D.k0.values, sim_k0)]:
    vo = float(np.var(obs, ddof=1)); vs = sim.var(axis=1, ddof=1)
    disp[nm] = dict(var_obs=round(vo, 4), var_sim=round(float(vs.mean()), 4), ratio=round(vo/float(vs.mean()), 3),
                    p=round(float((np.abs(vs - vs.mean()) >= abs(vo - vs.mean()) - 1e-12).mean()), 4))
    for thr, f in [('ge_thr', None)]:
        pass
S['dispersion'] = disp
# 密集日数 vs 期待
dense_exp = {}
for nm, flag, sim, cond in [('1頭絡み上位10%相当', D.dense_k1_top10, sim_k1, lambda s: s >= thr_top), ('1頭絡み≥6R', D.dense_k1_6, sim_k1, lambda s: s >= 6),
                            ('0頭絡み≥3R', D.dense_k0_3, sim_k0, lambda s: s >= 3)]:
    sims = cond(sim).sum(1); o = int(flag.sum())
    dense_exp[nm] = dict(obs=o, exp=round(float(sims.mean()), 2), sd=round(float(sims.std()), 2),
                         p=round(float((np.abs(sims - sims.mean()) >= abs(o - sims.mean()) - 1e-9).mean()), 4))
S['dense_vs_expected'] = dense_exp
print(disp); print(dense_exp)

# 1頭絡み密集 と 0頭絡み密集 の重なり、的中日区分との関係
ov = pd.crosstab(D.dense_k1_top10, D.dense_k0_3)
_, p_ov = stats.fisher_exact(ov) if ov.shape == (2, 2) else (None, np.nan)
S['overlap_dense'] = dict(table=ov.to_dict(), fisher_p=round(float(p_ov), 4), corr_k1_k0=round(float(np.corrcoef(D.k1, D.k0)[0, 1]), 4),
                          corr_k1_hits=round(float(np.corrcoef(D.k1, D.hits)[0, 1]), 4), corr_k0_hits=round(float(np.corrcoef(D.k0, D.hits)[0, 1]), 4))
print(S['overlap_dense'])

rows = []
groupsB = {'1頭絡み密集日（上位10%）': D.dense_k1_top10 == 1, '1頭絡み≥6R日': D.dense_k1_6 == 1, '0頭絡み密集日（≥3R）': D.dense_k0_3 == 1,
           'どちらでもない日': (D.dense_k1_top10 == 0) & (D.dense_k0_3 == 0), '全開催日': pd.Series(True, index=D.index)}
for nm, m in groupsB.items():
    s = D[m]
    rec = dict(区分=nm, 日数=len(s), 平均的中数=round(s.hits.mean(), 3), **{g: int((s.hit_group == g).sum()) for g in HG},
               **{g + '_pct': round((s.hit_group == g).mean()*100, 2) for g in HG},
               平均0頭絡み=round(s.k0.mean(), 3), 平均1頭絡み=round(s.k1.mean(), 3), 平均2頭絡み=round(s.k2.mean(), 3),
               平均回収率_pct=round(s.roi_pct.mean(), 2), 中央値回収率_pct=round(s.roi_pct.median(), 2),
               回収率100pct以上の日_pct=round((s.roi_pct >= 100).mean()*100, 2), 区分合計回収率_pct=round(s.pay.sum()/(s.n.sum()*STAKE)*100, 2))
    for f in ['moist_mean', 'yhat', 'share_le3', 'field_mean', 'gap14_mean', 'gap34_mean']:
        rec[f] = round(float(s[f].mean()), 4)
    rows.append(rec)
DB = pd.DataFrame(rows)
# 特徴の検定: 密集 vs その他
tests = []
for nm, flag in [('1頭絡み密集日（上位10%）', 'dense_k1_top10'), ('1頭絡み≥6R日', 'dense_k1_6'), ('0頭絡み密集日（≥3R）', 'dense_k0_3')]:
    for f in ['moist_mean', 'moist_range', 'yhat', 'share_le3', 'field_mean', 'gap14_mean', 'gap34_mean', 'roi_pct', 'hits']:
        a = D.loc[D[flag] == 1, f].dropna(); b = D.loc[D[flag] == 0, f].dropna()
        rec = dict(密集区分=nm, feature=f, 密集平均=round(a.mean(), 4), その他平均=round(b.mean(), 4), MW_p=round(float(stats.mannwhitneyu(a, b).pvalue), 4))
        for per, m in [('train', D.year <= 2025), ('test2026', D.year == 2026)]:
            rec[f'{per}_差'] = round(float(D.loc[m & (D[flag] == 1), f].mean() - D.loc[m & (D[flag] == 0), f].mean()), 4)
        tests.append(rec)
    for col in ['moist_mean_band', 'season', 'dow', 'year']:
        ct = pd.crosstab(D[col], D[flag])
        chi2, p, _, _ = stats.chi2_contingency(ct)
        tests.append(dict(密集区分=nm, feature=f'{col}（均質性）', MW_p=round(float(p), 4)))
DB.to_csv(f'{OUT}/day_dense_comparison.csv', index=False, encoding='utf-8-sig')
pd.DataFrame(tests).to_csv(f'{OUT}/day_dense_feature_tests.csv', index=False, encoding='utf-8-sig')
print(DB.T.to_string()); print(pd.DataFrame(tests).to_string())

# 密集日の条件別
tb = []
for col in ['moist_mean_band', 'season', 'year', 'dow', 'share_le3_band', 'yhat_band']:
    t = D.groupby(col).agg(days=('hits', 'size'), k1_dense_top10=('dense_k1_top10', 'sum'), k1_dense_ge6=('dense_k1_6', 'sum'), k0_dense_ge3=('dense_k0_3', 'sum')).reset_index()
    for c in ['k1_dense_top10', 'k1_dense_ge6', 'k0_dense_ge3']:
        t[c + '_pct'] = (t[c] / t.days * 100).round(2)
    t.insert(0, '軸', col); tb.append(t)
pd.concat(tb).to_csv(f'{OUT}/day_dense_by_condition.csv', index=False, encoding='utf-8-sig')

# --- 発走前識別 AUC ---
morning = ['yhat', 'prev_meeting_moist', 'moist_change_prev', 'yhat_minus_prev_moist', 'share_le3', 'n_graded', 'field_mean', 'gap14_mean', 'day_in_meeting']
with_prev = morning + ['prev_day_allmiss', 'prev_day_k0_new']
D['prev_day_k0_new'] = D.k0.shift(1)
D['prev_day_k1'] = D.k1.shift(1)
D['prev_day_hits'] = D.hits.shift(1)
featsets = {'朝情報': morning, '朝情報＋前開催日の結果': morning + ['prev_day_allmiss', 'prev_day_k0_new', 'prev_day_k1', 'prev_day_hits'],
            '参考: 当日公式水分込み': morning + ['moist_mean', 'moist_range']}
targets = {'0的中日（全敗日）': (D.hits == 0).astype(int), '1的中日': (D.hits == 1).astype(int), '2+的中日': (D.hits >= 2).astype(int),
           '1頭絡み密集日（上位10%）': D.dense_k1_top10, '1頭絡み≥6R日': D.dense_k1_6, '0頭絡み密集日（≥3R）': D.dense_k0_3}
tr = (D.year <= 2025).values; te = (D.year == 2026).values
auc_rows = []
for tn, y in targets.items():
    y = y.values
    for fn, fs in featsets.items():
        X = D[fs].astype(float).values
        pipe = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
        pipe.fit(X[tr], y[tr])
        ptr = pipe.predict_proba(X[tr])[:, 1]; pte = pipe.predict_proba(X[te])[:, 1]
        a_tr = roc_auc_score(y[tr], ptr); a_te = roc_auc_score(y[te], pte)
        bs = []
        yte = y[te]
        for _ in range(2000):
            ii = rng.integers(0, len(yte), len(yte))
            if 0 < yte[ii].sum() < len(ii): bs.append(roc_auc_score(yte[ii], pte[ii]))
        lo, hi = np.percentile(bs, [2.5, 97.5])
        # 順列 p（test ラベル入替）
        perm = [roc_auc_score(rng.permutation(yte), pte) for _ in range(2000)]
        p_perm = float((np.array(perm) >= a_te).mean())
        q1, q2 = np.quantile(pte, [1/3, 2/3])
        hi_r = yte[pte >= q2].mean() if (pte >= q2).any() else np.nan
        lo_r = yte[pte <= q1].mean() if (pte <= q1).any() else np.nan
        auc_rows.append(dict(目的=tn, 特徴量=fn, 陽性日数_全体=int(y.sum()), 学習AUC=round(a_tr, 3), 確認2026AUC=round(a_te, 3),
                             CI95_low=round(float(lo), 3), CI95_high=round(float(hi), 3), 順列p=round(p_perm, 4),
                             確認2026陽性率_pct=round(float(yte.mean())*100, 2), 高リスク1_3_該当率_pct=round(float(hi_r)*100, 2), 低リスク1_3_該当率_pct=round(float(lo_r)*100, 2)))
AUC = pd.DataFrame(auc_rows)
AUC.to_csv(f'{OUT}/day_identification_auc.csv', index=False, encoding='utf-8-sig')
print(AUC.to_string())

Dout = D.copy()
Dout.to_csv(f'{OUT}/daily_summary.csv', index=False, encoding='utf-8-sig')

import pickle
with open(f'{OUT}/_stage1.pkl', 'wb') as f:
    pickle.dump(dict(S=S, before=before), f)
print('stage1 done')
