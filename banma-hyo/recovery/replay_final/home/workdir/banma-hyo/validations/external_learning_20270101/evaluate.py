#!/usr/bin/env python3
"""外部資料から抜き出した3案の検証（preregistered.json に従う）。入力は読むだけ。出力はこのフォルダの新規ファイル。"""
import os, json, itertools
import numpy as np, pandas as pd
OUT = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'; MB = f'{V}/moisture_backfill_2019_2022_lambda2'
HYO = '/home/workdir/banma-hyo'
STAKE = 600.0
LAYERS = ['≤3歳', '≥4歳平場', '重賞']

T = pd.read_pickle(f'{V}/loop_redo_protocol_20270101/real_run_prep/horse_features_loop_redo_v4e.pkl').reset_index(drop=True)
F = pd.read_pickle(f'{MB}/B_feat_v5mb.pkl').reset_index(drop=True)
assert (F.rid.values == T.rid.values).all() and (F.umaban.values == T.umaban.values).all()
T['name'] = F.name.values
T['mem'] = T.mem.values.astype(bool)
S = pd.read_csv(f'{MB}/horse_scores_2019_2026_v4e.csv').rename(columns={'race_id': 'rid'})
chk = T.merge(S[['rid', 'umaban', 'score']], on=['rid', 'umaban'], suffixes=('', '_s'))
assert len(chk) == len(T) and np.allclose(chk.score, chk.score_s, equal_nan=True)

RL = pd.read_csv(f'{MB}/d4e/D3_race_level.csv'); RL = RL[RL.date <= '2026-12-21'].copy()
RL['band'] = RL.band_prerace.map({'乾<1.8': '乾<1.8%', '雨1.8-2.9': '雨1.8〜2.9%', '重≥3.0': '重≥3.0%'}).fillna('不明')
RL['year'] = RL.date.str[:4].astype(int)
races = RL.rid.tolist(); ridx = {r: i for i, r in enumerate(races)}
T = T[T.rid.isin(ridx)].copy()
T['k'] = T.rid.map(ridx)
T = T.iloc[np.argsort(T.k.values, kind='mergesort')].reset_index(drop=True)

# ---------- 発走前特徴 ----------
# 公式馬体重（レース後の結果に載る当日値）を、前走・前々走の値としてだけ使う
A = pd.read_csv(f'{HYO}/data_dig_lambda2/outputs/a_history_2019_2022_v2.csv')[['rid', 'umaban', 'post_body_weight']].rename(columns={'post_body_weight': 'bw'})
Z = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_horse_level.csv').drop_duplicates(['race_id', 'umaban'])[['race_id', 'umaban', 'body_weight']].rename(columns={'race_id': 'rid', 'body_weight': 'bw'})
BW = pd.concat([A, Z]).drop_duplicates(['rid', 'umaban'])
T = T.merge(BW, on=['rid', 'umaban'], how='left')
assert len(T) == T[['rid', 'umaban']].drop_duplicates().shape[0]
T = T.iloc[np.argsort(T.k.values, kind='mergesort')].reset_index(drop=True)
T['d'] = pd.to_datetime(T.date)
T = T.sort_values(['horse_key', 'd', 'rid'], kind='mergesort').reset_index(drop=True)
g = T.groupby('horse_key', sort=False)
# 直近5走の着順（着順の無い走＝取消などは飛ばして、着順のある過去走を5つまで）
fin_hist = []
mean5 = np.full(len(T), np.nan); std5 = np.full(len(T), np.nan)
bw1 = np.full(len(T), np.nan); bw2 = np.full(len(T), np.nan)
for key, idx in g.indices.items():
    fins = []; bws = []
    dates = T.d.values[idx]
    for j, i in enumerate(idx):
        # 同じ日の前のレースは無い前提だが、同じ日付なら使わない
        past_f = fins; past_b = bws
        if j > 0 and dates[j] == dates[j-1]:
            pass
        last5 = past_f[-5:]
        if len(last5) >= 1: mean5[i] = np.mean(last5)
        if len(last5) >= 2: std5[i] = np.std(last5, ddof=1)
        if len(past_b) >= 1: bw1[i] = past_b[-1]
        if len(past_b) >= 2: bw2[i] = past_b[-2]
        f = T.finish.values[i]
        if np.isfinite(f): fins.append(f)
        b = T.bw.values[i]
        if np.isfinite(b): bws.append(b)
same_day = T.groupby(['horse_key', 'd']).size()
print('same horse same day multiple rows', int((same_day > 1).sum()))
T['mean5'] = mean5; T['std5'] = std5
T['bw_delta_prev'] = bw1 - bw2
T = T.sort_values(['k'], kind='mergesort').reset_index(drop=True)
cov = T.groupby(T.date.str[:4])[['mean5', 'std5', 'bw_delta_prev']].apply(lambda x: x.notna().mean()).round(3)
print(cov)
cov.to_csv(f'{OUT}/feature_coverage_by_year.csv')

