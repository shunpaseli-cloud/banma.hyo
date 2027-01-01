#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ランキング・4分類・保護ファイル確認（run_feature29_importance.py から呼ばれる。単独実行も可）"""
import os, json, hashlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
DATA = f'{V}/proposal1_prod_20261227/repo/frontend/src/data'
FEATS29 = ["est_moist", "sled_weight", "body_weight", "age", "sex_male", "sex_gelding", "field", "race_no", "gate", "umaban", "jockey_count", "horse_starts", "horse_prev_fin_mean", "moist_x_body", "moist_x_sled", "body_x_sled", "last5_fin_std", "last5_fin_mean", "same_jockey_n", "same_jockey_fin_mean", "same_moist_bucket_n", "same_moist_bucket_fin_mean", "sled_change_prev", "sled_change_vs_last3mean", "horse_win_streak", "horse_win_rate_10", "jockey_win_streak", "jockey_win_rate_100", "is_grade"]
EX7 = ["form_last1", "form_slope", "top3_streak", "class_up", "class_down", "wet_x_class_up", "sled_rel_band"]
NAMES = FEATS29 + EX7
NF = 36
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

A = pd.read_csv(os.path.join(HERE, 'methodA_ablation_detail.csv'))
agg = pd.read_csv(os.path.join(HERE, 'methodB_permutation_summary.csv'))
MN = json.load(open(f'{DATA}/learned_model.json'))
MR = json.load(open(f'{DATA}/learned_model_rain.json'))
P9 = json.load(open(f'{DATA}/learned_model_y_signals_p9.json'))
assert MN['features'] == FEATS29 and MR['features'] == FEATS29
w_normal = MN['final']['finish']['b'][1:]
w_rain = MR['final']['finish']['b'][1:]
p9n = P9['final']['finish']['b'][1:]
p9r = P9['rain_final']['finish']['b'][1:]
p9h = P9['heavy_int']['finish']['b'][1:]

def pick(df, j, pn, col, L='3層合計'):
    s = df[(df.feature_idx == j) & (df.period == pn) & (df.layer == L)]
    return float(s[col].iloc[0])

ZERO_HITS = 2.0
ZERO_ROI = 3.0
recs = []
for j in range(NF):
    r = dict(feature_idx=j, feature=NAMES[j], feature_group='29特徴量' if j < 29 else '追加7信号(参考)')
    for pn in ['train', 'test']:
        for col in ['delta_hits', 'delta_hit_rate_pt', 'delta_roi_pt', 'delta_zero_hit']:
            r[f'A_{pn}_{col}'] = pick(A, j, pn, col)
        for col in ['perm_delta_hits', 'perm_delta_hits_sd', 'perm_delta_hit_rate_pt', 'perm_delta_roi_pt', 'perm_delta_roi_pt_sd', 'perm_delta_zero_hit', 'perm_delta_zero_hit_sd']:
            r[f'B_{pn}_{col}'] = pick(agg, j, pn, col)
    if j < 29:
        r['w_normal'] = w_normal[j]; r['w_rain'] = w_rain[j]
    else:
        r['w_normal'] = np.nan; r['w_rain'] = np.nan
    r['p9_final_b'] = p9n[j]; r['p9_rain_final_b'] = p9r[j]
    r['p9_heavy_int_b_main'] = p9h[j]; r['p9_heavy_int_b_interaction'] = p9h[36 + j]
    H = [r['A_train_delta_hits'], r['A_test_delta_hits'], r['B_train_perm_delta_hits'], r['B_test_perm_delta_hits']]
    R = [r['A_train_delta_roi_pt'], r['A_test_delta_roi_pt'], r['B_train_perm_delta_roi_pt'], r['B_test_perm_delta_roi_pt']]
    r['mean_delta_hits_AB_traintest'] = float(np.mean(H))
    r['mean_delta_roi_pt_AB_traintest'] = float(np.mean(R))
    near0 = all(abs(v) <= ZERO_HITS for v in H) and all(abs(v) <= ZERO_ROI for v in R)
    hits_rep = all(v > 0 for v in H)
    roi_rep = all(v > 0 for v in R)
    if near0:
        cls = '3. 寄与ほぼゼロ'
    elif hits_rep and roi_rep:
        cls = '1. 再現あり（的中・回収率とも）'
    elif hits_rep or roi_rep:
        cls = '2. 片軸再現（' + ('的中のみ' if hits_rep else '回収率のみ') + '）'
    else:
        cls = '4. 過学習・不安定'
    r['hits_positive_all4'] = hits_rep; r['roi_positive_all4'] = roi_rep
    r['classification'] = cls
    recs.append(r)
