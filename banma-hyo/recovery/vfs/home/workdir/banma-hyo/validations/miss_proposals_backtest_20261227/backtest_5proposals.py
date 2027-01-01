#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全外しレース改善案5本の時系列バックテスト（読み取り専用入力）。
- 入力: jockey_penalty_prod_20261227/replay_horse_scores.csv（本番再現の馬別スコア）, 騎手分析データセット（前走・層）, 全外し深掘りレース表（水分）, 保存予測（推奨フラグ）
- ベースライン: 減点前の本番再現スコアに ≤3歳 限定 -0.05×レース内SD（中山直樹・松本秀克・村上章、メムロボブサップ免除）を適用した現行本番。
- 動的騎手指標は当該レース日より前の開催日のみ（expanding window）。オッズ・人気・当日結果は特徴量・ゲートに使わない。
- 出力: このスクリプトと同じフォルダのみ。
"""
import json, glob, hashlib, itertools, os
import numpy as np, pandas as pd

OUT = '/home/workdir/banma-hyo/validations/miss_proposals_backtest_20261227'
V = '/home/workdir/banma-hyo/validations'
REPLAY = f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv'
RIDES = f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv'
DEEP = f'{V}/miss_deep_dive_2023_2026/race_level_miss_deep_dive.csv'
SAVED = f'{V}/jockey_penalty_prod_20261227/saved_box_scores_20261108_1221.json'
KITR = '/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv'
REPO = f'{V}/jockey_penalty_prod_20261227/repo'
PROT = [f'{REPO}/frontend/src/data/learned_model.json', f'{REPO}/frontend/src/data/learned_model_y_signals_p9.json', f'{REPO}/frontend/src/data/learned_model_rain.json']
MLOG = f'{V}/jockey_penalty_prod_20261227/ghp/moisture_prediction_log.json'
INPUTS = [REPLAY, RIDES, DEEP, SAVED, KITR]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
before = {p: sha(p) for p in PROT + [MLOG] + INPUTS}

LOWJ = {'中山直樹', '松本秀克', '村上章'}
TOPJ = {'鈴木恵介', '阿部優哉', '今井千尋'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
STAKE = 600

# ---------------- data ----------------
d = pd.read_csv(REPLAY, encoding='utf-8-sig')
rides = pd.read_csv(RIDES, encoding='utf-8-sig')
rides = rides[(rides.date >= '2023-01-02') & (rides.date <= '2026-12-21')].copy()
rides['umaban'] = rides.umaban.astype(int)
rides = rides.sort_values(['date', 'race_no', 'umaban']).reset_index(drop=True)
rides['prev_finish'] = np.nan; rides['prev_date'] = None
for h, g in rides.groupby('horse', sort=False):
    idx = g.index.to_numpy()
    for a, b in zip(idx[:-1], idx[1:]):
        rides.at[b, 'prev_finish'] = rides.at[a, 'finish']; rides.at[b, 'prev_date'] = rides.at[a, 'date']
rides['has_prev'] = rides.prev_date.notna()
rides['prev_bad'] = (rides.prev_finish >= 6) | (rides.has_prev & rides.prev_finish.isna())
lay_ds = rides.groupby('race_id').layer.first().to_dict()
rk = rides.set_index(['race_id', 'umaban'])
d['layer_report'] = d.race_id.map(lay_ds)
d['jockey'] = d.jockey.fillna('')
d['prev_bad'] = [bool(rk.loc[(a, b), 'prev_bad']) if (a, b) in rk.index else False for a, b in zip(d.race_id, d.umaban)]

_C = {n: list(itertools.combinations(range(n), 3)) for n in range(3, 17)}
_P = list(itertools.permutations(range(3)))
def plbox(u, must=None):
    u = np.asarray(u, float); p = np.exp(u - u.max()); p /= p.sum()
    best = None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t = 0.0
        for a, b, cc in _P:
            i, j, k = c[a], c[b], c[cc]
            t += p[i] * p[j] / max(1 - p[i], 1e-12) * p[k] / max(1 - p[i] - p[j], 1e-12)
        if best is None or t > best[0]: best = (t, c)
    return best[1]

races = []
for rid, g in d.groupby('race_id', sort=True):
    g = g.sort_values('umaban')
    pays = [(frozenset(c), y) for c, y in json.loads(g.pays.iloc[0])]
    races.append(dict(rid=rid, date=g.date.iloc[0], layer=g.layer_report.iloc[0], method=g.method.iloc[0],
                      u=g.umaban.values.astype(int), s0=g.score.values.astype(float), mem=(g.mem.values == 1),
                      jockey=g.jockey.values, prev_bad=g.prev_bad.values.astype(bool), finish=g.finish.values.astype(float),
                      pays=pays, saved_box=(json.loads(g.saved_box.iloc[0]) if isinstance(g.saved_box.iloc[0], str) else None)))
N = len(races)
assert N == 6979, N
for rc in races:
    rc['sd'] = float(np.std(rc['s0']))
    rc['lowj'] = np.array([j in LOWJ for j in rc['jockey']]) & ~rc['mem']
    rc['topj'] = np.array([j in TOPJ for j in rc['jockey']])
    rc['mi'] = int(np.where(rc['mem'])[0][0]) if rc['mem'].any() else None
    rc['paysets'] = [c for c, y in rc['pays']]
    rc['top3set'] = frozenset().union(*rc['paysets']) if rc['paysets'] else frozenset()
    rc['deadheat'] = len(rc['paysets']) > 1

def box_idx(rc, s):
    if rc['method'] == 'age4_pl':
        return tuple(sorted(plbox(s, rc['mi'])))
    order = sorted(range(len(rc['u'])), key=lambda k: (-s[k], rc['u'][k]))
    if rc['mi'] is not None:
        order = [rc['mi']] + [k for k in order if k != rc['mi']]
    return tuple(sorted(order[:3]))

def outcome(rc, bidx):
    b = frozenset(int(rc['u'][k]) for k in bidx)
    hp = [y for c, y in rc['pays'] if c == b]
    hit = 1 if hp else 0
    k = len(b & rc['top3set'])
    if hit: cat = '的中'
    elif rc['deadheat']: cat = '同着例外'
    else: cat = f'{k}頭絡み'
    return b, hit, sum(hp), cat

def eval_boxes(boxes):
    rows = []
    for rc, bidx in zip(races, boxes):
        b, hit, pay, cat = outcome(rc, bidx)
        rows.append((rc['rid'], rc['date'], rc['layer'], '-'.join(map(str, sorted(b))), hit, pay, cat))
    return pd.DataFrame(rows, columns=['rid', 'date', 'layer', 'box', 'hit', 'pay', 'cat'])

# scores
S_pre = [rc['s0'] for rc in races]
S_base = [rc['s0'] - np.where(rc['lowj'], 0.05 * rc['sd'], 0.0) if rc['layer'] == '≤3歳' else rc['s0'] for rc in races]
BOX_pre = [box_idx(rc, s) for rc, s in zip(races, S_pre)]
BOX_base = [box_idx(rc, s) for rc, s in zip(races, S_base)]
PRE = eval_boxes(BOX_pre); BASE = eval_boxes(BOX_base)

def periods(D):
    return {'train_2023_2025': D.date <= '2025-12-31', 'test_2026': D.date >= '2026-01-01',
            'test_2026_11_12': D.date >= '2026-11-01', 'all': D.date >= '2023'}

def summarize(D, B=BASE):
    """D: evaluated variant, B: baseline. returns dict of metrics per period/layer."""
    out = {}
    D = D.copy(); D['bhit'] = B.hit.values; D['bpay'] = B.pay.values; D['bcat'] = B.cat.values; D['bbox'] = B.box.values
    for pn, pm in periods(D).items():
        for L in ['3層合計'] + LAYERS:
            m = pm if L == '3層合計' else (pm & (D.layer == L))
            n = int(m.sum())
            if n == 0: continue
            r = dict(races=n, hits=int(D.hit[m].sum()), base_hits=int(D.bhit[m].sum()))
            r['diff_hits'] = r['hits'] - r['base_hits']
            r['hit_rate_pct'] = r['hits'] / n * 100
            for c in ['0頭絡み', '1頭絡み', '2頭絡み', '的中', '同着例外']:
                r[f'n_{c}'] = int((D.cat[m] == c).sum()); r[f'base_n_{c}'] = int((D.bcat[m] == c).sum())
            r['roi_pct'] = D.pay[m].sum() / (n * STAKE) * 100; r['base_roi_pct'] = D.bpay[m].sum() / (n * STAKE) * 100
            r['boxes_changed'] = int((D.box[m] != D.bbox[m]).sum())
            r['gained'] = int(((D.hit == 1) & (D.bhit == 0) & m).sum()); r['lost'] = int(((D.hit == 0) & (D.bhit == 1) & m).sum())
            out[(pn, L)] = r
    return out

chk = dict(pre_all=int(PRE.hit.sum()), pre_train=int(PRE.hit[PRE.date <= '2025-12-31'].sum()), pre_test=int(PRE.hit[PRE.date >= '2026-01-01'].sum()),
           base_all=int(BASE.hit.sum()), base_train=int(BASE.hit[BASE.date <= '2025-12-31'].sum()), base_test=int(BASE.hit[BASE.date >= '2026-01-01'].sum()),
           base_1112=int(BASE.hit[BASE.date >= '2026-11-01'].sum()), base_layers=BASE.groupby('layer').hit.sum().to_dict(),
           base_cats=BASE.cat.value_counts().to_dict(), pre_cats=PRE.cat.value_counts().to_dict())
mm = sum(1 for rc, b in zip(races, BOX_base) if rc['saved_box'] is not None and set(rc['saved_box']) != set(int(rc['u'][k]) for k in b))
chk['saved_box_mismatch_vs_baseline'] = mm
chk['saved_box_checked'] = sum(1 for rc in races if rc['saved_box'] is not None)
print(json.dumps(chk, ensure_ascii=False, default=str))
assert (chk['pre_all'], chk['pre_train'], chk['pre_test']) == (462, 323, 139), chk
assert (chk['base_all'], chk['base_train'], chk['base_test']) == (463, 323, 140), chk

# ---------------- helpers for variants ----------------
def order_by_score(rc, s):
    order = sorted(range(len(rc['u'])), key=lambda k: (-s[k], rc['u'][k]))
    if rc['mi'] is not None and rc['method'] != 'age4_pl':
        order = [rc['mi']] + [k for k in order if k != rc['mi']]
    return order

gap14 = []
for rc, s, b in zip(races, S_base, BOX_base):
    o = order_by_score(rc, s)
    gap14.append((s[o[0]] - s[o[3]]) / rc['sd'] if len(o) > 3 and rc['sd'] > 0 else np.inf)
gap14 = np.array(gap14)
train_mask = np.array([rc['date'] <= '2025-12-31' for rc in races])

def swap_third(rc, s, b):
    """BOX内で最もスコアの低い馬（3頭目）を、BOX外で最もスコアの高い馬（4番手）と入れ替える。メムロは外さない。"""
    ins = list(b); outs = [k for k in range(len(s)) if k not in ins]
    if not outs: return b, None, None
    cand_in = [k for k in ins if k != rc['mi']]
    third = min(cand_in, key=lambda k: (s[k], -rc['u'][k]))
    fourth = max(outs, key=lambda k: (s[k], -rc['u'][k]))
    nb = tuple(sorted([k for k in ins if k != third] + [fourth]))
    return nb, third, fourth

grid_rows = []
variant_boxes = {}   # (proposal, variant_id) -> boxes
variant_eval = {}

def register(prop, vid, params, boxes):
    D = eval_boxes(boxes)
    S = summarize(D)
    variant_boxes[(prop, vid)] = boxes; variant_eval[(prop, vid)] = (D, S)
    for (pn, L), r in S.items():
        grid_rows.append(dict(proposal=prop, variant=vid, **params, period=pn, layer=L, **r))
    return S

def select(prop, vids):
    """train 3層合計の的中数最大 → 0頭絡み削減数最大 → 参考ROI最大"""
    best = None
    for vid in vids:
        r = variant_eval[(prop, vid)][1][('train_2023_2025', '3層合計')]
        key = (r['hits'], r['base_n_0頭絡み'] - r['n_0頭絡み'], r['roi_pct'])
        if best is None or key > best[0]: best = (key, vid)
    return best[1]

# ---------------- 案1 前走大敗馬の巻き返し補正 ----------------
P1 = []
for scope, laps in [('≤3歳のみ', {'≤3歳'}), ('≥4歳平場のみ', {'≥4歳平場'}), ('3層共通', set(LAYERS))]:
    for bonus in [0.03, 0.05, 0.08, 0.10, 0.15]:
        boxes = []
        for rc, s, b in zip(races, S_base, BOX_base):
            if rc['layer'] in laps and rc['prev_bad'].any():
                s2 = s + np.where(rc['prev_bad'] & ~rc['mem'], bonus * rc['sd'], 0.0)
                boxes.append(box_idx(rc, s2))
            else:
                boxes.append(b)
        vid = f'{scope}|+{bonus:.2f}SD'
        register('案1', vid, dict(scope=scope, param1=bonus, param2=np.nan, condition='前走6着以下or完走せずに加点'), boxes)
        P1.append(vid)

# ---------------- 案2 接戦レースでの3頭目差し替え ----------------
QS = [0.10, 0.20, 0.25, 0.33, 0.50]
thr_q = {q: float(np.quantile(gap14[train_mask & np.isfinite(gap14)], q)) for q in QS}
P2 = []
for scope, laps in [('≤3歳のみ', {'≤3歳'}), ('≥4歳平場のみ', {'≥4歳平場'}), ('≤3歳+≥4歳平場', {'≤3歳', '≥4歳平場'})]:
    for q in QS:
        for cond in ['4位が上位3騎手', '4位が前走大敗', '4位が上位3騎手or前走大敗', '4位が上位3騎手and前走大敗']:
            boxes = []
            for i, (rc, s, b) in enumerate(zip(races, S_base, BOX_base)):
                nb = b
                if rc['layer'] in laps and gap14[i] <= thr_q[q]:
                    sw, third, fourth = swap_third(rc, s, b)
                    if fourth is not None:
                        t = bool(rc['topj'][fourth]); pb = bool(rc['prev_bad'][fourth])
                        ok = {'4位が上位3騎手': t, '4位が前走大敗': pb, '4位が上位3騎手or前走大敗': t or pb, '4位が上位3騎手and前走大敗': t and pb}[cond]
                        if ok: nb = sw
                boxes.append(nb)
            vid = f'{scope}|gap14<=train{int(q*100)}%({thr_q[q]:.3f}SD)|{cond}'
            register('案2', vid, dict(scope=scope, param1=q, param2=thr_q[q], condition=cond), boxes)
            P2.append(vid)

# ---------------- expanding-window jockey stats (dates strictly before) ----------------
dates = sorted(set(rc['date'] for rc in races))
# per race horse-level records on baseline boxes
def build_daily(filter_layer=None, inbox=True):
    daily = {}
    for rc, b in zip(races, BOX_base):
        if filter_layer and rc['layer'] != filter_layer: continue
        bs = set(b)
        for k in range(len(rc['u'])):
            inb = k in bs
            if inb != inbox: continue
            fin = rc['finish'][k]
            t3 = int(np.isfinite(fin) and fin <= 3)
            daily.setdefault(rc['date'], []).append((rc['jockey'][k], t3))
    return daily

def expanding(daily):
    """returns dict date -> (per-jockey n, per-jockey top3, total n, total top3) using dates < date"""
    from collections import defaultdict
    n = defaultdict(int); t = defaultdict(int); N_ = 0; T_ = 0
    out = {}
    for dt_ in dates:
        out[dt_] = (dict(n), dict(t), N_, T_)
        for j, t3 in daily.get(dt_, []):
            n[j] += 1; t[j] += t3; N_ += 1; T_ += t3
    return out

EXP_OUT = expanding(build_daily(None, inbox=False))
EXP_IN3 = expanding(build_daily('≤3歳', inbox=True))

# ---------------- 案3 上位騎手のBOX外補正 ----------------
P3 = []
topj_log = []
for minn in [30, 50, 100]:
    for K in [3, 5]:
        dyn = {}
        for dt_ in dates:
            n, t, N_, T_ = EXP_OUT[dt_]
            overall = T_ / N_ if N_ else 0
            elig = [(t[j] / n[j], n[j], j) for j in n if n[j] >= minn and t[j] / n[j] > overall]
            elig.sort(key=lambda x: (-x[0], -x[1], x[2]))
            dyn[dt_] = set(j for _, _, j in elig[:K])
            topj_log.append(dict(kind=f'dynamic_min{minn}_top{K}', date=dt_, jockeys='・'.join(sorted(dyn[dt_]))))
        for scope, laps in [('≥4歳平場のみ', {'≥4歳平場'}), ('≤3歳のみ', {'≤3歳'}), ('3層共通', set(LAYERS))]:
            for bonus in [0.03, 0.05, 0.10, 0.15]:
                boxes = []
                for rc, s, b in zip(races, S_base, BOX_base):
                    js = dyn[rc['date']]
                    if rc['layer'] in laps and js:
                        m = np.array([j in js for j in rc['jockey']]) & ~rc['mem']
                        boxes.append(box_idx(rc, s + np.where(m, bonus * rc['sd'], 0.0)) if m.any() else b)
                    else:
                        boxes.append(b)
                vid = f'動的min{minn}上位{K}|{scope}|+{bonus:.2f}SD'
                register('案3', vid, dict(scope=scope, param1=bonus, param2=minn, condition=f'動的BOX外3着内率上位{K}'), boxes)
                P3.append(vid)
for scope, laps in [('≥4歳平場のみ', {'≥4歳平場'}), ('≤3歳のみ', {'≤3歳'}), ('3層共通', set(LAYERS))]:
    for bonus in [0.03, 0.05, 0.10, 0.15]:
        boxes = []
        for rc, s, b in zip(races, S_base, BOX_base):
            if rc['layer'] in laps and rc['topj'].any():
                boxes.append(box_idx(rc, s + np.where(rc['topj'] & ~rc['mem'], bonus * rc['sd'], 0.0)))
            else:
                boxes.append(b)
        vid = f'固定3騎手(鈴木恵介・阿部優哉・今井千尋)|{scope}|+{bonus:.2f}SD'
        register('案3', vid, dict(scope=scope, param1=bonus, param2=np.nan, condition='固定上位3騎手'), boxes)
        P3.append(vid)

# ---------------- 案4 ≤3歳 低3着内率騎手の動的減点（固定3騎手減点を置き換え） ----------------
P4 = []
lowj_log = []
for minn in [20, 30, 50]:
    for mode, val in [('相対', 0.03), ('相対', 0.05), ('相対', 0.08), ('絶対', 0.40), ('絶対', 0.42), ('絶対', 0.45)]:
        dyn = {}
        for dt_ in dates:
            n, t, N_, T_ = EXP_IN3[dt_]
            overall = T_ / N_ if N_ else 0
            lim = overall - val if mode == '相対' else val
            dyn[dt_] = set(j for j in n if n[j] >= minn and t[j] / n[j] <= lim)
            lowj_log.append(dict(kind=f'min{minn}_{mode}{val}', date=dt_, overall=overall, jockeys='・'.join(sorted(dyn[dt_]))))
        for pen in [0.05, 0.10, 0.15, 0.20]:
            boxes = []
            for rc, s0 in zip(races, S_pre):
                if rc['layer'] == '≤3歳':
                    js = dyn[rc['date']]
                    m = np.array([j in js for j in rc['jockey']]) & ~rc['mem']
                    boxes.append(box_idx(rc, s0 - np.where(m, pen * rc['sd'], 0.0)) if m.any() else box_idx(rc, s0))
                else:
                    boxes.append(BOX_base[races.index(rc)] if False else None)
            boxes = [b if b is not None else BOX_base[i] for i, b in enumerate(boxes)]
            vid = f'動的min{minn}|{mode}{val}|-{pen:.2f}SD'
            register('案4', vid, dict(scope='≤3歳のみ', param1=-pen, param2=minn, condition=f'{mode}閾値{val}'), boxes)
            P4.append(vid)
# reference: fixed 3 jockeys with other magnitudes, and no penalty
for pen in [0.0, 0.05, 0.10, 0.15, 0.20]:
    boxes = []
    for rc, s0, b in zip(races, S_pre, BOX_base):
        if rc['layer'] == '≤3歳' and pen != 0.05:
            boxes.append(box_idx(rc, s0 - np.where(rc['lowj'], pen * rc['sd'], 0.0)))
        else:
            boxes.append(b)
    vid = f'固定3騎手(現行)|-{pen:.2f}SD' + ('|現行本番' if pen == 0.05 else '')
    register('案4参考', vid, dict(scope='≤3歳のみ', param1=-pen, param2=np.nan, condition='固定3騎手'), boxes)

best = {p: select(p, v) for p, v in [('案1', P1), ('案2', P2), ('案3', P3), ('案4', P4)]}
print('best', json.dumps(best, ensure_ascii=False))

import pickle
pickle.dump(dict(races_meta=[(rc['rid'], rc['date'], rc['layer']) for rc in races], gap14=gap14, thr_q=thr_q, best=best,
                 variant_eval={k: v[0] for k, v in variant_eval.items()}, BASE=BASE, PRE=PRE, chk=chk,
                 grid_rows=grid_rows, topj_log=topj_log, lowj_log=lowj_log), open(f'{OUT}/_stage1.pkl', 'wb'))
# save boxes for combos
pickle.dump(dict(variant_boxes=variant_boxes, BOX_base=BOX_base, BOX_pre=BOX_pre), open(f'{OUT}/_stage1_boxes.pkl', 'wb'))
json.dump(before, open(f'{OUT}/_integrity_before.json', 'w'), indent=1)
print('stage1 done')
