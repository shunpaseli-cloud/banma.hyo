#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""レース単位: 0頭絡み / 1頭絡み / 2頭絡み / 3頭的中 の比較、1頭絡みの失敗パターン深掘り。読み取り専用入力。"""
import json, pickle, hashlib
import numpy as np, pandas as pd
from scipy import stats

V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/one_hit_vs_zero_hit_20261228'
STAKE = 600
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
LOWJ = {'中山直樹', '松本秀克', '村上章'}
TOPJ = {'鈴木恵介', '阿部優哉', '今井千尋'}
rng = np.random.default_rng(20261228)
S = pickle.load(open(f'{OUT}/_stage1.pkl', 'rb'))['S']

BH = pd.read_csv(f'{OUT}/_baseline_horse_scores.csv')
BR = pd.read_csv(f'{OUT}/_baseline_race.csv')
OH = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_horse_level.csv', low_memory=False)
OR = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_race_level.csv')
attr = ['race_id', 'umaban', 'horse', 'jockey', 'age', 'sex', 'sled', 'career_starts', 'prev_finish', 'prev_bad',
        'last5_mean', 'last3_top3_n', 'hist_top3_rate', 'days_since', 'prev_bw', 'jockey_change',
        'debut_in_data', 'shallow', 'popularity']
H = BH.merge(OH[attr], left_on=['rid', 'umaban'], right_on=['race_id', 'umaban'], how='left').drop(columns=['race_id'])
H = H.sort_values(['rid', 'score', 'umaban'], ascending=[True, False, True]).reset_index(drop=True)
H['model_rank'] = H.groupby('rid').cumcount() + 1
H['lowj'] = H.jockey.isin(LOWJ).astype(int)
H['topj'] = H.jockey.isin(TOPJ).astype(int)
H['field'] = H.groupby('rid').umaban.transform('size')

rows = []
for _, r in BR.iterrows():
    pays = json.loads(r.pays)
    placed = set()
    for c, y in pays: placed.update(int(x) for x in c)
    box = set(int(x) for x in r.box.split('-'))
    k = len(box & placed)
    cat = '的中' if r.hit else ('同着例外' if r.deadheat else f'{k}頭絡み')
    rows.append(dict(rid=r.rid, placed='-'.join(map(str, sorted(placed))), k_placed=k, n_placed=len(placed), cat=cat,
                     trifecta_pay=max(y for c, y in pays)))
BR = BR.merge(pd.DataFrame(rows), on='rid')
BR['year'] = BR.date.str[:4].astype(int)
BR['race_no'] = BR.rid.str[-2:].astype(int)
BR = BR.merge(OR[['race_id', 'moisture', 'yhat_prevday', 'moist_band6']].rename(columns={'race_id': 'rid'}), on='rid', how='left')
BR = BR.merge(H.groupby('rid').size().rename('field').reset_index(), on='rid')
def gaps(g):
    s = g.score.values; sd = float(np.std(s)); n = len(s)
    return pd.Series(dict(sd=sd, gap14_sd=(s[0]-s[3])/sd if n > 3 and sd > 0 else np.nan,
                          gap34_sd=(s[2]-s[3])/sd if n > 3 and sd > 0 else np.nan,
                          top3_vs_46_sd=(np.mean(s[:3]) - np.mean(s[3:6]))/sd if n >= 4 and sd > 0 else np.nan))
BR = BR.merge(H.groupby('rid').apply(gaps).reset_index(), on='rid')
boxmap = BR.set_index('rid').box.map(lambda b: set(int(x) for x in b.split('-')))
placedmap = BR.set_index('rid').placed.map(lambda s: set(int(x) for x in s.split('-')))
H['in_box'] = [int(u in boxmap[r]) for r, u in zip(H.rid, H.umaban)]
H['placed'] = [int(u in placedmap[r]) for r, u in zip(H.rid, H.umaban)]
H['cat'] = H.rid.map(BR.set_index('rid').cat)
H['layer'] = H.rid.map(BR.set_index('rid').layer)
H['year'] = H.rid.map(BR.set_index('rid').year)
BR['period'] = np.where(BR.year <= 2025, 'train', 'test2026')
H['period'] = np.where(H.year <= 2025, 'train', 'test2026')

