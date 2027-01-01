#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""4フィルタ単独＆全組み合わせ 時系列検証（読み取り専用入力。出力はこのフォルダのみ）。

ベースライン・前走着順・BOX計算（≥4歳平場 PL / それ以外 スコア上位3頭、メムロボブサップ固定）は
prev_finish_exclude_filter_20261227/backtest_prev_exclude.py（T-138, 本番 6c468e3 再現）と同一ロジック。

F1: 前走5着以下（または前走完走せず）除外
F2: 前走単勝オッズ 10.0倍以上除外（前走オッズ欠損・データ内に前走なし は除外しない）
    F1/F2 併用時は除外条件の和集合。残り3頭未満は除外馬からスコア順補充（主定義）／見送り（参考）。
F3: 年齢層の切り出し（≤3歳のみ / ≥4歳平場のみ）  ※買い目は変えない
F4: 公式含水率の切り出し（>3.0% のみ / <=3.0% のみ） ※買い目は変えない
前走は同じ馬の当該レース日より前（strict <）の直近出走。
"""
import json, itertools, hashlib, os, subprocess, re, glob, collections
import numpy as np, pandas as pd

OUT = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
REPLAY = f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv'
RIDES = f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv'
DEEP = f'{V}/miss_deep_dive_2023_2026/race_level_miss_deep_dive.csv'
ODDS = f'{OUT}/horse_odds_popularity.csv'
T138 = f'{V}/prev_finish_exclude_filter_20261227/sensitivity_results.csv'
REPO = f'{V}/jockey_penalty_prod_20261227/repo'
REPO_P1 = f'{V}/proposal1_prod_20261227/repo'
PROT = [f'{REPO}/frontend/src/data/learned_model.json', f'{REPO}/frontend/src/data/learned_model_y_signals_p9.json', f'{REPO}/frontend/src/data/learned_model_rain.json']
PROT_P1 = [f'{REPO_P1}/frontend/src/data/learned_model.json', f'{REPO_P1}/frontend/src/data/learned_model_y_signals_p9.json', f'{REPO_P1}/frontend/src/data/learned_model_rain.json']
MLOG = f'{V}/jockey_penalty_prod_20261227/ghp/moisture_prediction_log.json'
INPUTS = [REPLAY, RIDES, DEEP, ODDS, T138, f'{V}/miss_proposals_backtest_20261227/backtest_5proposals.py', f'{V}/prev_finish_exclude_filter_20261227/backtest_prev_exclude.py']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
def gitrev(repo):
    return {k: subprocess.run(['git', '-C', repo, 'rev-parse', k], capture_output=True, text=True).stdout.strip() for k in ['HEAD', 'origin/main']}
WATCH = [p for p in PROT + PROT_P1 + [MLOG] + INPUTS if os.path.exists(p)]
before = {p: sha(p) for p in WATCH}
git_before = {'penalty_repo(6c468e3)': gitrev(REPO), 'proposal1_repo(204e96e)': gitrev(REPO_P1)}

LOWJ = {'中山直樹', '松本秀克', '村上章'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
STAKE = 600

# ======================= 1. オッズ・人気の整形 =======================
M = pd.read_csv(ODDS, encoding='utf-8-sig')
n_rows = len(M)
bad = M['pop'] > 16   # スポーツナビ解析ずれ: 人気欄に馬体重(800〜1170)が入っている
n_bad = int(bad.sum())
pages = collections.defaultdict(list)
for f in glob.glob('/workspace/**/*.htm*', recursive=True):
    s = open(f, encoding='utf-8', errors='replace').read()
    if '競走成績' not in s: continue
    txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s))
    m2 = re.search(r'2026年(\d{1,2})月(\d{1,2})日.{0,40}?第(\d+)競走', txt)
    if not m2: continue
    dd = f"2026-{int(m2.group(1)):02d}-{int(m2.group(2)):02d}"
    if '2026-11-15' <= dd <= '2026-12-14':
        pages[(dd, int(m2.group(3)))].append(txt)
M['odds_fixed'] = 0
fix_log = []
for i, b in M[bad].iterrows():
    cands = set()
    for txt in pages.get((b.date, int(b.race_no)), []):
        seg = txt[txt.find('競走成績'):]
        j = seg.find('払戻金')
        if j > 0: seg = seg[:j]
        for mm in re.finditer(re.escape(b.horse) + r' ばんえい (.{0,160})', seg):
            w = re.search(r'(\d{3,4}) \(([-+]?\d+|\*\*|---|--)\) (\S+) (.*)', mm.group(1))
            if not w: continue
            after = w.group(4).split()
            if len(after) >= 2 and after[0].isdigit() and re.fullmatch(r'\d+\.\d', after[1]):
                cands.add((int(after[0]), float(after[1])))
    if len(cands) == 1:
        p_, o_ = cands.pop()
        M.at[i, 'pop'] = p_; M.at[i, 'odds'] = o_; M.at[i, 'odds_fixed'] = 1
        fix_log.append(dict(date=b.date, race_no=int(b.race_no), umaban=int(b.umaban), horse=b.horse, pop=p_, odds=o_))
    else:
        M.at[i, 'pop'] = np.nan
        fix_log.append(dict(date=b.date, race_no=int(b.race_no), umaban=int(b.umaban), horse=b.horse, pop=None, odds=None, cands=str(cands)))
n_fixed = int(M.odds_fixed.sum())
M.loc[M['pop'] > 16, 'pop'] = np.nan
odds_info = dict(rows=n_rows, sportsnavi_misparsed=n_bad, sportsnavi_fixed=n_fixed,
                 odds_known=int(M.odds.notna().sum()), pop_known=int(M['pop'].notna().sum()),
                 odds_missing_by_date={k: int(v) for k, v in M[M.odds.isna()].groupby('date').size().items()})
print('odds info', json.dumps(odds_info, ensure_ascii=False))

# ======================= 2. 前走（strict < race_date） =======================
rides = pd.read_csv(RIDES, encoding='utf-8-sig')
rides = rides[(rides.date >= '2023-01-02') & (rides.date <= '2026-12-21')].copy()
rides['umaban'] = rides.umaban.astype(int)
rides = rides.sort_values(['date', 'race_no', 'umaban']).reset_index(drop=True)
assert rides.duplicated(['horse', 'date']).sum() == 0
rides = rides.merge(M[['date', 'race_no', 'umaban', 'odds', 'pop']], on=['date', 'race_no', 'umaban'], how='left')
for c in ['prev_finish', 'prev_odds', 'prev_pop']:
    rides[c] = np.nan
rides['prev_date'] = None; rides['prev_status'] = None
for h, g in rides.groupby('horse', sort=False):
    idx = g.index.to_numpy()
    for a, b in zip(idx[:-1], idx[1:]):
        assert rides.at[a, 'date'] < rides.at[b, 'date']
        rides.at[b, 'prev_finish'] = rides.at[a, 'finish']; rides.at[b, 'prev_date'] = rides.at[a, 'date']
        rides.at[b, 'prev_status'] = rides.at[a, 'status']
        rides.at[b, 'prev_odds'] = rides.at[a, 'odds']; rides.at[b, 'prev_pop'] = rides.at[a, 'pop']
rides['has_prev'] = rides.prev_date.notna()
rides['prev_bad'] = (rides.prev_finish >= 6) | (rides.has_prev & rides.prev_finish.isna())
lay_ds = rides.groupby('race_id').layer.first().to_dict()
rk = rides.set_index(['race_id', 'umaban'])

d = pd.read_csv(REPLAY, encoding='utf-8-sig')
d['layer_report'] = d.race_id.map(lay_ds)
d['jockey'] = d.jockey.fillna('')
key = list(zip(d.race_id, d.umaban))
inrk = np.array([k in rk.index for k in key])
def pull(col, default=np.nan):
    vals = rk[col].to_dict()
    return [vals[k] if k in rk.index else default for k in key]
d['prev_bad'] = [bool(x) if k else False for x, k in zip(pull('prev_bad', False), inrk)]
d['prev_finish_'] = pull('prev_finish')
d['has_prev_'] = [bool(x) if k else False for x, k in zip(pull('has_prev', False), inrk)]
d['prev_date_'] = pull('prev_date', None)
d['prev_odds_'] = pull('prev_odds')
d['prev_pop_'] = pull('prev_pop')
print('replay rows', len(d), 'matched to rides', int(inrk.sum()))

# ======================= 3. レース単位データ・ベースライン（T-138と同一） =======================
races = []
for rid, g in d.groupby('race_id', sort=True):
    g = g.sort_values('umaban')
    pays = [(frozenset(c), y) for c, y in json.loads(g.pays.iloc[0])]
    races.append(dict(rid=rid, date=g.date.iloc[0], layer=g.layer_report.iloc[0], method=g.method.iloc[0],
                      u=g.umaban.values.astype(int), s0=g.score.values.astype(float), mem=(g.mem.values == 1),
                      jockey=g.jockey.values, prev_bad=g.prev_bad.values.astype(bool),
                      pf=g.prev_finish_.values.astype(float), hp=g.has_prev_.values.astype(bool), pd_=g.prev_date_.values,
                      po=g.prev_odds_.values.astype(float), pp=g.prev_pop_.values.astype(float),
                      pays=pays, saved_box=(json.loads(g.saved_box.iloc[0]) if isinstance(g.saved_box.iloc[0], str) else None)))
N = len(races)
assert N == 6979, N
pit_bad = 0
for rc in races:
    rc['sd'] = float(np.std(rc['s0']))
    rc['lowj'] = np.array([j in LOWJ for j in rc['jockey']]) & ~rc['mem']
    rc['mi'] = int(np.where(rc['mem'])[0][0]) if rc['mem'].any() else None
    rc['paysets'] = [c for c, y in rc['pays']]
    rc['top3set'] = frozenset().union(*rc['paysets']) if rc['paysets'] else frozenset()
    rc['deadheat'] = len(rc['paysets']) > 1
    for k in range(len(rc['u'])):
        if rc['hp'][k] and not (str(rc['pd_'][k]) < rc['date']): pit_bad += 1
print('point-in-time violations', pit_bad)
assert pit_bad == 0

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

def box_idx(rc, s):
    if rc['method'] == 'age4_pl':
        return tuple(sorted(plbox(s, rc['mi'])))
    order = sorted(range(len(rc['u'])), key=lambda k: (-s[k], rc['u'][k]))
    if rc['mi'] is not None:
        order = [rc['mi']] + [k for k in order if k != rc['mi']]
    return tuple(sorted(order[:3]))

def box_pool(rc, s, pool):
    pool = list(pool)
    if len(pool) == 3: return tuple(sorted(pool))
    if rc['method'] == 'age4_pl':
        sub = plbox(s[pool], pool.index(rc['mi']) if (rc['mi'] is not None and rc['mi'] in pool) else None)
        return tuple(sorted(pool[i] for i in sub))
    order = sorted(pool, key=lambda k: (-s[k], rc['u'][k]))
    if rc['mi'] is not None and rc['mi'] in pool:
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

S_base = [rc['s0'] - np.where(rc['lowj'], 0.05 * rc['sd'], 0.0) if rc['layer'] == '≤3歳' else rc['s0'] for rc in races]
BOX_base = [box_idx(rc, s) for rc, s in zip(races, S_base)]
BASE = eval_boxes(BOX_base)
dates = BASE.date.values
is_train = dates <= '2025-12-31'; is_test = dates >= '2026-01-01'
def base_stats(mask):
    n = int(mask.sum()); h = int(BASE.hit.values[mask].sum())
    return dict(races=n, hits=h, hit_rate=round(h / n * 100, 2), roi=round(BASE.pay.values[mask].sum() / (n * STAKE) * 100, 2),
                zero=int((BASE.cat.values[mask] == '0頭絡み').sum()))
chk = dict(all=base_stats(np.ones(N, bool)), train=base_stats(is_train), test=base_stats(is_test))
chk['saved_box_mismatch'] = sum(1 for rc, b in zip(races, BOX_base) if rc['saved_box'] is not None and set(rc['saved_box']) != set(int(rc['u'][k]) for k in b))
print('baseline', json.dumps(chk, ensure_ascii=False))
assert (chk['all']['hits'], chk['train']['hits'], chk['test']['hits']) == (463, 323, 140)
assert (chk['all']['zero'], chk['train']['zero'], chk['test']['zero']) == (678, 503, 175)
assert (chk['all']['roi'], chk['train']['roi'], chk['test']['roi']) == (83.09, 77.13, 100.93)

BOX_p1 = []
for rc, s, b in zip(races, S_base, BOX_base):
    if rc['layer'] == '≥4歳平場' and rc['prev_bad'].any():
        BOX_p1.append(box_idx(rc, s + np.where(rc['prev_bad'] & ~rc['mem'], 0.15 * rc['sd'], 0.0)))
    else:
        BOX_p1.append(b)
P1 = eval_boxes(BOX_p1)
p1_hits = dict(all=int(P1.hit.sum()), train=int(P1.hit.values[is_train].sum()), test=int(P1.hit.values[is_test].sum()))
print('案1(204e96e) ref hits', p1_hits)

# ======================= 4. 含水率 =======================
D = pd.read_csv(DEEP, encoding='utf-8-sig')
moist = D.set_index('race_id').moisture.to_dict()
L = json.load(open(MLOG))
moist_fill = []
for rc in races:
    mv = moist.get(rc['rid'], np.nan)
    src = 'deep_dive'
    if pd.isna(mv):
        lv = L['races'].get(rc['rid'], {}).get('actual_moisture')
        if lv is not None:
            mv = float(lv); src = 'moisture_prediction_log.actual_moisture'
        else:
            same_day = [L['races'][k]['actual_moisture'] for k in L['races'] if L['races'][k]['date'] == rc['date'] and L['races'][k].get('actual_moisture') is not None]
            assert same_day, rc['rid']
            mv = float(pd.Series(same_day).median()); src = 'same_day_median(log)'
        moist_fill.append(dict(race_id=rc['rid'], date=rc['date'], moisture=mv, source=src))
    rc['moist'] = float(mv)
assert all(not np.isnan(rc['moist']) for rc in races)
MF = pd.DataFrame(moist_fill)
print('moisture filled', len(MF)); print(MF.groupby(['date', 'moisture', 'source']).size().to_string() if len(MF) else '')
moist_arr = np.array([rc['moist'] for rc in races])
layer_arr = BASE.layer.values

# ======================= 5. 除外フィルタ =======================
def mask_f1(rc):
    return rc['hp'] & ((rc['pf'] >= 5) | np.isnan(rc['pf']))
def mask_f2(rc, missing_excludes=False):
    m = rc['hp'] & (rc['po'] >= 10.0)
    if missing_excludes:
        m = m | (rc['hp'] & np.isnan(rc['po']))
    return m

def apply_excl(which, missing_excludes=False):
    boxes, fb, nex = [], [], []
    for rc, s, b in zip(races, S_base, BOX_base):
        ex = np.zeros(len(rc['u']), bool)
        if 'F1' in which: ex |= mask_f1(rc)
        if 'F2' in which: ex |= mask_f2(rc, missing_excludes)
        n = len(rc['u'])
        rem = [k for k in range(n) if not ex[k]]
        exc = [k for k in range(n) if ex[k]]
        nex.append(len(exc))
        if not exc:
            boxes.append(b); fb.append(False); continue
        if len(rem) >= 3:
            boxes.append(box_pool(rc, s, rem)); fb.append(False)
        else:
            fill = sorted(exc, key=lambda k: (-s[k], rc['u'][k]))
            boxes.append(tuple(sorted(rem + fill[:3 - len(rem)]))); fb.append(True)
    return eval_boxes(boxes), np.array(fb), np.array(nex)

variants = {'': (BASE, np.zeros(N, bool), np.zeros(N, int))}
for w in [('F1',), ('F2',), ('F1', 'F2')]:
    variants['+'.join(w)] = apply_excl(w)
variants_sens = {'F2': apply_excl(('F2',), True), 'F1+F2': apply_excl(('F1', 'F2'), True)}

# T-138 整合確認
T = pd.read_csv(T138, encoding='utf-8-sig')
t138_check = {}
Df1, fb1, _ = variants['F1']
for mode in ['補充', '見送り']:
    DD = Df1.copy()
    if mode == '見送り':
        DD.loc[fb1, ['hit', 'pay']] = [0, 0]; DD.loc[fb1, 'cat'] = '見送り'
    for pn, pm in [('train_2023_2025', is_train), ('test_2026', is_test), ('all', np.ones(N, bool))]:
        ref = T[(T.variant == f'前走5着以下除外|全層|{mode}') & (T.period == pn) & (T.layer == '3層合計')].iloc[0]
        got = dict(hits=int(DD.hit.values[pm].sum()), roi=round(DD.pay.values[pm].sum() / (pm.sum() * STAKE) * 100, 2),
                   zero=int((DD.cat.values[pm] == '0頭絡み').sum()), fallback=int(fb1[pm].sum()))
        exp = dict(hits=int(ref.hits), roi=float(ref.roi_pct), zero=int(ref['n_0頭絡み']), fallback=int(ref.fallback_races))
        t138_check[f'{mode}|{pn}'] = dict(got=got, expected=exp, match=got == exp)
print('T-138 match', all(v['match'] for v in t138_check.values()), json.dumps(t138_check, ensure_ascii=False))
assert all(v['match'] for v in t138_check.values())

# 前走オッズ欠損の状況
hp_all = sum(int(rc['hp'].sum()) for rc in races)
prev_odds_missing = sum(int((rc['hp'] & np.isnan(rc['po'])).sum()) for rc in races)
prev_missing_dates = collections.Counter()
for rc in races:
    for k in range(len(rc['u'])):
        if rc['hp'][k] and np.isnan(rc['po'][k]): prev_missing_dates[rc['date']] += 1
no_prev = sum(int((~rc['hp']).sum()) for rc in races)
f2_excl = sum(int(mask_f2(rc).sum()) for rc in races)
f1_excl = sum(int(mask_f1(rc).sum()) for rc in races)
prev_info = dict(starts=int(sum(len(rc['u']) for rc in races)), with_prev=hp_all, no_prev_in_data=no_prev,
                 prev_odds_missing=prev_odds_missing, prev_odds_missing_by_race_date=dict(prev_missing_dates),
                 f1_excluded_horses=f1_excl, f2_excluded_horses=f2_excl)
print('prev info', json.dumps(prev_info, ensure_ascii=False))

# ======================= 6. 集計 =======================
PERIODS = [('train_2023_2025', is_train), ('test_2026', is_test), ('all', np.ones(N, bool))]
F3_OPTS = [None, '≤3歳', '≥4歳平場']
F4_OPTS = [None, '>3.0%', '<=3.0%']

def subset_mask(f3, f4):
    m = np.ones(N, bool)
    if f3 is not None: m &= layer_arr == f3
    if f4 == '>3.0%': m &= moist_arr > 3.0
    elif f4 == '<=3.0%': m &= moist_arr <= 3.0
    return m

def metrics(DD, m, skipped):
    n = int(m.sum())
    if n == 0:
        return dict(races=0, hits=0, hit_rate_pct=np.nan, roi_pct=np.nan, n_zero=0, zero_rate_pct=np.nan, bought_races=0)
    h = int(DD.hit.values[m].sum())
    z = int((DD.cat.values[m] == '0頭絡み').sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 2), roi_pct=round(DD.pay.values[m].sum() / (n * STAKE) * 100, 2),
                n_zero=z, zero_rate_pct=round(z / n * 100, 2), bought_races=int((m & ~skipped).sum()))

def build_rows(vdict, sens=False):
    rows = []
    for f1 in [False, True]:
        for f2 in [False, True]:
            for f3 in F3_OPTS:
                for f4 in F4_OPTS:
                    which = '+'.join([x for x, on in [('F1', f1), ('F2', f2)] if on])
                    if sens and 'F2' not in which: continue
                    Df, fb, nex = vdict[which]
                    modes = ['補充'] if not which else ['補充', '見送り']
                    for mode in modes:
                        DD = Df.copy(); skipped = np.zeros(N, bool)
                        if mode == '見送り':
                            skipped = fb.copy()
                            DD.loc[skipped, ['hit', 'pay']] = [0, 0]; DD.loc[skipped, 'cat'] = '見送り'
                        nf = sum([f1, f2, f3 is not None, f4 is not None])
                        parts = []
                        if f1: parts.append('F1前走5着以下除外')
                        if f2: parts.append('F2前走単勝オッズ10倍以上除外')
                        if f3 is not None: parts.append(f'F3 {f3}のみ')
                        if f4 is not None: parts.append(f'F4 含水率{f4}のみ')
                        label = ' × '.join(parts) if parts else 'ベースライン(現行本番 6c468e3)'
                        sm = subset_mask(f3, f4)
                        row = dict(condition=label, n_filters=nf, F1=int(f1), F2=int(f2), F3=f3 or '全層', F4=f4 or '全水分',
                                   mode=mode if which else '—', missing_prev_odds='除外する(感度)' if sens else '除外しない(主)')
                        for pn, pm in PERIODS:
                            m = pm & sm
                            r = metrics(DD, m, skipped)
                            b = metrics(BASE, m, np.zeros(N, bool))
                            for k_, v_ in r.items(): row[f'{pn}_{k_}'] = v_
                            row[f'{pn}_base_hits'] = b['hits']; row[f'{pn}_base_hit_rate_pct'] = b['hit_rate_pct']
                            row[f'{pn}_base_roi_pct'] = b['roi_pct']; row[f'{pn}_base_n_zero'] = b['n_zero']; row[f'{pn}_base_zero_rate_pct'] = b['zero_rate_pct']
                            row[f'{pn}_diff_hits'] = r['hits'] - b['hits']
                            row[f'{pn}_diff_roi_pt'] = round(r['roi_pct'] - b['roi_pct'], 2) if r['races'] else np.nan
                            row[f'{pn}_fallback_races'] = int(fb[m].sum())
                            row[f'{pn}_boxes_changed'] = int((DD.box.values[m] != BASE.box.values[m]).sum()) if mode == '補充' else int(((DD.box.values[m] != BASE.box.values[m]) | skipped[m]).sum())
                        row['train_and_test_roi_gt100'] = bool(row['train_2023_2025_roi_pct'] > 100 and row['test_2026_roi_pct'] > 100) if row['all_races'] else False
                        row['train_and_test_roi_ge_base'] = bool(row['train_2023_2025_roi_pct'] >= row['train_2023_2025_base_roi_pct'] and row['test_2026_roi_pct'] >= row['test_2026_base_roi_pct']) if row['all_races'] else False
                        rows.append(row)
    return pd.DataFrame(rows)

ALL = build_rows(variants)
SENS = build_rows(variants_sens, sens=True)

# 単独表: ベースライン、F1、F2、F3の3層、F4の2区分（＋参考の同一部分集合ベースライン比較は列で保持）
single_mask = (ALL.n_filters <= 1)
SING = ALL[single_mask].copy()
extra = []
for L3 in LAYERS:
    for pn_unused in [0]:
        pass
# F3 重賞単独 と F3/F4 の区分は n_filters==1 に含まれる（重賞は組み合わせ用ではないが単独表示）
lay = layer_arr
def slice_row(label, sm, f3lab, f4lab):
    row = dict(condition=label, n_filters=1, F1=0, F2=0, F3=f3lab, F4=f4lab, mode='—', missing_prev_odds='除外しない(主)')
    for pn, pm in PERIODS:
        m = pm & sm
        b = metrics(BASE, m, np.zeros(N, bool))
        for k_, v_ in b.items(): row[f'{pn}_{k_}'] = v_
        row[f'{pn}_base_hits'] = b['hits']; row[f'{pn}_base_hit_rate_pct'] = b['hit_rate_pct']
        row[f'{pn}_base_roi_pct'] = b['roi_pct']; row[f'{pn}_base_n_zero'] = b['n_zero']; row[f'{pn}_base_zero_rate_pct'] = b['zero_rate_pct']
        row[f'{pn}_diff_hits'] = 0; row[f'{pn}_diff_roi_pt'] = 0.0
        row[f'{pn}_fallback_races'] = 0; row[f'{pn}_boxes_changed'] = 0
    row['train_and_test_roi_gt100'] = bool(row['train_2023_2025_roi_pct'] > 100 and row['test_2026_roi_pct'] > 100)
    row['train_and_test_roi_ge_base'] = True
    return row
extra.append(slice_row('F3 重賞のみ（単独表示）', lay == '重賞', '重賞', '全水分'))
SING = pd.concat([SING, pd.DataFrame(extra)], ignore_index=True)
# 参考: 案1込みベースライン
p1row = dict(condition='参考: 案1追加後ベースライン(204e96e)', n_filters=0, F1=0, F2=0, F3='全層', F4='全水分', mode='—', missing_prev_odds='—')
for pn, pm in PERIODS:
    n = int(pm.sum()); h = int(P1.hit.values[pm].sum()); z = int((P1.cat.values[pm] == '0頭絡み').sum())
    p1row[f'{pn}_races'] = n; p1row[f'{pn}_hits'] = h; p1row[f'{pn}_hit_rate_pct'] = round(h / n * 100, 2)
    p1row[f'{pn}_roi_pct'] = round(P1.pay.values[pm].sum() / (n * STAKE) * 100, 2); p1row[f'{pn}_n_zero'] = z; p1row[f'{pn}_zero_rate_pct'] = round(z / n * 100, 2)
SING = pd.concat([SING, pd.DataFrame([p1row])], ignore_index=True)

SING.to_csv(f'{OUT}/single_filters.csv', index=False, encoding='utf-8-sig')
ALL.to_csv(f'{OUT}/combinations_all.csv', index=False, encoding='utf-8-sig')
SENS.to_csv(f'{OUT}/_sensitivity_missing_prev_odds_excluded.csv', index=False, encoding='utf-8-sig')
pd.DataFrame(fix_log).to_csv(f'{OUT}/_sportsnavi70_fixed.csv', index=False, encoding='utf-8-sig')
MF.to_csv(f'{OUT}/_moisture_filled.csv', index=False, encoding='utf-8-sig')

# per-race audit of previous odds
aud = []
for rc in races:
    for k in range(len(rc['u'])):
        aud.append(dict(race_id=rc['rid'], date=rc['date'], umaban=int(rc['u'][k]), layer=rc['layer'], moisture=rc['moist'],
                        has_prev=int(rc['hp'][k]), prev_date=rc['pd_'][k], prev_finish=rc['pf'][k], prev_win_odds=rc['po'][k], prev_win_pop=rc['pp'][k],
                        f1_excl=int(mask_f1(rc)[k]), f2_excl=int(mask_f2(rc)[k])))
pd.DataFrame(aud).to_csv(f'{OUT}/_horse_prev_odds.csv', index=False, encoding='utf-8-sig')

after = {p: sha(p) for p in WATCH}
git_after = {'penalty_repo(6c468e3)': gitrev(REPO), 'proposal1_repo(204e96e)': gitrev(REPO_P1)}
summary = dict(odds_info=odds_info, prev_info=prev_info, baseline=chk, p1_hits=p1_hits, t138_check=t138_check,
               moisture_filled=moist_fill, moisture_gt3_races=int((moist_arr > 3).sum()), moisture_le3_races=int((moist_arr <= 3).sum()),
               protected_before=before, protected_after=after, unchanged=before == after, git_before=git_before, git_after=git_after,
               n_rows_all=len(ALL), n_rows_single=len(SING))
json.dump(summary, open(f'{OUT}/_summary.json', 'w'), ensure_ascii=False, indent=1, default=str)
print('unchanged', before == after, git_after)
print('rows', len(ALL), len(SING))