K = T.k.values
def zr(col):
    s = pd.Series(np.asarray(col, float)); gg = s.groupby(K)
    mu = gg.transform('mean'); sd = gg.transform('std')
    return ((s - mu) / sd).where(sd > 1e-12, 0.0).fillna(0.0).to_numpy(float)
Z1 = -zr(T.mean5.values)          # 平均着順が小さいほど正
Z2 = -zr(T.std5.values)           # ばらつきが小さいほど正
Z3u = zr(T.bw_delta_prev.values)  # 増えたほど正
Z3d = -Z3u
score_sd = pd.Series(T.score.values).groupby(K).transform('std').fillna(0.0).to_numpy(float)

sizes = T.groupby('k', sort=True).size().values; starts = np.r_[0, np.cumsum(sizes)[:-1]]
SL = [(starts[i], starts[i] + sizes[i]) for i in range(len(races))]
U = T.umaban.values.astype(int); MEM = T.mem.values.astype(bool); BASE_S = T.score.values.astype(float)
RLAYER = RL.layer.values
P = pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/A_payouts.pkl')
pays = {r: [(frozenset(int(x) for x in c), float(y)) for c, y in zip(gg.combo, gg.yen)] for r, gg in P.groupby('rid')}
PAYS = [pays.get(r, []) for r in races]
TOP3 = [frozenset().union(*[c for c, y in p]) if p else frozenset() for p in PAYS]
DH = [len(p) > 1 for p in PAYS]
_C = {n: list(itertools.combinations(range(n), 3)) for n in range(3, 19)}; _P = list(itertools.permutations(range(3)))
def plbox(u, must=None):
    u = np.asarray(u, float); p = np.exp(u - u.max()); p /= p.sum(); best = None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t = 0.0
        for a, b, cc in _P:
            i, j, k = c[a], c[b], c[cc]; t += p[i] * p[j] / max(1 - p[i], 1e-12) * p[k] / max(1 - p[i] - p[j], 1e-12)
        if best is None or t > best[0]: best = (t, c)
    return best[1]
def topbox(u, s, mi):
    order = sorted(range(len(u)), key=lambda k: (-s[k], u[k]))
    if mi is not None: order = [mi] + [k for k in order if k != mi]
    return tuple(sorted(order[:3]))
VALID = np.array([np.isfinite(BASE_S[a:b]).all() for a, b in SL])
MI = []
for a, b in SL:
    m = np.where(MEM[a:b])[0]; MI.append(int(m[0]) if len(m) else None)
def boxes_from(scores):
    out = []
    for i, (a, b) in enumerate(SL):
        if not VALID[i]: out.append(None); continue
        s = scores[a:b]; u = U[a:b]
        bi = tuple(sorted(plbox(s, MI[i]))) if RLAYER[i] == '≥4歳平場' else topbox(u, s, MI[i])
        out.append('-'.join(map(str, sorted(int(u[k]) for k in bi))))
    return out
def settle(boxlist):
    n = len(races); hit = np.zeros(n); pay = np.zeros(n); zero = np.zeros(n)
    for i, bx in enumerate(boxlist):
        if bx is None: continue
        b = set(int(x) for x in bx.split('-')); hp = [y for c, y in PAYS[i] if c == b]
        hit[i] = int(bool(hp)); pay[i] = sum(hp); zero[i] = int((not hp) and (not DH[i]) and len(b & TOP3[i]) == 0)
    return hit, pay, zero

base_box = boxes_from(BASE_S)
bh, bp, bz = settle(base_box)
ok = (bh == RL.hit.values) & np.isclose(bp, RL.pay.values)
print('v4e BOX再現', int(ok[VALID].sum()), '/', int(VALID.sum()), 'valid', int(VALID.sum()), 'races', len(races))

E = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv').set_index('rid')
res = {'v4e': dict(box=base_box, hit=bh, pay=bp, zero=bz)}
ex_box = [E.box.get(r, None) for r in races]
res['H_prev_all3'] = dict(box=ex_box, hit=np.array([E.hit.get(r, np.nan) for r in races], float),
                          pay=np.array([E.pay.get(r, np.nan) for r in races], float),
                          zero=np.array([E.zero.get(r, np.nan) for r in races], float))
variants = {}
for lam in (0.1, 0.25, 0.5):
    variants[f'E1_l{lam}'] = ('E1', BASE_S + lam * score_sd * Z1)
    variants[f'E2_l{lam}'] = ('E2', BASE_S + lam * score_sd * Z2)
    variants[f'E3up_l{lam}'] = ('E3', BASE_S + lam * score_sd * Z3u)
    variants[f'E3down_l{lam}'] = ('E3', BASE_S + lam * score_sd * Z3d)
for name, (fam, sc) in variants.items():
    bx = boxes_from(sc); h, p, z = settle(bx)
    res[name] = dict(box=bx, hit=h, pay=p, zero=z, fam=fam)