CATS = ['0頭絡み', '1頭絡み', '2頭絡み', '的中', '同着例外']
CATLBL = {'0頭絡み': '0頭絡み', '1頭絡み': '1頭絡み', '2頭絡み': '2頭絡み', '的中': '3頭的中', '同着例外': '同着例外'}

# ---------- 件数・3層別 ----------
rows = []
for per, mp in [('全期間', BR.year > 0), ('train 2023〜2025', BR.year <= 2025), ('2026年test', BR.year == 2026)]:
    for L in LAYERS + ['3層合計']:
        m = mp & ((BR.layer == L) if L != '3層合計' else True)
        s = BR[m]
        rec = dict(期間=per, 層=L, R数=len(s))
        for c in CATS:
            rec[CATLBL[c]] = int((s.cat == c).sum())
            rec[CATLBL[c] + '_pct'] = round((s.cat == c).mean()*100, 2)
        rec['的中率_pct'] = round(s.hit.mean()*100, 2)
        rec['参考回収率_pct'] = round(s.pay.sum()/(len(s)*STAKE)*100, 2)
        rows.append(rec)
RC = pd.DataFrame(rows)
RC.to_csv(f'{OUT}/race_involvement_by_layer.csv', index=False, encoding='utf-8-sig')
print(RC.to_string())
# 同着例外の内訳（参考）
dh = BR[BR.cat == '同着例外']
S['deadheat_k'] = dh.k_placed.value_counts().sort_index().to_dict()
print('deadheat k', S['deadheat_k'])

# ---------- 1頭絡み: 当たった1頭 ----------
one = BR[BR.cat == '1頭絡み']
H1 = H[H.rid.isin(one.rid)]
hit1 = H1[(H1.in_box == 1) & (H1.placed == 1)].copy()
print('1頭絡みR', len(one), '当たった1頭', len(hit1), 'BOX内で3着内', H1[H1.in_box == 1].placed.sum())
rows = []
for per, mp in [('全期間', hit1.year > 0), ('train', hit1.year <= 2025), ('2026', hit1.year == 2026)]:
    for L in LAYERS + ['3層合計']:
        s = hit1[mp & ((hit1.layer == L) if L != '3層合計' else True)]
        rec = dict(期間=per, 層=L, R数=len(s))
        for rk in [1, 2, 3, 4]:
            rec[f'モデル{rk}位'] = int((s.model_rank == rk).sum()); rec[f'モデル{rk}位_pct'] = round((s.model_rank == rk).mean()*100, 2) if len(s) else np.nan
        for f in [1, 2, 3]:
            rec[f'{f}着'] = int((s.finish == f).sum()); rec[f'{f}着_pct'] = round((s.finish == f).mean()*100, 2) if len(s) else np.nan
        rec['着順同着等'] = int((~s.finish.isin([1, 2, 3])).sum())
        rows.append(rec)
HIT1 = pd.DataFrame(rows)
HIT1.to_csv(f'{OUT}/one_hit_hit_horse_rank_finish.csv', index=False, encoding='utf-8-sig')
print(HIT1.to_string())
# クロス: モデル順位 × 着順
cx = pd.crosstab(hit1.model_rank, hit1.finish, margins=True)
cx.to_csv(f'{OUT}/one_hit_hit_horse_rank_by_finish.csv', encoding='utf-8-sig')
print(cx)
# 参考: 2頭絡み・的中でのBOX内3着内馬のモデル順位
ref = []
for c in ['1頭絡み', '2頭絡み', '的中']:
    s = H[(H.cat == c) & (H.in_box == 1) & (H.placed == 1)]
    ref.append(dict(区分=CATLBL[c], BOX内3着内馬=len(s), **{f'モデル{rk}位_pct': round((s.model_rank == rk).mean()*100, 2) for rk in [1, 2, 3, 4]},
                    **{f'{f}着_pct': round((s.finish == f).mean()*100, 2) for f in [1, 2, 3]}))
REF = pd.DataFrame(ref); print(REF.to_string())
REF.to_csv(f'{OUT}/box_placed_horse_rank_reference.csv', index=False, encoding='utf-8-sig')

