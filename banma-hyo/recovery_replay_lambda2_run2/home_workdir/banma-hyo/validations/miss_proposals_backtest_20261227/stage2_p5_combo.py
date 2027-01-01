#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案5評価・組み合わせ検証・成果物出力（stage1 の結果を使用、読み取り専用入力）。"""
import json, pickle, hashlib, itertools
import numpy as np, pandas as pd
OUT = '/home/workdir/banma-hyo/validations/miss_proposals_backtest_20261227'
V = '/home/workdir/banma-hyo/validations'
exec(open(f'{OUT}/backtest_5proposals.py').read().split('# scores')[0].split('# ---------------- data ----------------')[0])  # constants only
S1 = pickle.load(open(f'{OUT}/_stage1.pkl', 'rb')); SB = pickle.load(open(f'{OUT}/_stage1_boxes.pkl', 'rb'))
BASE = S1['BASE']; PRE = S1['PRE']; best = S1['best']; gap14 = S1['gap14']; thr_q = S1['thr_q']
variant_eval = S1['variant_eval']; variant_boxes = SB['variant_boxes']
G = pd.DataFrame(S1['grid_rows'])
STAKE = 600; LAYERS = ['≤3歳', '≥4歳平場', '重賞']

# ---------- rebuild race structures (same as stage1) ----------
src = open(f'{OUT}/backtest_5proposals.py').read()
core = src.split('# scores')[0]
exec(core)
S_pre = [rc['s0'] for rc in races]
S_base = [rc['s0'] - np.where(rc['lowj'], 0.05 * rc['sd'], 0.0) if rc['layer'] == '≤3歳' else rc['s0'] for rc in races]
BOX_base = SB['BOX_base']
rid_index = {rc['rid']: i for i, rc in enumerate(races)}

def periods(D):
    return {'train_2023_2025': D.date <= '2025-12-31', 'test_2026': D.date >= '2026-01-01',
            'test_2026_11_12': D.date >= '2026-11-01', 'all': D.date >= '2023'}
def summarize(D, B=BASE):
    out = {}
    D = D.copy(); D['bhit'] = B.hit.values; D['bpay'] = B.pay.values; D['bcat'] = B.cat.values; D['bbox'] = B.box.values
    for pn, pm in periods(D).items():
        for L in ['3層合計'] + LAYERS:
            m = pm if L == '3層合計' else (pm & (D.layer == L))
            n = int(m.sum())
            if n == 0: continue
            r = dict(races=n, hits=int(D.hit[m].sum()), base_hits=int(D.bhit[m].sum()))
            r['diff_hits'] = r['hits'] - r['base_hits']; r['hit_rate_pct'] = r['hits'] / n * 100
            for c in ['0頭絡み', '1頭絡み', '2頭絡み', '的中', '同着例外']:
                r[f'n_{c}'] = int((D.cat[m] == c).sum()); r[f'base_n_{c}'] = int((D.bcat[m] == c).sum())
            r['roi_pct'] = D.pay[m].sum() / (n * STAKE) * 100; r['base_roi_pct'] = D.bpay[m].sum() / (n * STAKE) * 100
            r['boxes_changed'] = int((D.box[m] != D.bbox[m]).sum())
            r['gained'] = int(((D.hit == 1) & (D.bhit == 0) & m).sum()); r['lost'] = int(((D.hit == 0) & (D.bhit == 1) & m).sum())
            out[(pn, L)] = r
    return out

# ---------- 案5 ----------
deep = pd.read_csv(f'{V}/miss_deep_dive_2023_2026/race_level_miss_deep_dive.csv', encoding='utf-8-sig').set_index('race_id')
R5 = BASE.copy()
R5['moisture'] = R5.rid.map(deep.moisture); R5['yhat'] = R5.rid.map(deep.yhat_prevday)
R5['gap14'] = gap14
train_mask = (R5.date <= '2025-12-31').values
saved = json.load(open(f'{V}/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'))
rec_map = {x['race_id']: bool(x['recommended']) for x in saved}
conf_map = {x['race_id']: x['confidence'] for x in saved}
R5['saved_rec'] = R5.rid.map(rec_map)
R5['saved_conf'] = R5.rid.map(conf_map)
print('saved recommended coverage', R5.saved_rec.notna().sum(), R5[R5.saved_rec.notna()].date.min(), R5[R5.saved_rec.notna()].date.max(),
      'recommended', int((R5.saved_rec == True).sum()))

