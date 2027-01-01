#!/usr/bin/env python3
"""03_outputs.py — 中間ファイルから成果物CSV 4本と集計表（outputs/）を作る。入力はすべて読み取りのみ。
系列A: 現行本番（SEL_PICK）リプレイ 2023-01-02〜2026-12-21（2026-12-21 は公開保存BOX＝再現と一致）
系列B: 公開保存版 2026-11-06〜2026-12-21
"""
import json, numpy as np, pandas as pd
from scipy import stats
W = '/home/workdir/banma-hyo/validations/miss_analysis_2023_2026/'
OUT = W + 'outputs/'
D = '/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/'
import os; os.makedirs(OUT, exist_ok=True)

A = pd.read_csv(W + 'work/race_metrics_A.csv', dtype={'box': str, 'top3': str})
B = pd.read_csv(W + 'work/race_metrics_B.csv', dtype={'box': str, 'top3': str})
Hh = pd.read_csv(W + 'work/horses.csv', low_memory=False)
pub = pd.read_csv(W + 'work/published_B.csv', dtype={'box_pub': str})
FEAT = ['est_moist', 'sled_weight', 'body_weight', 'age', 'sex_male', 'sex_gelding', 'field', 'race_no', 'gate', 'umaban', 'jockey_count', 'horse_starts', 'horse_prev_fin_mean', 'moist_x_body', 'moist_x_sled', 'body_x_sled', 'last5_fin_std', 'last5_fin_mean', 'same_jockey_n', 'same_jockey_fin_mean', 'same_moist_bucket_n', 'same_moist_bucket_fin_mean', 'sled_change_prev', 'sled_change_vs_last3mean', 'horse_win_streak', 'horse_win_rate_10', 'jockey_win_streak', 'jockey_win_rate_100', 'is_grade']
CONST = ['est_moist', 'field', 'race_no', 'is_grade']  # レース内一定
LAY = {'Y': '≤3歳', 'O_normal': '≥4歳平場', 'O_graded': '重賞'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞']

def jp(d):
    y, m, dd = str(d).split('-'); return f'{int(y)}年{int(m)}月{int(dd)}日'
def nums(s): return [int(x) for x in str(s).split('-') if x not in ('', 'nan')]
def band(x):
    if pd.isna(x): return '欠損'
    if x < 1.0: return '1_<1.0%'
    if x < 1.5: return '2_1.0〜<1.5%'
    if x < 2.0: return '3_1.5〜<2.0%'
    if x < 2.5: return '4_2.0〜<2.5%'
    if x < 3.0: return '5_2.5〜<3.0%'
    return '6_≥3.0%'
BANDS = ['1_<1.0%', '2_1.0〜<1.5%', '3_1.5〜<2.0%', '4_2.0〜<2.5%', '5_2.5〜<3.0%', '6_≥3.0%']

# ---------- 保存済み水分予測（moisture_prediction_log, 状態ファイル 11/07〜12/21）
ML = json.load(open('/workspace/banma-moisture-state/moisture_prediction_log.json'))['races']
ml = pd.DataFrame([dict(rid=k, moistlog_pred=v.get('predicted_moisture'), moistlog_status=v.get('prediction_status')) for k, v in ML.items()])

for X in (A, B):
    X['band'] = X.official.map(band)
    X['est_moist'] = X.LAG  # 29特徴の est_moist = 前レース公式水分（LAG）
A = A.merge(ml, on='rid', how='left'); B = B.merge(ml, on='rid', how='left')
A['yhat_err'] = A.yhat - A.official          # 負 = 過小予測
A['est_err'] = A.est_moist - A.official
A['moistlog_err'] = A.moistlog_pred - A.official
B['yhat_err'] = B.yhat - B.official; B['est_err'] = B.est_moist - B.official; B['moistlog_err'] = B.moistlog_pred - B.official

# ---------- 馬単位: レース内 z と寄与
Hh = Hh.sort_values(['rid', 'no']).reset_index(drop=True)
for f in FEAT:
    g = Hh.groupby('rid')[f]
    mu = g.transform('mean'); sd = g.transform('std')
    Hh['z_' + f] = np.where(sd > 0, (Hh[f] - mu) / sd, np.nan)
# 寄与: ≤3歳 = p9（通常/雨/重）, その他 = 基礎 learned_model（通常/雨: LAG>=1.8）
p9 = json.load(open(D + 'learned_model_y_signals_p9.json'))
lm = json.load(open(D + 'learned_model.json')); lr = json.load(open(D + 'learned_model_rain.json'))
def coef(m):
    b = np.array(m['b'][1:30], float); sd = np.array(m['sd'][:29], float); sd = np.where(sd > 0, sd, 1.0)
    return b / sd
CY = {'normal': coef(p9['final']['finish']), 'rain': coef(p9['rain_final']['finish']), 'heavy': coef(p9['heavy_int']['finish'])}
CB = {'normal': coef(lm['final']['finish']), 'rain': coef(lr['final']['finish'])}
rmeta = A.set_index('rid')
comp = rmeta.prod_component.to_dict(); lagm = rmeta.LAG.to_dict(); laym = rmeta.layer.to_dict()
def which(rid):
    if laym[rid] == 'Y':
        c = comp.get(rid); return c if c in ('normal', 'rain', 'heavy') else ('rain' if (lagm.get(rid) or 0) >= 1.8 else 'normal')
    return 'rain' if (lagm.get(rid) or 0) >= 1.8 else 'normal'
Hh['model_used'] = Hh.rid.map(lambda r: ('p9_' if laym[r] == 'Y' else 'base_') + which(r))
Z = Hh[['z_' + f for f in FEAT]].values
Cmat = np.vstack([ (CY if laym[r] == 'Y' else CB)[which(r)] for r in Hh.rid ])
CON = Z * Cmat  # 欠損 z は NaN → 寄与も NaN（欠損は寄与0＝平均扱いと等価だが、差分では両者欠損を除く）
for j, f in enumerate(FEAT):
    Hh['c_' + f] = CON[:, j]

G = {rid: g.set_index('no') for rid, g in Hh.groupby('rid')}

def top3set(g): return set(g.index[g.finish <= 3])

def feat_race_summary(rid, box):
    """予測3頭平均 vs 確定1〜3着平均、予測3頭（外した側）平均 vs 非選択の確定1〜3着（取りこぼし側）平均"""
    g = G[rid]; b = [x for x in nums(box) if x in g.index]; top = top3set(g)
    miss = sorted(top - set(b)); flown = sorted(set(b) - top)
    out = {}
    for f in FEAT:
        pb = g.loc[b, f].mean() if b else np.nan
        pt = g.loc[sorted(top), f].mean() if top else np.nan
        out['box_minus_top3_' + f] = pb - pt
        if miss and flown:
            out['dz_miss_minus_flown_' + f] = g.loc[miss, 'z_' + f].mean() - g.loc[flown, 'z_' + f].mean()
            out['dc_flown_minus_miss_' + f] = g.loc[flown, 'c_' + f].mean() - g.loc[miss, 'c_' + f].mean()
    out['_miss'] = '-'.join(map(str, miss)); out['_flown'] = '-'.join(map(str, flown))
    return out

# ---------- 1. miss_races_2023_2026.csv
KEYF = ['horse_prev_fin_mean', 'last5_fin_mean', 'sled_weight', 'body_weight', 'umaban', 'gate', 'age', 'horse_starts', 'jockey_win_rate_100', 'sled_change_prev', 'same_moist_bucket_fin_mean', 'last5_fin_std']
missA = A[A.miss == 1].copy()
rows = [feat_race_summary(r.rid, r.box) for _, r in missA.iterrows()]
FS = pd.DataFrame(rows, index=missA.index)
bmap = B.set_index('rid')
pubmap = pub.set_index('rid')
out = pd.DataFrame({
    '日付': missA.date.map(jp), 'date': missA.date, 'R': missA.rid.str[-2:].astype(int), 'レースID': missA.rid,
    '層': missA.layer_jp, '出走頭数': missA.starters, '公式水分%': missA.official, '公式水分帯': missA.band.str[2:],
    'yhat(前日帯)': missA.yhat.round(3), 'est_moist(29特徴,前レース公式水分)': missA.est_moist,
    '水分予測ログ_predicted_moisture': missA.moistlog_pred, '水分予測ログ_status': missA.moistlog_status,
    '公開保存_使用水分': missA.rid.map(pubmap.moist_used), '≤3歳モデル区分(再現)': missA.prod_component,
    '予測BOX(系列A再現)': missA.box, '確定1〜3着': missA.top3, '的中(系列A)': missA.hit,
    'BOX内1〜3着絡み頭数': missA.overlap, '区分': missA.category,
    '予測3頭の平均着順': missA.box_mean_finish.round(2), '予測3頭の最良着順': missA.box_best_finish,
    '確定1〜3着の予測順位平均': missA.top3_mean_rank.round(2), '確定1〜3着の予測順位最悪': missA.top3_worst_rank,
    'スコア接戦度(1位−4位)': missA.score_gap_1_4.round(4),
    '予測BOX外の確定1〜3着馬(取りこぼし)': FS['_miss'], '予測BOX内の4着以下馬(外した側)': FS['_flown'],
    '三連単払戻(円/100円)': missA.pay,
})
for f in KEYF:
    out[f'特徴{f}_予測3頭平均−確定1〜3着平均'] = FS['box_minus_top3_' + f].round(3)
for f in ['horse_prev_fin_mean', 'sled_weight', 'umaban', 'body_weight']:
    out[f'z差_{f}_取りこぼし−外した側'] = FS['dz_miss_minus_flown_' + f].round(3)
# 系列B 併記
out['系列B_公開区分'] = missA.rid.map(pubmap.timing)
out['系列B_予測BOX'] = missA.rid.map(bmap.box)
out['系列B_的中'] = missA.rid.map(bmap.hit)
out['系列B_絡み頭数'] = missA.rid.map(bmap.overlap)
out['系列B_区分'] = missA.rid.map(bmap.category)
# 系列Bで不的中だが系列Aで的中だったレースも一覧に含める（系列Bのみの不的中）
extraB = B[(B.miss == 1) & (~B.rid.isin(set(missA.rid)))]
if len(extraB):
    ex = pd.DataFrame({'日付': extraB.date.map(jp), 'date': extraB.date, 'R': extraB.rid.str[-2:].astype(int), 'レースID': extraB.rid,
        '層': extraB.layer_jp, '出走頭数': extraB.starters, '公式水分%': extraB.official, '予測BOX(系列A再現)': extraB.rid.map(A.set_index('rid').box),
        '確定1〜3着': extraB.top3, '的中(系列A)': extraB.rid.map(A.set_index('rid').hit), '区分': '系列A的中・系列B不的中',
        '系列B_公開区分': extraB.timing, '系列B_予測BOX': extraB.box, '系列B_的中': extraB.hit, '系列B_絡み頭数': extraB.overlap, '系列B_区分': extraB.category})
    out = pd.concat([out, ex], ignore_index=True).sort_values('レースID')
out.to_csv(W + 'miss_races_2023_2026.csv', index=False, encoding='utf-8-sig')
n_missA = int((A.miss == 1).sum())

# ---------- 2. zero_overlap_29feat_2023_2026.csv
zero_ids = list(A[A.zero == 1].rid)
zr = []
for rid in zero_ids:
    g = G[rid]; r = rmeta.loc[rid]; b = set(nums(r.box)); top = top3set(g)
    nstart = r.starters
    for no, h in g.iterrows():
        fin = h.finish
        fin_eff = fin if pd.notna(fin) else (nstart + 1 if h.status in ('did_not_finish', 'dnf', 'disqualified') else np.nan)
        role = '予測BOX(外した側)' if no in b else ('確定1〜3着(取りこぼし)' if no in top else 'その他')
        row = dict(日付=jp(r.date), date=r.date, R=int(rid[-2:]), レースID=rid, 層=LAY[r.layer], 公式水分=r.official, yhat=r.yhat,
                   予測BOX=r.box, 確定1〜3着=r.top3, 馬番=no, 馬名=h['name'], 役割=role, 確定着順=fin, 状態=h.status,
                   着順_打切込=fin_eff, 予測順位=h.prod_rank, スコア=h.score, モデル=h.model_used,
                   順位と着順の差=(fin_eff - h.prod_rank) if pd.notna(fin_eff) and pd.notna(h.prod_rank) else np.nan)
        for f in FEAT:
            row[f] = h[f]; row['z_' + f] = h['z_' + f]; row['寄与_' + f] = h['c_' + f]
        zr.append(row)
Z0 = pd.DataFrame(zr)
Z0.to_csv(W + 'zero_overlap_29feat_2023_2026.csv', index=False, encoding='utf-8-sig')

# ---------- 3. feature_29_miss_patterns.csv
def per_race_diffs(X, boxcol='box'):
    rows = []
    for _, r in X.iterrows():
        s = feat_race_summary(r.rid, r[boxcol])
        s.update(rid=r.rid, date=r.date, layer=r.layer, hit=r.hit, overlap=r.overlap, zero=r.zero, miss=r.miss, band=r.band)
        g = G[r.rid]; b = [x for x in nums(r[boxcol]) if x in g.index]; top = sorted(top3set(g))
        for f in FEAT:
            s['lvl_box_' + f] = g.loc[b, 'z_' + f].mean() if b else np.nan   # 予測3頭のレース内z平均（モデルが好む方向の強さ）
            s['race_mean_' + f] = g[f].mean()
        rows.append(s)
    return pd.DataFrame(rows)
PA = per_race_diffs(A)
PB = per_race_diffs(B)
PA.to_csv(W + 'work/perrace_featdiff_A.csv', index=False)
PB.to_csv(W + 'work/perrace_featdiff_B.csv', index=False)

def cat3(df):
    return np.where(df.hit == 1, '的中', np.where(df.zero == 1, '完全全外し', '不的中1〜2頭絡み'))
PA['cat3'] = cat3(PA); PB['cat3'] = cat3(PB)

periods = {
    '全期間': lambda d: d.date >= '2023',
    '2023〜2025年': lambda d: d.date < '2026',
    '2026年1月〜10月': lambda d: (d.date >= '2026-01-01') & (d.date < '2026-11-01'),
    '2026年11月〜12月21日': lambda d: d.date >= '2026-11-01',
}
frows = []
for f in FEAT:
    row = {'特徴': f, 'レース内一定': f in CONST}
    for c in ['的中', '不的中1〜2頭絡み', '完全全外し']:
        sub = PA[PA.cat3 == c]
        row[f'予測3頭のレース内z平均_{c}'] = sub['lvl_box_' + f].mean()
        row[f'レース平均_{c}'] = sub['race_mean_' + f].mean()
    # 完全全外し vs 的中（予測3頭z平均）
    a = PA[PA.cat3 == '完全全外し']['lvl_box_' + f].dropna(); b_ = PA[PA.cat3 == '的中']['lvl_box_' + f].dropna()
    if len(a) > 2 and len(b_) > 2 and f not in CONST:
        row['完全全外し−的中_予測3頭z平均差'] = a.mean() - b_.mean()
        row['完全全外しvs的中_p(Welch)'] = stats.ttest_ind(a, b_, equal_var=False).pvalue
        sp = np.sqrt(((len(a) - 1) * a.var() + (len(b_) - 1) * b_.var()) / (len(a) + len(b_) - 2))
        row['効果量Cohen_d'] = (a.mean() - b_.mean()) / sp if sp > 0 else np.nan
    for pn, pf in periods.items():
        sub = PA[pf(PA) & (PA.miss == 1)]
        dz = sub['dz_miss_minus_flown_' + f].dropna(); dc = sub['dc_flown_minus_miss_' + f].dropna()
        row[f'不的中_{pn}_z差(取りこぼし−外した側)'] = dz.mean() if len(dz) else np.nan
        row[f'不的中_{pn}_寄与差(外した側−取りこぼし)'] = dc.mean() if len(dc) else np.nan
        row[f'不的中_{pn}_R数'] = len(dz)
        z0 = PA[pf(PA) & (PA.zero == 1)]
        dz0 = z0['dz_miss_minus_flown_' + f].dropna(); dc0 = z0['dc_flown_minus_miss_' + f].dropna()
        row[f'完全全外し_{pn}_z差(取りこぼし−外した側)'] = dz0.mean() if len(dz0) else np.nan
        row[f'完全全外し_{pn}_寄与差(外した側−取りこぼし)'] = dc0.mean() if len(dc0) else np.nan
        row[f'完全全外し_{pn}_押し上げ発生率%'] = 100 * (dc0 > 0).mean() if len(dc0) else np.nan
        row[f'完全全外し_{pn}_R数'] = len(dz0)
        if len(dz0) > 2 and f not in CONST:
            row[f'完全全外し_{pn}_z差p(t検定)'] = stats.ttest_1samp(dz0, 0).pvalue
    # 寄与トップになった割合（完全全外し・全期間）
    frows.append(row)
FP = pd.DataFrame(frows)
# 完全全外しで「外した側を最も押し上げた寄与」トップ特徴の頻度
dcols = ['dc_flown_minus_miss_' + f for f in FEAT if f not in CONST]
def topfreq(sub):
    cnt = {}
    for _, r in sub.iterrows():
        v = r[dcols].astype(float)
        if v.notna().sum() == 0: continue
        k = v.idxmax().replace('dc_flown_minus_miss_', ''); cnt[k] = cnt.get(k, 0) + 1
    return cnt
for pn, pf in periods.items():
    c = topfreq(PA[pf(PA) & (PA.zero == 1)]); tot = sum(c.values()) or 1
    FP[f'完全全外し_{pn}_押し上げ寄与トップ頻度%'] = FP['特徴'].map(lambda f: 100 * c.get(f, 0) / tot)
cB = topfreq(PB[PB.zero == 1]); totB = sum(cB.values()) or 1
FP['系列B完全全外し_押し上げ寄与トップ頻度%'] = FP['特徴'].map(lambda f: 100 * cB.get(f, 0) / totB)
for c in ['的中', '不的中1〜2頭絡み', '完全全外し']:
    sub = PB[PB.cat3 == c]
    FP[f'系列B_完全全外し_z差(取りこぼし−外した側)_{c}' if c == '完全全外し' else f'系列B_{c}_取りこぼし−外した側z差'] = [sub['dz_miss_minus_flown_' + f].mean() if 'dz_miss_minus_flown_' + f in sub else np.nan for f in FEAT]
FP['p9通常モデル係数/sd'] = CY['normal']; FP['p9雨モデル係数/sd'] = CY['rain']; FP['p9重モデル係数/sd'] = CY['heavy']
FP['基礎通常モデル係数/sd'] = CB['normal']; FP['基礎雨モデル係数/sd'] = CB['rain']
FP.round(4).to_csv(W + 'feature_29_miss_patterns.csv', index=False, encoding='utf-8-sig')

# ---------- 4. daily_zero_hit_days.csv
def daily(X, series):
    rows = []
    for d, g in X.groupby('date'):
        row = dict(系列=series, date=d, 日付=jp(d), 年=int(d[:4]), 月=int(d[5:7]), R数=len(g), 的中=int(g.hit.sum()),
                   不的中=int(g.miss.sum()), 完全全外し=int(g.zero.sum()), 全敗日=int(g.hit.sum() == 0),
                   公式水分平均=round(g.official.mean(), 3) if g.official.notna().any() else np.nan,
                   公式水分帯=band(g.official.mean())[2:], yhat=round(g.yhat.mean(), 3) if g.yhat.notna().any() else np.nan,
                   参考回収率pct=round(100 * g.pay.sum() / (600 * len(g)), 1))
        for L in LAYERS:
            gg = g[g.layer_jp == L]; row[f'{L}_R数'] = len(gg); row[f'{L}_的中'] = int(gg.hit.sum()); row[f'{L}_完全全外し'] = int(gg.zero.sum())
        rows.append(row)
    dd = pd.DataFrame(rows).sort_values('date').reset_index(drop=True)
    # 連続全敗（開催日の並び）
    run = 0; runs = []
    for v in dd.全敗日: 
        run = run + 1 if v == 1 else 0; runs.append(run)
    dd['連続全敗日数(当日まで)'] = runs
    # 各連続の長さ
    end = [0] * len(dd)
    i = 0
    while i < len(dd):
        if dd.全敗日[i] == 1:
            j = i
            while j + 1 < len(dd) and dd.全敗日[j + 1] == 1: j += 1
            for k in range(i, j + 1): end[k] = j - i + 1
            i = j + 1
        else: i += 1
    dd['所属する連続全敗の長さ'] = end
    return dd
DA = daily(A, 'A_現行本番リプレイ'); DB = daily(B, 'B_公開保存版')
DL = pd.concat([DA, DB], ignore_index=True)
# 集計行を下に付ける
agg = []
def add_agg(dd, series, key, label):
    for k, g in dd.groupby(key):
        agg.append(dict(系列=series, 日付=f'[集計] {label}={k}', R数=int(g.R数.sum()), 的中=int(g.的中.sum()), 開催日数=len(g), 全敗日=int(g.全敗日.sum()),
                        全敗日率pct=round(100 * g.全敗日.mean(), 1), 完全全外し=int(g.完全全外し.sum()), 公式水分平均=round(g.公式水分平均.mean(), 3)))
for dd, s in [(DA, 'A_現行本番リプレイ'), (DB, 'B_公開保存版')]:
    add_agg(dd, s, '年', '年'); add_agg(dd, s, '月', '月(全年合算)'); add_agg(dd.assign(ym=dd.年.astype(str) + '-' + dd.月.astype(str).str.zfill(2)), s, 'ym', '年月'); add_agg(dd, s, '公式水分帯', '日平均公式水分帯')
AG = pd.DataFrame(agg)
DL2 = pd.concat([DL, AG], ignore_index=True)
DL2.to_csv(W + 'daily_zero_hit_days.csv', index=False, encoding='utf-8-sig')
DA.to_csv(OUT + 'daily_A.csv', index=False); DB.to_csv(OUT + 'daily_B.csv', index=False)

# ---------- 集計表
def summ(g):
    n = len(g)
    return pd.Series(dict(R数=n, 的中=int(g.hit.sum()), 的中率pct=round(100 * g.hit.mean(), 2) if n else np.nan,
        不的中=int(g.miss.sum()), 絡み1頭=int(((g.miss == 1) & (g.overlap == 1)).sum()), 絡み2頭=int(((g.miss == 1) & (g.overlap == 2)).sum()),
        絡み3頭_不的中=int(((g.miss == 1) & (g.overlap == 3)).sum()),
        完全全外し=int(g.zero.sum()), 完全全外し率pct=round(100 * g.zero.mean(), 2) if n else np.nan,
        平均絡み頭数=round(g.overlap.mean(), 3) if n else np.nan, 参考回収率pct=round(100 * g.pay.sum() / (600 * n), 1) if n else np.nan))
def dayrate(dd, key=None, mask=None):
    d = dd if mask is None else dd[mask]
    if key is None: return pd.Series(dict(開催日数=len(d), 全敗日=int(d.全敗日.sum()), 全敗日率pct=round(100 * d.全敗日.mean(), 1) if len(d) else np.nan))
    return d.groupby(key).apply(lambda g: pd.Series(dict(開催日数=len(g), 全敗日=int(g.全敗日.sum()), 全敗日率pct=round(100 * g.全敗日.mean(), 1))))

tabs = {}
tabs['year_layer_A'] = A.groupby(['year', 'layer_jp']).apply(summ).reset_index()
tabs['year_A'] = A.groupby('year').apply(summ).reset_index().merge(dayrate(DA, '年').reset_index().rename(columns={'年': 'year'}), on='year')
tabs['layer_A'] = A.groupby('layer_jp').apply(summ).reset_index()
tabs['total_A'] = summ(A).to_frame().T.join(dayrate(DA).to_frame().T)
A['ym'] = A.date.str[:7]
tabs['month_A'] = A.groupby('month').apply(summ).reset_index()
tabs['ym_A'] = A.groupby('ym').apply(summ).reset_index().merge(DA.assign(ym=DA.date.str[:7]).groupby('ym').全敗日.agg(['size', 'sum']).reset_index().rename(columns={'size': '開催日数', 'sum': '全敗日'}), on='ym')
tabs['yearmonth_A'] = A.groupby(['year', 'month']).apply(summ).reset_index()
def per(d):
    if d < '2026-01-01': return '1_2023〜2025年'
    if d < '2026-11-01': return '2_2026年1月〜10月'
    if d < '2026-11-16': return '3_2026年11月1日〜15日'
    if d <= '2026-12-19': return '4_2026年11月16日〜12月19日'
    return '5_2026年12月20日〜21日'
A['period'] = A.date.map(per); B['period'] = B.date.map(per)
tabs['period_layer_A'] = A.groupby(['period', 'layer_jp']).apply(summ).reset_index()
tabs['period_A'] = A.groupby('period').apply(summ).reset_index()
tabs['band_A'] = A.groupby('band').apply(summ).reset_index()
tabs['band_layer_A'] = A.groupby(['band', 'layer_jp']).apply(summ).reset_index()
tabs['band_year_A'] = A.groupby(['year', 'band']).apply(summ).reset_index()
tabs['band_period_A'] = A.groupby(['period', 'band']).apply(summ).reset_index()
tabs['band_day_A'] = dayrate(DA, '公式水分帯').reset_index()
# 日別全敗: 層別（その層のレースがすべて不的中）
dl = []
for L in LAYERS:
    for d, g in A[A.layer_jp == L].groupby('date'):
        dl.append(dict(層=L, date=d, zero_day=int(g.hit.sum() == 0), year=int(d[:4])))
DLAY = pd.DataFrame(dl)
tabs['layer_zeroday_A'] = DLAY.groupby(['層', 'year']).agg(開催日数=('zero_day', 'size'), 層内全敗日=('zero_day', 'sum'), 層内全敗日率pct=('zero_day', lambda s: round(100 * s.mean(), 1))).reset_index()

# 系列B
tabs['layer_B'] = B.groupby('layer_jp').apply(summ).reset_index()
tabs['total_B'] = summ(B).to_frame().T.join(dayrate(DB).to_frame().T)
tabs['period_B'] = B.groupby('period').apply(summ).reset_index()
tabs['band_B'] = B.groupby('band').apply(summ).reset_index()
tabs['daily_B'] = DB
tabs['timing_B'] = B.groupby('timing').apply(summ).reset_index()
# A vs B 同一レース比較
cmp_ = B[['rid', 'box', 'hit', 'overlap']].merge(A[['rid', 'box', 'hit', 'overlap']], on='rid', suffixes=('_B', '_A'))
tabs['AB_compare'] = pd.DataFrame([dict(R数=len(cmp_), BOX相違=int((cmp_.box_A != cmp_.box_B).sum()), A的中=int(cmp_.hit_A.sum()), B的中=int(cmp_.hit_B.sum()),
    A完全全外し=int((cmp_.overlap_A == 0).sum()), B完全全外し=int((cmp_.overlap_B == 0).sum()))])

# 水分予測誤差
def errbin(e):
    if pd.isna(e): return None
    if e <= -0.5: return '1_過小(誤差≤−0.5)'
    if e < -0.2: return '2_やや過小(−0.5<誤差<−0.2)'
    if e <= 0.2: return '3_ほぼ一致(|誤差|≤0.2)'
    if e < 0.5: return '4_やや過大(0.2<誤差<0.5)'
    return '5_過大(誤差≥+0.5)'
for col, nm in [('yhat_err', 'yhat'), ('est_err', 'est_moist(LAG)'), ('moistlog_err', '水分予測ログ')]:
    A[nm + '_bin'] = A[col].map(errbin)
    tabs[f'err_{nm}_A'] = A.dropna(subset=[nm + '_bin']).groupby(nm + '_bin').apply(summ).reset_index()
    tabs[f'err_{nm}_period_A'] = A.dropna(subset=[nm + '_bin']).groupby(['period', nm + '_bin']).apply(summ).reset_index()
    cov = A[A[col].notna()]
    tabs[f'cov_{nm}'] = pd.DataFrame([dict(指標=nm, R数=len(cov), 開始=cov.date.min(), 終了=cov.date.max(), 平均誤差=round(cov[col].mean(), 3), 平均絶対誤差=round(cov[col].abs().mean(), 3))])
tabs['moistlog_status'] = A[A.moistlog_status.notna()].groupby(['moistlog_status']).apply(summ).reset_index()

# レース全体特性
chars = ['starters', 'sled_range', 'sled_mean', 'official', 'yhat', 'score_gap_1_4', 'score_gap_1_4_sd', 'score_gap_3_4', 'prevfin_std', 'body_mean', 'box_mean_finish', 'top3_mean_rank', 'top3_worst_rank']
cr = []
for c in chars:
    row = {'特性': c}
    for cname in ['的中', '不的中1〜2頭絡み', '完全全外し']:
        m = {'的中': A.hit == 1, '不的中1〜2頭絡み': (A.miss == 1) & (A.zero == 0), '完全全外し': A.zero == 1}[cname]
        row[cname + '_平均'] = A[m][c].mean(); row[cname + '_中央値'] = A[m][c].median()
    a = A[A.zero == 1][c].dropna(); b_ = A[A.hit == 1][c].dropna()
    row['完全全外し−的中'] = a.mean() - b_.mean()
    row['p(Mann-Whitney)'] = stats.mannwhitneyu(a, b_).pvalue if len(a) > 2 and len(b_) > 2 else np.nan
    sp = np.sqrt(((len(a) - 1) * a.var() + (len(b_) - 1) * b_.var()) / (len(a) + len(b_) - 2))
    row['Cohen_d'] = (a.mean() - b_.mean()) / sp if sp > 0 else np.nan
    cr.append(row)
tabs['race_chars_A'] = pd.DataFrame(cr)
# 接戦度四分位
A['gap_q'] = pd.qcut(A.score_gap_1_4_sd, 4, labels=['Q1_接戦', 'Q2', 'Q3', 'Q4_差大'])
tabs['gapq_A'] = A.groupby('gap_q', observed=True).apply(summ).reset_index()
A['field_g'] = np.where(A.starters <= 8, '≤8頭', np.where(A.starters == 9, '9頭', '10頭'))
tabs['field_A'] = A.groupby('field_g').apply(summ).reset_index()

# 構造パターン: 予測3頭 vs 取りこぼし の特徴について、年別の一貫性（完全全外し）
st = []
for f in FEAT:
    if f in CONST: continue
    row = {'特徴': f}
    signs = []
    for y in [2023, 2024, 2025, 2026]:
        sub = PA[(PA.zero == 1) & (PA.date.str[:4] == str(y))]['dz_miss_minus_flown_' + f].dropna()
        row[f'{y}_z差'] = sub.mean() if len(sub) else np.nan
        row[f'{y}_p'] = stats.ttest_1samp(sub, 0).pvalue if len(sub) > 2 else np.nan
        signs.append(np.sign(sub.mean()) if len(sub) else 0)
    sub = PA[(PA.zero == 1) & (PA.date >= '2026-11-01')]['dz_miss_minus_flown_' + f].dropna()
    row['2026年11〜12月_z差'] = sub.mean(); row['2026年11〜12月_p'] = stats.ttest_1samp(sub, 0).pvalue if len(sub) > 2 else np.nan
    # 的中レースでは flown/miss が定義されないので、不的中1〜2頭絡みと比較
    s12 = PA[(PA.miss == 1) & (PA.zero == 0)]['dz_miss_minus_flown_' + f].dropna(); s0 = PA[PA.zero == 1]['dz_miss_minus_flown_' + f].dropna()
    row['不的中1〜2頭絡み_z差'] = s12.mean(); row['完全全外しvs1〜2頭絡み_p'] = stats.ttest_ind(s0, s12, equal_var=False).pvalue
    row['全年同符号'] = len(set(signs)) == 1
    # 交互作用: 水分帯別（完全全外し）
    for bd, lab in [(PA.band.isin(BANDS[:3]), '公式<2.0%'), (PA.band.isin(BANDS[3:]), '公式≥2.0%')]:
        s = PA[(PA.zero == 1) & bd]['dz_miss_minus_flown_' + f].dropna(); row[f'完全全外し_{lab}_z差'] = s.mean()
    st.append(row)
tabs['structural_zero_by_year'] = pd.DataFrame(st)

# 予測3頭の構成: BOX内の内外枠・斤量など（予測3頭平均の全体平均との比較は上のFP）
# 連続不的中（レース単位）
runs = []; cur = 0; start = None
for _, r in A.iterrows():
    if r.hit == 0:
        if cur == 0: start = r.rid
        cur += 1
    else:
        if cur: runs.append((cur, start, prev))
        cur = 0
    prev = r.rid
if cur: runs.append((cur, start, prev))
tabs['miss_streaks_A'] = pd.DataFrame(sorted(runs, reverse=True)[:10], columns=['連続不的中R数', '開始rid', '終了rid'])

for k, v in tabs.items():
    v.to_csv(OUT + f'{k}.csv', index=False, encoding='utf-8-sig')

pd.set_option('display.width', 260); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 300)
print('miss list rows', len(out), 'series A misses', n_missA, 'extra B-only misses', len(extraB))
print('zero races', len(zero_ids), 'zero horse rows', len(Z0))
for k in ['total_A', 'year_A', 'year_layer_A', 'layer_A', 'period_A', 'period_layer_A', 'band_A', 'band_day_A', 'band_layer_A', 'total_B', 'layer_B', 'period_B', 'band_B', 'timing_B', 'AB_compare',
          'err_yhat_A', 'err_est_moist(LAG)_A', 'err_水分予測ログ_A', 'cov_yhat', 'cov_est_moist(LAG)', 'cov_水分予測ログ', 'race_chars_A', 'gapq_A', 'field_A', 'layer_zeroday_A', 'miss_streaks_A', 'month_A']:
    print('\n#####', k); print(tabs[k].round(3).to_string())