# ---------- 取りこぼし馬（3着内だがBOX外）のモデル順位 ----------
miss = H[(H.placed == 1) & (H.in_box == 0)].copy()
def rank_bucket(r):
    return '4位' if r == 4 else '5位' if r == 5 else '6位' if r == 6 else '7位以下'
miss['rb'] = miss.model_rank.map(rank_bucket)
rows = []
for per in ['全期間', 'train', 'test2026']:
    for c in ['0頭絡み', '1頭絡み', '2頭絡み', '同着例外']:
        for L in LAYERS + ['3層合計']:
            s = miss[(miss.cat == c) & ((miss.period == per) if per != '全期間' else True) & ((miss.layer == L) if L != '3層合計' else True)]
            if len(s) == 0: continue
            rec = dict(期間=per, 区分=CATLBL[c], 層=L, レース数=s.rid.nunique(), 取りこぼし馬数=len(s))
            for b in ['4位', '5位', '6位', '7位以下']:
                rec[b] = int((s.rb == b).sum()); rec[b + '_pct'] = round((s.rb == b).mean()*100, 2)
            rec['4〜6位_pct'] = round(s.model_rank.between(4, 6).mean()*100, 2)
            rec['平均モデル順位'] = round(s.model_rank.mean(), 3)
            rows.append(rec)
MR = pd.DataFrame(rows)
MR.to_csv(f'{OUT}/missed_horse_model_rank.csv', index=False, encoding='utf-8-sig')
print(MR[MR.層 == '3層合計'].to_string())
# 0頭絡み vs 1頭絡み の 4〜6位比率の差の検定（馬単位、レースクラスタは考慮せず参考）
for per in ['全期間', 'train', 'test2026']:
    a = miss[(miss.cat == '1頭絡み') & ((miss.period == per) if per != '全期間' else True)]
    b = miss[(miss.cat == '0頭絡み') & ((miss.period == per) if per != '全期間' else True)]
    ct = [[a.model_rank.between(4, 6).sum(), (~a.model_rank.between(4, 6)).sum()], [b.model_rank.between(4, 6).sum(), (~b.model_rank.between(4, 6)).sum()]]
    _, p = stats.fisher_exact(ct)
    print(per, 'missed 4-6 share 1頭', round(a.model_rank.between(4, 6).mean()*100, 2), '0頭', round(b.model_rank.between(4, 6).mean()*100, 2), 'p', round(p, 4))

# 参考: BOX内で3着内を外した馬（1頭絡みなら残り2頭）の着順
bx_miss = H[(H.in_box == 1) & (H.placed == 0)]
rows = []
for c in ['0頭絡み', '1頭絡み', '2頭絡み']:
    s = bx_miss[bx_miss.cat == c]
    rows.append(dict(区分=c, BOX内外れ馬=len(s), **{f'{f}着_pct': round((s.finish == f).mean()*100, 2) for f in [4, 5, 6]},
                     **{'7着以下_pct': round((s.finish >= 7).mean()*100, 2), '着外不明_pct': round(s.finish.isna().mean()*100, 2)},
                     平均着順=round(s.finish.mean(), 3)))
BM = pd.DataFrame(rows); print(BM.to_string())
BM.to_csv(f'{OUT}/box_missed_horse_finish_reference.csv', index=False, encoding='utf-8-sig')

# ---------- 5類型 ----------
miss['n_in_race'] = miss.groupby('rid').rid.transform('size')
aggm = miss.groupby('rid').agg(n_missed=('umaban', 'size'), n46=('model_rank', lambda s: int(s.between(4, 6).sum())),
                               n7=('model_rank', lambda s: int((s >= 7).sum())), miss_prevbad_n=('prev_bad', 'sum'),
                               missed_ranks=('model_rank', lambda s: '-'.join(map(str, sorted(s))))).reset_index()
boxagg = H[H.in_box == 1].groupby('rid').agg(box_prevbad_n=('prev_bad', 'sum'), box_lowj_n=('lowj', 'sum'), box_topj_n=('topj', 'sum'),
                                             box_jockey_change_n=('jockey_change', 'sum'), box_prev_bw_mean=('prev_bw', 'mean'),
                                             box_shallow_n=('shallow', 'sum'), box_mean_age=('age', 'mean')).reset_index()