def stats_block(D):
    n = len(D)
    if n == 0: return dict(races=0, hits=0, hit_rate_pct=np.nan, k0=0, k0_rate_pct=np.nan, roi_pct=np.nan)
    return dict(races=n, hits=int(D.hit.sum()), hit_rate_pct=D.hit.mean() * 100, k0=int((D.cat == '0頭絡み').sum()),
                k0_rate_pct=(D.cat == '0頭絡み').mean() * 100, roi_pct=D.pay.sum() / (n * STAKE) * 100)

p5_rows = []
close_defs = {f'接戦gap14<=train{int(q*100)}%({thr_q[q]:.3f}SD)': q for q in [0.25, 0.33, 0.50]}
moist_defs = [('公式水分', 'moisture', 2.5), ('公式水分', 'moisture', 3.0), ('前日帯yhat', 'yhat', 2.5), ('前日帯yhat', 'yhat', 3.0)]
for mname, mcol, mthr in moist_defs:
    for cname, q in close_defs.items():
        flag = (R5[mcol] >= mthr).values & (R5.gap14 <= thr_q[q]).values
        vid = f'{mname}>={mthr}%|{cname}'
        for pn, pm in periods(R5).items():
            pm = pm.values
            ex = stats_block(R5[pm & flag]); kp = stats_block(R5[pm & ~flag]); al = stats_block(R5[pm])
            row = dict(proposal='案5①全レース', variant=vid, period=pn, excluded_races=ex['races'], excluded_hits=ex['hits'],
                       excluded_hit_rate_pct=ex['hit_rate_pct'], excluded_k0=ex['k0'], excluded_k0_rate_pct=ex['k0_rate_pct'], excluded_roi_pct=ex['roi_pct'],
                       kept_races=kp['races'], kept_hits=kp['hits'], kept_hit_rate_pct=kp['hit_rate_pct'], kept_k0=kp['k0'], kept_k0_rate_pct=kp['k0_rate_pct'], kept_roi_pct=kp['roi_pct'],
                       all_races=al['races'], all_hits=al['hits'], all_hit_rate_pct=al['hit_rate_pct'], all_k0_rate_pct=al['k0_rate_pct'])
            for L in LAYERS:
                lm = pm & (R5.layer == L).values
                e2 = stats_block(R5[lm & flag])
                row[f'excluded_{L}_races'] = e2['races']; row[f'excluded_{L}_hits'] = e2['hits']; row[f'excluded_{L}_k0'] = e2['k0']
            p5_rows.append(row)
        # ② saved recommended subset
        sm = R5.saved_rec.notna().values
        rec = sm & (R5.saved_rec == True).values
        for action in ['推奨から除外', '信頼度を0.25以下に引下げ(推奨扱いは維持)']:
            rb = R5[rec]; ra = R5[rec & ~flag] if action == '推奨から除外' else rb
            exr = R5[rec & flag]
            b = stats_block(rb); a = stats_block(ra); e = stats_block(exr)
            p5_rows.append(dict(proposal='案5②保存推奨252R', variant=vid, period='saved_2026_1106_1221', action=action,
                                rec_before_n=b['races'], rec_before_hits=b['hits'], rec_before_hit_rate_pct=b['hit_rate_pct'], rec_before_k0=b['k0'], rec_before_k0_rate_pct=b['k0_rate_pct'], rec_before_roi_pct=b['roi_pct'],
                                rec_after_n=a['races'], rec_after_hits=a['hits'], rec_after_hit_rate_pct=a['hit_rate_pct'], rec_after_k0=a['k0'], rec_after_k0_rate_pct=a['k0_rate_pct'], rec_after_roi_pct=a['roi_pct'],
                                rec_excluded_n=e['races'], rec_excluded_hits=e['hits'], rec_excluded_k0=e['k0'],
                                saved_subset_races=int(sm.sum()), saved_subset_hits=int(R5.hit[sm].sum())))
P5 = pd.DataFrame(p5_rows)
# train selection for 案5: among ① variants, choose by train: excluded set's hit rate lowest (除外対象が外れやすいほど良い), tie -> excluded k0 rate higher, then more excluded races.
tsel = P5[(P5.proposal == '案5①全レース') & (P5.period == 'train_2023_2025')].copy()
tsel = tsel[tsel.excluded_races >= 30]
tsel = tsel.sort_values(['excluded_hit_rate_pct', 'excluded_k0_rate_pct', 'excluded_races'], ascending=[True, False, False])
best5 = tsel.variant.iloc[0] if len(tsel) else None
print('best5', best5)

# ---------- combinations ----------
# parse frozen variants
def p1_apply(s_list, scope_layers, bonus):
    out = []
    for rc, s in zip(races, s_list):
        if rc['layer'] in scope_layers and rc['prev_bad'].any():
            out.append(s + np.where(rc['prev_bad'] & ~rc['mem'], bonus * rc['sd'], 0.0))
        else:
            out.append(s)
    return out