RD = pd.DataFrame({'rid': races, 'date': RL.date.values, 'year': RL.year.values, 'layer': RLAYER, 'band': RL.band.values})
for name, d in res.items():
    RD[f'box_{name}'] = d['box']; RD[f'hit_{name}'] = d['hit']; RD[f'pay_{name}'] = d['pay']; RD[f'zero_{name}'] = d['zero']
RD.to_csv(f'{OUT}/race_level_all_variants.csv', index=False)

def met(df, name):
    n = len(df)
    h = df[f'hit_{name}'].values; p = df[f'pay_{name}'].values
    if n == 0 or np.isnan(h).all(): return None
    top = np.sort(p)[::-1][:3]
    return dict(races=n, hits=int(h.sum()), hit_rate=round(h.sum() / n * 100, 2), roi=round(p.sum() / (n * STAKE) * 100, 2),
                roi_ex_top3=round((p.sum() - top.sum()) / ((n - 3) * STAKE) * 100, 2) if n > 3 else None,
                zero=int(df[f'zero_{name}'].sum()))

PERIODS = {'2021-2023': (2021, 2023), '2024-2026': (2024, 2026)}
names = ['H_prev_all3', 'v4e'] + list(variants)
rows = []
def add(period, dim, group, df):
    for nm in names:
        m = met(df, nm)
        if m is None: continue
        rows.append(dict(period=period, dim=dim, group=group, model=nm, **m))
for per, (y0, y1) in list(PERIODS.items()) + [(str(y), (y, y)) for y in range(2021, 2027)]:
    D = RD[(RD.year >= y0) & (RD.year <= y1)]
    add(per, '全体', '全体', D)
    for L in LAYERS: add(per, '層', L, D[D.layer == L])
    for b, gg in D.groupby('band'): add(per, '水分帯', b, gg)
    for L in LAYERS:
        for b, gg in D[D.layer == L].groupby('band'): add(per, '層×水分帯', f'{L}|{b}', gg)
SUM = pd.DataFrame(rows)
SUM.to_csv(f'{OUT}/summary_all_variants.csv', index=False)

# ---------- 選択（2021〜2023年、v4e と比べる） ----------
sel_rows = []
Ssel = SUM[(SUM.period == '2021-2023') & (SUM.dim == '全体')].set_index('model')
bv = Ssel.loc['v4e']
chosen = {}
for fam in ['E1', 'E2', 'E3']:
    cands = [n for n, (f, _) in variants.items() if f == fam]
    info = []
    for n in cands:
        r = Ssel.loc[n]
        info.append(dict(variant=n, hits=int(r.hits), roi=float(r.roi), both=(r.hits >= bv.hits and r.roi >= bv.roi), roi_only=(r.roi >= bv.roi)))
    both = [x for x in info if x['both']]
    ro = [x for x in info if x['roi_only']]
    pool = both or ro or info
    best = sorted(pool, key=lambda x: (-x['hits'], -x['roi']))[0]
    chosen[fam] = best['variant']
    for x in info: sel_rows.append(dict(family=fam, **x, chosen=(x['variant'] == best['variant']), pool=('both' if both else ('roi_only' if ro else 'hits'))))
SEL = pd.DataFrame(sel_rows)
SEL.to_csv(f'{OUT}/selection_2021_2023.csv', index=False)
print(SEL.to_string())
print('chosen', chosen)
json.dump(chosen, open(f'{OUT}/chosen.json', 'w'), ensure_ascii=False, indent=2)

# ---------- 判定 ----------
jud = []
for per in ['2021-2023', '2024-2026'] + [str(y) for y in range(2021, 2027)]:
    Sp = SUM[(SUM.period == per) & (SUM.dim == '全体')].set_index('model')
    ref = 'H_prev_all3' if 'H_prev_all3' in Sp.index else 'v4e'
    for fam, n in chosen.items():
        r = Sp.loc[n]; b = Sp.loc[ref]; v = Sp.loc['v4e']
        jud.append(dict(period=per, family=fam, variant=n, ref=ref, races=int(r.races),
                        hits=int(r.hits), ref_hits=int(b.hits), v4e_hits=int(v.hits),
                        roi=float(r.roi), ref_roi=float(b.roi), v4e_roi=float(v.roi),
                        roi_ex_top3=float(r.roi_ex_top3), ref_roi_ex_top3=float(b.roi_ex_top3),
                        zero=int(r.zero), ref_zero=int(b.zero),
                        both_vs_ref=bool(r.hits >= b.hits and r.roi >= b.roi),
                        roi_only_vs_ref=bool(r.roi >= b.roi and r.hits < b.hits)))
J = pd.DataFrame(jud); J.to_csv(f'{OUT}/judgement_chosen.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
print(J.to_string())
print(SUM[(SUM.dim == '全体')].to_string())