fld = H.groupby('rid').agg(shallow_share=('shallow', 'mean'), prev_bad_share=('prev_bad', 'mean'), mean_age=('age', 'mean'),
                           jockey_change_share=('jockey_change', 'mean'), debut_share=('debut_in_data', 'mean'),
                           topj_out_n=('topj', lambda s: int(((s == 1) & (H.loc[s.index, 'in_box'] == 0)).sum())),
                           pop_known=('popularity', lambda s: int(s.notna().sum()))).reset_index()
BR = BR.merge(aggm, on='rid', how='left').merge(boxagg, on='rid', how='left').merge(fld, on='rid', how='left')
for c in ['n_missed', 'n46', 'n7', 'miss_prevbad_n']: BR[c] = BR[c].fillna(0)
q25 = float(BR.top3_vs_46_sd.quantile(0.25))
S['flat_q25'] = round(q25, 4)
BR['flat'] = BR.top3_vs_46_sd <= q25
names = {'A': 'A 惜敗境界型（取りこぼしがすべてモデル4〜6位）', 'B': 'B 前走大敗巻き返し見落とし型（A以外で取りこぼし2頭以上が前走大敗）',
         'C': 'C スコア平坦な混戦型（A・B以外で上位3頭平均−4〜6位平均が全体下位25%）', 'D': 'D 深部盲点型（残りのうち7位以下が2頭以上）',
         'E': 'E 近傍混合型（残り）'}
def arch(r):
    if r.n7 == 0: return 'A'
    if r.miss_prevbad_n >= 2: return 'B'
    if r.flat: return 'C'
    if r.n7 >= 2: return 'D'
    return 'E'
mm = BR.cat.isin(['0頭絡み', '1頭絡み', '2頭絡み'])
BR.loc[mm, 'archetype_code'] = BR[mm].apply(arch, axis=1)
BR['archetype'] = BR.archetype_code.map(names)
rows = []
for per in ['全期間', 'train', 'test2026']:
    for c in ['0頭絡み', '1頭絡み', '2頭絡み']:
        for L in LAYERS + ['3層合計']:
            s = BR[(BR.cat == c) & ((BR.period == per) if per != '全期間' else True) & ((BR.layer == L) if L != '3層合計' else True)]
            for code in 'ABCDE':
                t = s[s.archetype_code == code]
                rows.append(dict(期間=per, 区分=c, 層=L, archetype_code=code, archetype=names[code], レース数=len(t), 区分内R数=len(s),
                                 比率_pct=round(len(t)/len(s)*100, 2) if len(s) else np.nan,
                                 平均取りこぼし前走大敗数=round(t.miss_prevbad_n.mean(), 3) if len(t) else np.nan,
                                 平均7位以下数=round(t.n7.mean(), 3) if len(t) else np.nan,
                                 三連単配当中央値=t.trifecta_pay.median() if len(t) else np.nan))
AR = pd.DataFrame(rows)
AR.to_csv(f'{OUT}/archetype_comparison.csv', index=False, encoding='utf-8-sig')
print('q25', q25)
print(AR[(AR.層 == '3層合計')][['期間', '区分', 'archetype_code', 'レース数', '区分内R数', '比率_pct']].to_string())
print(AR[(AR.期間 == '全期間') & (AR.層 != '3層合計')][['区分', '層', 'archetype_code', 'レース数', '区分内R数', '比率_pct']].to_string())
# 類型分布の差 0 vs 1
for per in ['全期間', 'train', 'test2026']:
    a = BR[(BR.cat == '1頭絡み') & ((BR.period == per) if per != '全期間' else True)].archetype_code.value_counts().reindex(list('ABCDE')).fillna(0)
    b = BR[(BR.cat == '0頭絡み') & ((BR.period == per) if per != '全期間' else True)].archetype_code.value_counts().reindex(list('ABCDE')).fillna(0)
    chi2, p, _, _ = stats.chi2_contingency(np.vstack([a.values, b.values]))
    print(per, 'archetype 0 vs 1 chi2', round(chi2, 2), 'p', round(p, 5))
    S[f'arch_chi_{per}'] = dict(chi2=round(float(chi2), 2), p=float(p))