# dynamic sets for frozen 案3 / 案4
from collections import defaultdict
dates = sorted(set(rc['date'] for rc in races))
def build_daily(filter_layer=None, inbox=True):
    daily = {}
    for rc, b in zip(races, BOX_base):
        if filter_layer and rc['layer'] != filter_layer: continue
        bs = set(b)
        for k in range(len(rc['u'])):
            if (k in bs) != inbox: continue
            fin = rc['finish'][k]
            daily.setdefault(rc['date'], []).append((rc['jockey'][k], int(np.isfinite(fin) and fin <= 3)))
    return daily
def expanding(daily):
    n = defaultdict(int); t = defaultdict(int); N_ = 0; T_ = 0; out = {}
    for dt_ in dates:
        out[dt_] = (dict(n), dict(t), N_, T_)
        for j, t3 in daily.get(dt_, []):
            n[j] += 1; t[j] += t3; N_ += 1; T_ += t3
    return out
EXP_OUT = expanding(build_daily(None, False)); EXP_IN3 = expanding(build_daily('≤3歳', True))

def parse_scope(v):
    for sc, laps in [('≤3歳+≥4歳平場', {'≤3歳', '≥4歳平場'}), ('≤3歳のみ', {'≤3歳'}), ('≥4歳平場のみ', {'≥4歳平場'}), ('3層共通', set(LAYERS))]:
        if sc in v: return laps
    raise ValueError(v)

import re
def frozen_components():
    comp = {}
    v = best['案1']; comp['案1'] = dict(kind='p1', laps=parse_scope(v), bonus=float(re.search(r'\+(\d\.\d+)SD', v).group(1)))
    v = best['案2']; q = float(G[(G.proposal == '案2') & (G.variant == v)].param1.iloc[0]); cond = v.split('|')[-1]
    comp['案2'] = dict(kind='p2', laps=parse_scope(v), q=q, cond=cond)
    v = best['案3']
    bonus = float(re.search(r'\+(\d\.\d+)SD', v).group(1))
    if v.startswith('動的'):
        minn = int(re.search(r'min(\d+)', v).group(1)); K = int(re.search(r'上位(\d)', v).group(1))
        dyn = {}
        for dt_ in dates:
            n, t, N_, T_ = EXP_OUT[dt_]; overall = T_ / N_ if N_ else 0
            elig = sorted([(t[j] / n[j], n[j], j) for j in n if n[j] >= minn and t[j] / n[j] > overall], key=lambda x: (-x[0], -x[1], x[2]))
            dyn[dt_] = set(j for _, _, j in elig[:K])
        comp['案3'] = dict(kind='bonus_j', laps=parse_scope(v), bonus=bonus, dyn=dyn)
    else:
        comp['案3'] = dict(kind='bonus_j', laps=parse_scope(v), bonus=bonus, dyn={dt_: TOPJ for dt_ in dates})
    v = best['案4']
    minn = int(re.search(r'min(\d+)', v).group(1)); pen = -float(re.search(r'-(\d\.\d+)SD', v).group(1))
    mode_val = v.split('|')[1]
    dyn = {}
    for dt_ in dates:
        n, t, N_, T_ = EXP_IN3[dt_]; overall = T_ / N_ if N_ else 0
        lim = overall - float(mode_val[2:]) if mode_val.startswith('相対') else float(mode_val[2:])
        dyn[dt_] = set(j for j in n if n[j] >= minn and t[j] / n[j] <= lim)
    comp['案4'] = dict(kind='p4', pen=pen, dyn=dyn)
    return comp
COMP = frozen_components()

