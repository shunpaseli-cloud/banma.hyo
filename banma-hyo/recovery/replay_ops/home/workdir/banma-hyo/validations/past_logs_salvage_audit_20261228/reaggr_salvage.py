#!/usr/bin/env python3
"""過去ログ総当たり salvage 掘り起こし（軽量再集計のみ・学習/再推論なし）。
既存ファイルは読み取りのみ。出力は past_logs_salvage_audit_20261228/ のみ。"""
import os, ast, pickle, glob, json
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = os.path.join(V, 'past_logs_salvage_audit_20261228')

def opath(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):  # 上書き禁止
        i = 2
        while os.path.exists(os.path.join(OUT, f'run{i}_{name}')):
            i += 1
        p = os.path.join(OUT, f'run{i}_{name}')
    return p

# ---------- 基準レース表 ----------
base = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv', encoding='utf-8-sig')
rl = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv', encoding='utf-8-sig')
assert (base.rid.values == rl.rid.values).all()
base['year'] = base.date.str[:4].astype(int)
PAYS = [ast.literal_eval(s) for s in rl.pays]
TOP3 = [set(int(x) for x in str(s).split('-')) for s in rl.placed]
RID_IDX = {r: i for i, r in enumerate(base.rid)}
N = len(base)

def norm_box(b):
    if isinstance(b, (tuple, list, np.ndarray)):
        vals = [int(v) for v in b]
        if min(vals) == 0 and 0 in vals:
            pass
        return tuple(sorted(vals))
    s = str(b).strip()
    if s in ('', 'nan', 'None'):
        return None
    return tuple(sorted(int(x) for x in s.replace(',', '-').split('-') if x != ''))

def eval_box(bx, i):
    if bx is None:
        return np.nan, np.nan, np.nan, np.nan
    bs = set(bx)
    hit, pay = 0, 0.0
    for combo, amt in PAYS[i]:
        if set(combo) == bs:
            hit = 1; pay += amt
    k = len(bs & TOP3[i])
    return hit, pay, int(k == 0), k

# 基準の再計算一致確認
bh = np.zeros(N); bp = np.zeros(N); bz = np.zeros(N)
for i, b in enumerate(base.box):
    h, p, z, k = eval_box(norm_box(b), i)
    bh[i], bp[i], bz[i] = h, p, z
assert (bh == base.hit.values).all() and np.allclose(bp, base.pay.values) and (bz == base.zero.values).all(), 'baseline recompute mismatch'

LAYERS = ['≤3歳', '≥4歳平場', '重賞']
BANDS = ['乾<1.8', '雨1.8-2.9', '重≥3.0']
YEARS = [2023, 2024, 2025, 2026]

CANDS = []  # dict(source, cand, hit, pay, zero, boxchanged, note)

def add_from_boxes(source, cand, boxes, note=''):
    h = np.zeros(N); p = np.zeros(N); z = np.zeros(N); ch = np.zeros(N)
    miss = 0
    for i in range(N):
        bx = boxes[i]
        if bx is None:
            miss += 1
            h[i], p[i], z[i] = base.hit[i], base.pay[i], base.zero[i]
            continue
        hh, pp, zz, kk = eval_box(bx, i)
        h[i], p[i], z[i] = hh, pp, zz
        ch[i] = int(set(bx) != set(norm_box(base.box[i])))
    CANDS.append(dict(source=source, cand=cand, hit=h, pay=p, zero=z, changed=ch, note=note + (f' missing_box={miss}' if miss else '')))

def add_from_cols(source, cand, hit, pay, zero, box=None, note=''):
    ch = np.zeros(N) if box is None else np.array([int(set(norm_box(a)) != set(norm_box(b))) if norm_box(a) else 0 for a, b in zip(box, base.box)])
    CANDS.append(dict(source=source, cand=cand, hit=np.asarray(hit, float), pay=np.asarray(pay, float), zero=np.asarray(zero, float), changed=ch, note=note))

# ---------- 1. 横持ち race_boxes ----------
WIDE = {
 'body_sled_and_bw_alt_20261228': 'body_sled_and_bw_alt_20261228/race_boxes_by_candidate.csv',
 'continuous_moisture_feature_20261228': 'continuous_moisture_feature_20261228/race_boxes_by_candidate.csv',
 'feature29_weight_opt_20261228': 'feature29_weight_opt_20261228/race_boxes_by_candidate.csv',
 'moist_x_body_ablation_20261228': 'moist_x_body_ablation_20261228/race_boxes_by_condition.csv',
 'moisture_01pct_bands_20261228': 'moisture_01pct_bands_20261228/race_boxes_by_candidate.csv',
 'moisture_planB_deep_dive_20261228': 'moisture_planB_deep_dive_20261228/race_boxes_by_candidate.csv',
 'moisture_planC_deep_dive_20261228': 'moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv',
}
for src, f in WIDE.items():
    d = pd.read_csv(f'{V}/{f}', encoding='utf-8-sig')
    assert (d.rid.values == base.rid.values).all(), f
    cands = sorted(set(c.split('__', 1)[1] for c in d.columns if '__' in c))
    for c in cands:
        add_from_cols(src, c, d[f'hit__{c}'], d[f'pay__{c}'], d[f'zero__{c}'], d[f'box__{c}'])