RK = pd.DataFrame(recs)
RK['rank_hits'] = RK.groupby('feature_group').mean_delta_hits_AB_traintest.rank(ascending=False, method='min').astype(int)
RK['rank_roi'] = RK.groupby('feature_group').mean_delta_roi_pt_AB_traintest.rank(ascending=False, method='min').astype(int)
RK['composite_score'] = (RK.rank_hits + RK.rank_roi) / 2
for grp, sub in RK.groupby('feature_group'):
    order = sub.sort_values(['composite_score', 'mean_delta_hits_AB_traintest', 'mean_delta_roi_pt_AB_traintest'], ascending=[True, False, False]).index
    RK.loc[order, 'rank'] = np.arange(1, len(order) + 1)
RK['rank'] = RK['rank'].astype(int)
RK = RK.sort_values(['feature_group', 'rank'], ascending=[False, True])
cols = ['feature_group', 'rank', 'feature_idx', 'feature', 'classification',
        'A_train_delta_hits', 'A_test_delta_hits', 'A_train_delta_hit_rate_pt', 'A_test_delta_hit_rate_pt',
        'A_train_delta_roi_pt', 'A_test_delta_roi_pt', 'A_train_delta_zero_hit', 'A_test_delta_zero_hit',
        'B_train_perm_delta_hits', 'B_train_perm_delta_hits_sd', 'B_test_perm_delta_hits', 'B_test_perm_delta_hits_sd',
        'B_train_perm_delta_hit_rate_pt', 'B_test_perm_delta_hit_rate_pt',
        'B_train_perm_delta_roi_pt', 'B_train_perm_delta_roi_pt_sd', 'B_test_perm_delta_roi_pt', 'B_test_perm_delta_roi_pt_sd',
        'B_train_perm_delta_zero_hit', 'B_train_perm_delta_zero_hit_sd', 'B_test_perm_delta_zero_hit', 'B_test_perm_delta_zero_hit_sd',
        'mean_delta_hits_AB_traintest', 'mean_delta_roi_pt_AB_traintest', 'rank_hits', 'rank_roi', 'composite_score',
        'hits_positive_all4', 'roi_positive_all4', 'w_normal', 'w_rain', 'p9_final_b', 'p9_rain_final_b', 'p9_heavy_int_b_main', 'p9_heavy_int_b_interaction']
RK = RK[cols]
num = RK.select_dtypes('number').columns.difference(['rank', 'feature_idx', 'rank_hits', 'rank_roi'])
RK[num] = RK[num].round(4)
RK.to_csv(os.path.join(HERE, 'feature29_ranking.csv'), index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 100)
print(RK[['feature_group', 'rank', 'feature', 'classification', 'A_train_delta_hits', 'A_test_delta_hits', 'B_train_perm_delta_hits', 'B_test_perm_delta_hits',
          'A_train_delta_roi_pt', 'A_test_delta_roi_pt', 'B_train_perm_delta_roi_pt', 'B_test_perm_delta_roi_pt', 'mean_delta_hits_AB_traintest', 'mean_delta_roi_pt_AB_traintest', 'w_normal', 'w_rain']].round(2).to_string())
print(RK.groupby(['feature_group', 'classification']).size())
PROT = {
    'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
    'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
    'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b',
}
for f, h in PROT.items():
    g = sha(f'{DATA}/{f}')
    print('sha256', f, g, 'UNCHANGED' if g == h else 'CHANGED')