BR[BR.cat.isin(['0頭絡み', '1頭絡み', '2頭絡み'])][['rid', 'date', 'race_no', 'layer', 'cat', 'field', 'box', 'placed', 'archetype_code', 'archetype', 'missed_ranks',
    'n_missed', 'n46', 'n7', 'miss_prevbad_n', 'box_prevbad_n', 'moisture', 'gap14_sd', 'gap34_sd', 'top3_vs_46_sd', 'flat', 'trifecta_pay']].sort_values(['cat', 'archetype_code', 'date']).to_csv(
    f'{OUT}/race_archetypes_0_1_2.csv', index=False, encoding='utf-8-sig')

# ---------- 発走前シグナル 1頭絡み vs 0頭絡み ----------
BR['moist_band6'] = BR.moist_band6.fillna('公式水分なし')
sig = ['field', 'moisture', 'yhat_prevday', 'gap14_sd', 'gap34_sd', 'top3_vs_46_sd', 'box_prevbad_n', 'miss_prevbad_n_pre', 'prev_bad_share',
       'box_prev_bw_mean', 'box_lowj_n', 'box_topj_n', 'topj_out_n', 'box_jockey_change_n', 'jockey_change_share', 'shallow_share', 'debut_share',
       'mean_age', 'box_shallow_n', 'race_no']
# 取りこぼし馬の前走大敗は結果側の情報なので発走前シグナルから外す
sig = [c for c in sig if c != 'miss_prevbad_n_pre']
rows = []
def cliffs(a, b):
    # rank-biserial via MWU
    if len(a) == 0 or len(b) == 0: return np.nan
    u = stats.mannwhitneyu(a, b).statistic
    return 2*u/(len(a)*len(b)) - 1
for L in LAYERS + ['3層合計']:
    for f in sig:
        rec = dict(層=L, feature=f)
        signs = []
        for per in ['train', 'test2026', '全期間']:
            m = (BR.layer == L) if L != '3層合計' else pd.Series(True, index=BR.index)
            if per != '全期間': m = m & (BR.period == per)
            a = BR.loc[m & (BR.cat == '1頭絡み'), f].dropna(); b = BR.loc[m & (BR.cat == '0頭絡み'), f].dropna()
            rec[f'{per}_1頭絡み平均'] = round(float(a.mean()), 4) if len(a) else np.nan
            rec[f'{per}_0頭絡み平均'] = round(float(b.mean()), 4) if len(b) else np.nan
            rec[f'{per}_差(1−0)'] = round(float(a.mean() - b.mean()), 4) if len(a) and len(b) else np.nan
            rec[f'{per}_MW_p'] = round(float(stats.mannwhitneyu(a, b).pvalue), 4) if len(a) > 2 and len(b) > 2 else np.nan
            rec[f'{per}_n1'] = len(a); rec[f'{per}_n0'] = len(b)
            if per != '全期間': signs.append(np.sign(a.mean() - b.mean()) if len(a) and len(b) else 0)
        rec['train_test同方向'] = bool(signs[0] == signs[1] and signs[0] != 0)
        rec['train_test両方p<0.05'] = bool(rec['train_MW_p'] < 0.05 and rec['test2026_MW_p'] < 0.05)
        rows.append(rec)
# 参考: 1頭絡み vs その他（0頭絡み以外の非同着）, 0頭絡み vs その他
for f in sig:
    rec = dict(層='3層合計', feature=f + '｜参考比較')
    for per in ['train', 'test2026']:
        m = BR.period == per
        a = BR.loc[m & (BR.cat == '1頭絡み'), f].dropna(); b = BR.loc[m & ~BR.cat.isin(['1頭絡み', '同着例外']), f].dropna()
        c0 = BR.loc[m & (BR.cat == '0頭絡み'), f].dropna(); d0 = BR.loc[m & ~BR.cat.isin(['0頭絡み', '同着例外']), f].dropna()
        rec[f'{per}_1頭絡み−他'] = round(float(a.mean() - b.mean()), 4)
        rec[f'{per}_0頭絡み−他'] = round(float(c0.mean() - d0.mean()), 4)
    rows.append(rec)