# ---------- 2. 対戦歴キャッシュ ----------
hc = pickle.load(open(f'{V}/h2h_feature_trial_20261228/_eval_cache.pkl', 'rb'))
for key, d in hc.items():
    feat, w, gate = key
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    z = (d.cat == '0頭絡み').astype(int)
    add_from_cols('h2h_feature_trial_20261228', f'{feat}|w={w}|gate={gate or "none"}', d.hit, d.pay, z, d.box)

# ---------- 3. 案B evstore（496設定） ----------
ev = pickle.load(open(f'{V}/moisture_planB_deep_dive_20261228/evstore_abc.pkl', 'rb'))
for key, d in ev.items():
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    add_from_cols('moisture_planB_deep_dive_20261228/evstore', f'{key[0]}|{key[1]}', d.hit, d.pay, d.zero, d.box if 'box' in d else None)

# ---------- 4. 相手強度再学習 ----------
oe = pickle.load(open(f'{V}/opp_strength_retrain_20261228/_eval_all.pkl', 'rb'))
for key, d in oe.items():
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    add_from_cols('opp_strength_retrain_20261228', key, d.hit, d.pay, d.zero, d.box)

# ---------- 5. ゼロベース生特徴量（ウォークフォワードOOF合成） ----------
zb = {}
for f in sorted(glob.glob(f'{V}/zero_base_raw_features_20261228/pred_*.csv')):
    d = pd.read_csv(f, encoding='utf-8-sig').set_index('rid').loc[base.rid].reset_index()
    zb[(d.fit.iloc[0], d.model.iloc[0])] = d
yr = base.year.values
for model in sorted(set(m for _, m in zb)):
    boxes = [None] * N
    for i in range(N):
        fit = {2024: 'train2023', 2025: 'train2324', 2026: 'train2325'}.get(yr[i])
        if fit is None:
            continue  # 2023 は学習外予測なし → 基準のまま
        boxes[i] = norm_box(zb[(fit, model)].box.iloc[i])
    add_from_boxes('zero_base_raw_features_20261228', f'wf_oof_{model}', boxes, note='2023は基準のまま(OOFなし)')
    # 標準分割: 2023-24学習モデルを全期間に（2023-24は学習内）
    d = zb[('train2324', model)]
    add_from_boxes('zero_base_raw_features_20261228', f'train2324fit_{model}', [norm_box(x) for x in d.box], note='2023-24は学習内')

# ---------- 6. 騎手減点グリッド ----------
jp = pickle.load(open(f'{V}/jockey_penalty_prod_20261227/grid_per_race.pkl', 'rb'))
for key, d in jp.items():
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    add_from_boxes('jockey_penalty_prod_20261227', f'{key[0]}|{key[1]}', [norm_box(x) for x in d.box], note='基準は当時の本番系列の可能性')

# ---------- 7. 外れ改善案 BOX キャッシュ ----------
sp = pickle.load(open(f'{V}/miss_proposals_backtest_20261227/_stage1_boxes.pkl', 'rb'))
for key, lst in sp['variant_boxes'].items():
    add_from_boxes('miss_proposals_backtest_20261227', f'{key[0]}|{key[1]}', [tuple(sorted(int(v) + 1 for v in x)) for x in lst], note='当時基準=旧本番463的中')

# ---------- 8. 前走N着以下除外 ----------
pf = pd.read_csv(f'{V}/prev_finish_exclude_filter_20261227/per_race_boxes.csv', encoding='utf-8-sig')
for c in ['p1', 'ex5', 'ex6', 'ex7']:
    add_from_boxes('prev_finish_exclude_filter_20261227', c, [norm_box(x) for x in pf[f'{c}_box']], note='当時基準=旧本番463的中')

# ---------- 9. 前走馬体重再学習 ----------
rt = pd.read_csv(f'{V}/retrain_prevweight_jockey_20261228/_race_boxes_by_condition.csv', encoding='utf-8-sig')
for c in [c for c in rt.columns if c.startswith('box_')]:
    add_from_boxes('retrain_prevweight_jockey_20261228', c[4:], [norm_box(x) for x in rt[c]], note='当時基準=旧系列')

print('candidates loaded:', len(CANDS))

# ---------- 集計 ----------
B_HIT = base.hit.values.astype(float); B_PAY = base.pay.values.astype(float); B_ZERO = base.zero.values.astype(float)
layer = base.layer.values; band = base.band.values; year = base.year.values