print('\n##### structural'); print(tabs['structural_zero_by_year'].round(3).to_string())
cols = ['特徴', '予測3頭のレース内z平均_的中', '予測3頭のレース内z平均_完全全外し', '完全全外し−的中_予測3頭z平均差', '完全全外しvs的中_p(Welch)',
        '完全全外し_全期間_z差(取りこぼし−外した側)', '完全全外し_全期間_寄与差(外した側−取りこぼし)', '完全全外し_全期間_押し上げ発生率%', '完全全外し_全期間_z差p(t検定)', '完全全外し_全期間_押し上げ寄与トップ頻度%',
        '完全全外し_2023〜2025年_z差(取りこぼし−外した側)', '完全全外し_2026年11月〜12月21日_z差(取りこぼし−外した側)', '完全全外し_2026年11月〜12月21日_寄与差(外した側−取りこぼし)', '不的中_全期間_z差(取りこぼし−外した側)']
print('\n##### FP'); print(FP[cols].round(3).to_string())
for s, dd in [('A', DA), ('B', DB)]:
    z = dd[dd.全敗日 == 1]
    print(f'\n##### daily {s}: days', len(dd), 'zero days', len(z), 'max run', dd.所属する連続全敗の長さ.max())
    rr = dd[dd.所属する連続全敗の長さ >= 4][['日付', '所属する連続全敗の長さ']].drop_duplicates()
    # runs list
    runs = []; i = 0
    while i < len(dd):
        if dd.全敗日[i] == 1:
            j = i
            while j + 1 < len(dd) and dd.全敗日[j + 1] == 1: j += 1
            runs.append((j - i + 1, dd.日付[i], dd.日付[j])); i = j + 1
        else: i += 1
    print(sorted(runs, reverse=True)[:8])
print(DB[['日付', 'R数', '的中', '完全全外し', '全敗日', '公式水分平均']].to_string())
print(DA[DA.date >= '2026-10-01'][['日付', 'R数', '的中', '完全全外し', '全敗日', '公式水分平均', '所属する連続全敗の長さ']].to_string())
