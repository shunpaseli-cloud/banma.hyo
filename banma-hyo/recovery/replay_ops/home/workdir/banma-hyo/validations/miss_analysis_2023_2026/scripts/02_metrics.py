#!/usr/bin/env python3
"""02_metrics.py — レース単位の絡み頭数・着順ズレ・スコア接戦度などを計算し、系列A/Bのレース表を保存。"""
import json, numpy as np, pandas as pd
OUT = '/home/workdir/banma-hyo/validations/miss_analysis_2023_2026/work/'
R = pd.read_csv(OUT + 'races_A.csv', dtype={'box': str, 'top3': str})
Hh = pd.read_csv(OUT + 'horses.csv')
pub = pd.read_csv(OUT + 'published_B.csv', dtype={'box_pub': str, 'top3': str})
LAY = {'Y': '≤3歳', 'O_normal': '≥4歳平場', 'O_graded': '重賞'}
feat = ['est_moist', 'sled_weight', 'body_weight', 'age', 'sex_male', 'sex_gelding', 'field', 'race_no', 'gate', 'umaban', 'jockey_count', 'horse_starts', 'horse_prev_fin_mean', 'moist_x_body', 'moist_x_sled', 'body_x_sled', 'last5_fin_std', 'last5_fin_mean', 'same_jockey_n', 'same_jockey_fin_mean', 'same_moist_bucket_n', 'same_moist_bucket_fin_mean', 'sled_change_prev', 'sled_change_vs_last3mean', 'horse_win_streak', 'horse_win_rate_10', 'jockey_win_streak', 'jockey_win_rate_100', 'is_grade']

def nums(s):
    return [int(x) for x in str(s).split('-') if x not in ('', 'nan')]

G = {rid: g for rid, g in Hh.groupby('rid')}

def race_metrics(rid, box, hit):
    g = G[rid]
    b = set(nums(box))
    fin = dict(zip(g.no, g.finish))
    top = set(g[g.finish <= 3].no)
    starters = g[g.status.isin(['finished', 'did_not_finish', 'dnf', 'disqualified']) | g.finish.notna()]
    nstart = int(len(starters)) if len(starters) else int(len(g))
    field = int(len(g))
    ov = len(b & top)
    # 着順: 出走して着順なし（中止・失格）は 出走頭数+1 とする。取消・除外は除外。
    fmap = {}
    for _, h in g.iterrows():
        if pd.notna(h.finish):
            fmap[h.no] = float(h.finish)
        elif h.status in ('did_not_finish', 'dnf', 'disqualified'):
            fmap[h.no] = float(nstart + 1)
    bf = [fmap[x] for x in b if x in fmap]
    rk = dict(zip(g.no, g.prod_rank))
    tr = [rk[x] for x in top if x in rk and pd.notna(rk[x])]
    sc = g.score.dropna().sort_values(ascending=False).values
    gap14 = float(sc[0] - sc[3]) if len(sc) >= 4 else np.nan
    gap34 = float(sc[2] - sc[3]) if len(sc) >= 4 else np.nan
    ssd = float(np.std(sc)) if len(sc) >= 2 else np.nan
    sled = g.sled_weight.dropna() if 'sled_weight' in g else g.sled_weight_kg.dropna()
    pf = g.horse_prev_fin_mean.dropna()
    return dict(field=field, starters=nstart, overlap=ov, n_top3=len(top),
                box_mean_finish=np.mean(bf) if bf else np.nan, box_best_finish=np.min(bf) if bf else np.nan,
                top3_mean_rank=np.mean(tr) if len(tr) == len(top) and tr else np.nan,
                top3_worst_rank=np.max(tr) if len(tr) == len(top) and tr else np.nan,
                score_gap_1_4=gap14, score_gap_3_4=gap34, score_gap_1_4_sd=(gap14 / ssd if ssd and ssd > 0 else np.nan),
                sled_range=(sled.max() - sled.min()) if len(sled) else np.nan, sled_mean=sled.mean() if len(sled) else np.nan,
                prevfin_std=pf.std() if len(pf) >= 2 else np.nan,
                body_mean=g.body_weight.mean(), days_since_proxy=np.nan)

rows = []
for _, r in R.iterrows():
    m = race_metrics(r.rid, r.box, r.hit)
    rows.append(m)
M = pd.concat([R, pd.DataFrame(rows)], axis=1)
M['year'] = M.date.str[:4].astype(int); M['month'] = M.date.str[5:7].astype(int)
M['layer_jp'] = M.layer.map(LAY)
M['hit'] = M.hit.astype(int)
def cat(r):
    if r.hit == 1: return '的中'
    if r.overlap == 0: return '完全全外し(0頭絡み)'
    return f'不的中({r.overlap}頭絡み)'
M['category'] = M.apply(cat, axis=1)
M['miss'] = (M.hit == 0).astype(int)
M['zero'] = ((M.hit == 0) & (M.overlap == 0)).astype(int)

# 系列B（公開保存版）
B = pub[['rid', 'date', 'box_pub', 'top3', 'hit_pub', 'pay_pub', 'timing', 'official', 'moist_used', 'is_grade']].copy()
B = B.merge(M[['rid', 'layer', 'yhat', 'LAG', 'official']].rename(columns={'official': 'official_A'}), on='rid', how='left')
B['official'] = B.official.fillna(B.official_A)
rows = [race_metrics(r.rid, r.box_pub, r.hit_pub) for _, r in B.iterrows()]
B = pd.concat([B.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
B = B.rename(columns={'box_pub': 'box', 'hit_pub': 'hit', 'pay_pub': 'pay'})
B['hit'] = B.hit.astype(int)
B['year'] = B.date.str[:4].astype(int); B['month'] = B.date.str[5:7].astype(int)
B['layer_jp'] = B.layer.map(LAY)
B['category'] = B.apply(cat, axis=1)
B['miss'] = (B.hit == 0).astype(int)
B['zero'] = ((B.hit == 0) & (B.overlap == 0)).astype(int)
# 公開版の順位は pub_rank
gb = {rid: g for rid, g in Hh.groupby('rid')}
tmr, twr = [], []
for _, r in B.iterrows():
    g = gb[r.rid]; top = set(g[g.finish <= 3].no); rk = dict(zip(g.no, g.pub_rank))
    tr = [rk[x] for x in top if x in rk and pd.notna(rk[x])]
    tmr.append(np.mean(tr) if tr and len(tr) == len(top) else np.nan); twr.append(np.max(tr) if tr and len(tr) == len(top) else np.nan)
B['top3_mean_rank'] = tmr; B['top3_worst_rank'] = twr

M.to_csv(OUT + 'race_metrics_A.csv', index=False)
B.to_csv(OUT + 'race_metrics_B.csv', index=False)
pd.set_option('display.width', 250)
print(len(M), M.category.value_counts().to_dict())
print(pd.crosstab(M.hit, M.overlap))
print('B', len(B), B.category.value_counts().to_dict())
print(M[['field', 'starters']].describe())
print('top3_mean_rank nan', M.top3_mean_rank.isna().sum())