def slices():
    yield ('通算', '全', np.ones(N, bool))
    for L in LAYERS: yield ('層', L, layer == L)
    for Bd in BANDS + ['水分不明']: yield ('水分帯', Bd, band == Bd)
    for Y in YEARS: yield ('年', str(Y), year == Y)
    for Y in YEARS:
        for L in LAYERS: yield ('年×層', f'{Y}|{L}', (year == Y) & (layer == L))
        for Bd in BANDS: yield ('年×水分帯', f'{Y}|{Bd}', (year == Y) & (band == Bd))
    for L in LAYERS:
        for Bd in BANDS: yield ('層×水分帯', f'{L}|{Bd}', (layer == L) & (band == Bd))
SL = list(slices())

rows = []
for c in CANDS:
    for st, sv, m in SL:
        n = int(m.sum())
        if n == 0: continue
        h = c['hit'][m].sum(); p = c['pay'][m].sum(); z = c['zero'][m].sum()
        bhh = B_HIT[m].sum(); bpp = B_PAY[m].sum(); bzz = B_ZERO[m].sum()
        rows.append((c['source'], c['cand'], st, sv, n, h, h / n * 100, p / (600 * n) * 100, z,
                     bhh, bhh / n * 100, bpp / (600 * n) * 100, bzz,
                     h - bhh, p / (600 * n) * 100 - bpp / (600 * n) * 100, z - bzz, int(c['changed'][m].sum())))
M = pd.DataFrame(rows, columns=['source', 'cand', 'slice_type', 'slice', 'races', 'hits', 'hit_rate_pct', 'roi_pct', 'zero',
                                'base_hits', 'base_hit_rate_pct', 'base_roi_pct', 'base_zero', 'd_hits', 'd_roi_pt', 'd_zero', 'box_changed'])
M.to_csv(opath('candidate_slice_metrics_long.csv'), index=False, encoding='utf-8-sig')

# ---------- 部分採用ハイブリッド（層／水分帯／層×水分帯） ----------
hy_rows = []
PARTS = [('層', L, layer == L) for L in LAYERS] + [('水分帯', Bd, band == Bd) for Bd in BANDS] + \
        [('層×水分帯', f'{L}|{Bd}', (layer == L) & (band == Bd)) for L in LAYERS for Bd in BANDS]
for c in CANDS:
    if c['changed'].sum() == 0:
        continue
    for pt, pv, pm in PARTS:
        if not ((c['changed'] > 0) & pm).any():
            continue
        H = np.where(pm, c['hit'], B_HIT); P = np.where(pm, c['pay'], B_PAY); Z = np.where(pm, c['zero'], B_ZERO)
        rec = dict(source=c['source'], cand=c['cand'], part_type=pt, part=pv, part_races=int(pm.sum()),
                   part_box_changed=int(((c['changed'] > 0) & pm).sum()))
        for Y in YEARS + ['all', '2526']:
            if Y == 'all': m = np.ones(N, bool)
            elif Y == '2526': m = np.isin(year, [2025, 2026])
            else: m = year == Y
            n = m.sum()
            rec[f'hits_{Y}'] = H[m].sum(); rec[f'base_hits_{Y}'] = B_HIT[m].sum(); rec[f'd_hits_{Y}'] = H[m].sum() - B_HIT[m].sum()
            rec[f'roi_{Y}'] = P[m].sum() / (600 * n) * 100; rec[f'd_roi_{Y}'] = (P[m].sum() - B_PAY[m].sum()) / (600 * n) * 100
            rec[f'zero_{Y}'] = Z[m].sum(); rec[f'd_zero_{Y}'] = Z[m].sum() - B_ZERO[m].sum()
            rec[f'hit_rate_{Y}'] = H[m].sum() / n * 100
        # 部分内だけの差
        for Y in [2025, 2026]:
            m = pm & (year == Y)
            rec[f'part_d_hits_{Y}'] = c['hit'][m].sum() - B_HIT[m].sum()
            rec[f'part_d_zero_{Y}'] = c['zero'][m].sum() - B_ZERO[m].sum()
            rec[f'part_races_{Y}'] = int(m.sum())
        hy_rows.append(rec)
HY = pd.DataFrame(hy_rows)
HY.to_csv(opath('partial_adoption_hybrids.csv'), index=False, encoding='utf-8-sig')

# ---------- 候補一覧 ----------
idx = pd.DataFrame([dict(source=c['source'], cand=c['cand'], note=c['note'], box_changed=int(c['changed'].sum()),
                         hits_all=c['hit'].sum(), same_as_base=bool((c['hit'] == B_HIT).all() and np.allclose(c['pay'], B_PAY) and c['changed'].sum() == 0)) for c in CANDS])
idx.to_csv(opath('candidate_index.csv'), index=False, encoding='utf-8-sig')
print(idx.groupby('source').size())
print('done')