def apply_combo(keys):
    # base scores: 案4 replaces fixed penalty if included, else current production baseline scores
    if '案4' in keys:
        c = COMP['案4']; S = []
        for rc, s0 in zip(races, S_pre):
            if rc['layer'] == '≤3歳':
                js = c['dyn'][rc['date']]
                m = np.array([j in js for j in rc['jockey']]) & ~rc['mem']
                S.append(s0 - np.where(m, c['pen'] * rc['sd'], 0.0))
            else:
                S.append(s0)
    else:
        S = list(S_base)
    if '案1' in keys:
        c = COMP['案1']; S = p1_apply(S, c['laps'], c['bonus'])
    if '案3' in keys:
        c = COMP['案3']; S2 = []
        for rc, s in zip(races, S):
            js = c['dyn'][rc['date']]
            if rc['layer'] in c['laps'] and js:
                m = np.array([j in js for j in rc['jockey']]) & ~rc['mem']
                S2.append(s + np.where(m, c['bonus'] * rc['sd'], 0.0))
            else:
                S2.append(s)
        S = S2
    boxes = [box_idx(rc, s) for rc, s in zip(races, S)]
    if '案2' in keys:
        c = COMP['案2']; nb_ = []
        for i, (rc, s, b) in enumerate(zip(races, S, boxes)):
            nb = b
            g = (s[order_by_score(rc, s)[0]] - s[order_by_score(rc, s)[3]]) / rc['sd'] if len(s) > 3 and rc['sd'] > 0 else np.inf
            if rc['layer'] in c['laps'] and g <= thr_q[c['q']]:
                sw, third, fourth = swap_third(rc, s, b)
                if fourth is not None:
                    t = bool(rc['topj'][fourth]); pb = bool(rc['prev_bad'][fourth])
                    ok = {'4位が上位3騎手': t, '4位が前走大敗': pb, '4位が上位3騎手or前走大敗': t or pb, '4位が上位3騎手and前走大敗': t and pb}[c['cond']]
                    if ok: nb = sw
            nb_.append(nb)
        boxes = nb_
    return boxes

combo_rows = []; combo_eval = {}; gain_rows = []
props = ['案1', '案2', '案3', '案4']
for k in range(1, 5):
    for comb in itertools.combinations(props, k):
        boxes = apply_combo(list(comb))
        # sanity: single proposal reproduces stage1
        if k == 1:
            ref = variant_boxes[(comb[0], best[comb[0]])]
            assert all(tuple(a) == tuple(b) for a, b in zip(boxes, ref)), comb
        D = eval_boxes(boxes); Sm = summarize(D)
        name = '+'.join(comb)
        combo_eval[name] = D
        for (pn, L), r in Sm.items():
            combo_rows.append(dict(proposal='組合せ' if k > 1 else '凍結単独', variant=name, period=pn, layer=L, **r))
C = pd.DataFrame(combo_rows)

# gained/lost lists for frozen singles and combos on test
for name, D in combo_eval.items():
    m = (D.date >= '2026-01-01')
    for kind, mm in [('獲得', (D.hit == 1) & (BASE.hit == 0)), ('喪失', (D.hit == 0) & (BASE.hit == 1))]:
        for i in np.where((m & mm).values)[0]:
            gain_rows.append(dict(variant=name, period='test_2026', kind=kind, race_id=D.rid[i], date=D.date[i], layer=D.layer[i],
                                  base_box=BASE.box[i], new_box=D.box[i], base_cat=BASE.cat[i], new_cat=D.cat[i], new_pay=int(D.pay[i]), base_pay=int(BASE.pay[i])))
    m2 = (D.date <= '2025-12-31')
    for kind, mm in [('獲得', (D.hit == 1) & (BASE.hit == 0)), ('喪失', (D.hit == 0) & (BASE.hit == 1))]:
        for i in np.where((m2 & mm).values)[0]:
            gain_rows.append(dict(variant=name, period='train_2023_2025', kind=kind, race_id=D.rid[i], date=D.date[i], layer=D.layer[i],
                                  base_box=BASE.box[i], new_box=D.box[i], base_cat=BASE.cat[i], new_cat=D.cat[i], new_pay=int(D.pay[i]), base_pay=int(BASE.pay[i])))
GL = pd.DataFrame(gain_rows)

# non-frozen grid variants that beat test by >=1 (reference only, not selected)
ref = G[(G.layer == '3層合計') & (G.period == 'test_2026') & (G.hits >= 141)][['proposal', 'variant', 'hits', 'diff_hits']]
ref = ref.merge(G[(G.layer == '3層合計') & (G.period == 'train_2023_2025')][['proposal', 'variant', 'hits']].rename(columns={'hits': 'train_hits'}), on=['proposal', 'variant'])

pickle.dump(dict(P5=P5, best5=best5, C=C, GL=GL, ref=ref, R5=R5, combo_eval=combo_eval, COMP={k: {kk: vv for kk, vv in v.items() if kk != 'dyn'} for k, v in COMP.items()}), open(f'{OUT}/_stage2.pkl', 'wb'))
print(C[(C.layer == '3層合計')].pivot_table(index='variant', columns='period', values='hits').to_string())
print(P5[P5.proposal == '案5①全レース'][['variant', 'period', 'excluded_races', 'excluded_hits', 'excluded_hit_rate_pct', 'excluded_k0_rate_pct', 'kept_hit_rate_pct', 'kept_k0_rate_pct']].to_string())
print(P5[P5.proposal == '案5②保存推奨252R'].drop(columns=['proposal']).to_string())
print(ref.to_string())