SG = pd.DataFrame(rows)
SG.to_csv(f'{OUT}/signal_comparison_train_test.csv', index=False, encoding='utf-8-sig')
print(SG[SG.層 == '3層合計'].drop(columns=['層']).to_string())
for L in LAYERS:
    print(SG[SG.層 == L][['feature', 'train_差(1−0)', 'train_MW_p', 'test2026_差(1−0)', 'test2026_MW_p', 'train_test同方向', 'train_test両方p<0.05']].to_string())

# カテゴリ別条件率: 水分帯・頭数・層
rows = []
BR['field_band'] = np.where(BR.field <= 8, '≤8頭', np.where(BR.field == 9, '9頭', '10頭'))
for col in ['moist_band6', 'field_band', 'layer', 'year']:
    for v, s in BR.groupby(col):
        rec = dict(軸=col, 値=v, R数=len(s))
        for c in CATS:
            rec[CATLBL[c] + '_pct'] = round((s.cat == c).mean()*100, 2)
        rows.append(rec)
pd.DataFrame(rows).to_csv(f'{OUT}/race_condition_involvement_rates.csv', index=False, encoding='utf-8-sig')
print(pd.DataFrame(rows).to_string())

# ---------- 事後参考: 人気 ----------
H['pop_top3'] = (H.popularity <= 3)
rows = []
for c in ['0頭絡み', '1頭絡み', '2頭絡み', '的中']:
    rr = BR[(BR.cat == c)]
    known = []
    for rid, g in H[H.rid.isin(rr.rid)].groupby('rid'):
        if g.popularity.notna().sum() < len(g) - 1: continue
        fav_in_top3 = int(((g.popularity <= 3) & (g.placed == 1)).sum())
        fav1 = g[g.popularity == 1]
        fav1_in_box = int(fav1.in_box.iloc[0]) if len(fav1) else np.nan
        box_fav = int(((g.in_box == 1) & (g.popularity <= 3)).sum())
        missed = g[(g.placed == 1) & (g.in_box == 0)]
        known.append(dict(rid=rid, fav_in_top3=fav_in_top3, fav1_in_box=fav1_in_box, box_fav=box_fav,
                          missed_fav=int((missed.popularity <= 3).sum()), missed_n=len(missed),
                          hit_pop=g[(g.in_box == 1) & (g.placed == 1)].popularity.mean()))
    K = pd.DataFrame(known)
    upset = K.fav_in_top3 == 0
    disagree = (~upset) & (K.fav1_in_box == 0)
    collapse = (~upset) & (K.fav1_in_box == 1)
    rows.append(dict(区分=CATLBL[c], R数=len(rr), 人気判明R=len(K),
                     **{'①大荒れ型(1〜3番人気が3着内0頭)_pct': round(upset.mean()*100, 2)},
                     **{'②見立てズレ型(1番人気BOX外)_pct': round(disagree.mean()*100, 2)},
                     **{'③人気馬共倒れ型(1番人気BOX内)_pct': round(collapse.mean()*100, 2)},
                     BOX内1〜3番人気の平均頭数=round(K.box_fav.mean(), 3),
                     取りこぼし馬のうち1〜3番人気_pct=round(K.missed_fav.sum()/K.missed_n.sum()*100, 2) if K.missed_n.sum() else np.nan,
                     BOX内3着内馬の平均人気=round(K.hit_pop.mean(), 3)))
POP = pd.DataFrame(rows)
POP.to_csv(f'{OUT}/popularity_posthoc_reference.csv', index=False, encoding='utf-8-sig')
print(POP.to_string())

BR.to_csv(f'{OUT}/race_level_h_prev_all3.csv', index=False, encoding='utf-8-sig')
H[['rid', 'date', 'layer', 'year', 'cat', 'umaban', 'horse', 'jockey', 'age', 'finish', 'score', 'model_rank', 'in_box', 'placed', 'prev_finish', 'prev_bad',
   'prev_bw', 'jockey_change', 'shallow', 'career_starts', 'lowj', 'topj', 'popularity']].to_csv(f'{OUT}/_horse_level_h_prev_all3.csv', index=False)
with open(f'{OUT}/_stage2.pkl', 'wb') as f: pickle.dump(S, f)
print('stage2 done')
