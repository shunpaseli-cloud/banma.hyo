#!/usr/bin/env python3
"""本番アプリ同条件バックテストの集計と合成案（preregistered_fusion.json）の評価。入力は読むだけ。出力は本フォルダの新規ファイルのみ。"""
import json, glob, pathlib, re, sys
import pandas as pd, numpy as np
V = pathlib.Path('/home/workdir/banma-hyo/validations/prod_app_backtest_20270101')
VAL = pathlib.Path('/home/workdir/banma-hyo/validations')
OUT = V / 'out'; OUT.mkdir(exist_ok=True)
RD = pd.read_csv(VAL / 'missed_horse_profile_20270101/race_dataset.csv')
RD = RD[RD.date >= '2026-04-17'].copy()
RD['pays_l'] = RD.pays.map(json.loads); RD['t3'] = RD.top3set.map(lambda s: set(json.loads(s)))
INFO = RD.set_index('rid')
HL = pd.read_csv(VAL / 'one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv'); HL = HL[HL.date >= '2026-04-17']
BASE = pd.read_csv(VAL / 'adjusted_time_salvage_20261228/baseline_race_outcomes.csv', encoding='utf-8-sig').set_index('rid')
P4 = pd.read_csv(VAL / 'layer_hybrid_prod_p4_20270101/race_level_base_p4.csv').set_index('rid')

def bset(s): return frozenset(int(x) for x in str(s).split('-') if x.strip().isdigit())
def judge(rid, box):
    r = INFO.loc[rid]; box = frozenset(box)
    pay = sum(p for c, p in r.pays_l if frozenset(c) == box)
    hit = int(pay > 0); k = len(box & r.t3)
    return hit, float(pay), int((not hit) and (not bool(r.deadheat)) and k == 0)

def load_prod(var):
    R, H = [], []
    for d in sorted(glob.glob(str(V / f'runs/{var}/prod/*/races.csv'))):
        R.append(pd.read_csv(d)); H.append(pd.read_csv(d.replace('races.csv', 'horses.csv')))
    if not R: return None, None
    return pd.concat(R), pd.concat(H)

def metrics(df, hit='hit', pay='pay', zero='zero'):
    n = len(df)
    if n == 0: return dict(races=0, hits=0, hit_rate=np.nan, roi=np.nan, roi_ex_top3=np.nan, zero=0, stake=0, payout=0)
    st = 600 * n; py = df[pay].sum()
    rest = df.sort_values(pay, ascending=False).iloc[3:]
    return dict(races=n, hits=int(df[hit].sum()), hit_rate=round(100 * df[hit].mean(), 2), roi=round(100 * py / st, 2),
                roi_ex_top3=round(100 * rest[pay].sum() / (600 * len(rest)), 2) if len(rest) else np.nan, zero=int(df[zero].sum()), stake=st, payout=int(py))

# ---------------- H の再現（評価関数の確認）
chk = []
for rid in RD.rid:
    if rid not in BASE.index: continue
    b = BASE.loc[rid]; h, p, z = judge(rid, bset(b.box))
    chk.append((rid, h == b.hit, abs(p - b.pay) < 1e-6, z == b.zero))
chk = pd.DataFrame(chk, columns=['rid', 'hit_ok', 'pay_ok', 'zero_ok'])
print('H reproduce', len(chk), chk[['hit_ok', 'pay_ok', 'zero_ok']].all().to_dict())

# ---------------- ランク表
def hrank_table():
    out = {}
    for rid, g in HL.groupby('rid'):
        g = g.sort_values(['in_box', 'model_rank'], ascending=[False, True])
        out[rid] = dict(rank={int(u): i + 1 for i, u in enumerate(g.umaban)}, score={int(u): float(s) for u, s in zip(g.umaban, g.score)},
                        box=frozenset(int(u) for u in g[g.in_box == 1].umaban))
    return out
HR = hrank_table()
def prank_table(R, H):
    out = {}
    hb = {rid: g for rid, g in H.groupby('race_id')}
    for r in R.itertuples():
        if not isinstance(r.box_rank_order, str) or r.box_rank_order.count('-') != 2: continue
        order = [int(x) for x in r.box_rank_order.split('-')]
        g = hb[r.race_id].copy(); g['score'] = pd.to_numeric(g.score, errors='coerce')
        rest = g[~g.umaban.isin(order)].sort_values(['score', 'umaban'], ascending=[False, True])
        rk = {u: i + 1 for i, u in enumerate(order)}
        for u in rest.umaban: rk[int(u)] = len(rk) + 1
        out[r.race_id] = dict(rank=rk, score={int(u): (float(s) if s == s else None) for u, s in zip(g.umaban, g.score)}, box=frozenset(order),
                             model_kind=r.model_kind, moist=r.moisture_model_pct, layer_prod=r.layer)
    return out
def z(d):
    v = np.array([x for x in d.values() if x is not None], float)
    if len(v) == 0: return {k: 0.0 for k in d}
    m, s = v.mean(), v.std()
    zz = {k: ((x - m) / s if s > 0 else 0.0) if x is not None else None for k, x in d.items()}
    mn = min([x for x in zz.values() if x is not None], default=0.0)
    return {k: (x if x is not None else mn) for k, x in zz.items()}
def fuse(p, h, layer):
    horses = sorted(set(p['rank']) | set(h['rank']))
    mp, mh = max(p['rank'].values()) + 1, max(h['rank'].values()) + 1
    rp = {u: p['rank'].get(u, mp) for u in horses}; rh = {u: h['rank'].get(u, mh) for u in horses}
    key = lambda u: (rp[u] + rh[u], rh[u], u)
    f2 = frozenset(sorted(horses, key=key)[:3])
    common = [u for u in horses if u in p['box'] and u in h['box']]
    rest = sorted([u for u in horses if u not in common], key=key)
    f1 = frozenset((sorted(common, key=key) + rest)[:3])
    zp = z({u: p['score'].get(u) for u in horses}); zh = z({u: h['score'].get(u) for u in horses})
    f3 = frozenset(sorted(horses, key=lambda u: (-(zp[u] + zh[u]) / 2, rh[u], u))[:3])
    f4 = h['box'] if layer == '≤3歳' else f2
    return dict(F1=f1, F2=f2, F3=f3, F4=f4)

def build(var):
    R, H = load_prod(var)
    if R is None: return None
    PR = prank_table(R, H)
    rows = []
    for rid, p in PR.items():
        if rid not in HR or rid not in INFO.index or rid not in BASE.index: continue
        inf = INFO.loc[rid]; h = HR[rid]
        rec = dict(rid=rid, date=inf.date, month=inf.date[:7], layer=inf.layer, band=inf.band_prerace, model_kind=p['model_kind'] if isinstance(p['model_kind'], str) else '',
                   prod_moist=p['moist'], layer_prod=p['layer_prod'])
        boxes = dict(PROD=p['box'], H=bset(BASE.loc[rid].box))
        if len(h['box']) != 3 or h['box'] != boxes['H']: rec['h_box_mismatch'] = 1
        boxes.update(fuse(p, h, inf.layer))
        if inf.layer == '重賞' and rid in P4.index and isinstance(P4.loc[rid].box_p4, str):
            boxes['PROD_P4'] = bset(P4.loc[rid].box_p4); rec['p4_available'] = 1
        else:
            boxes['PROD_P4'] = p['box']; rec['p4_available'] = 0 if inf.layer == '重賞' else None
        for k, b in boxes.items():
            hh, pp, zz = judge(rid, b); rec[f'{k}_box'] = '-'.join(map(str, sorted(b))); rec[f'{k}_hit'] = hh; rec[f'{k}_pay'] = pp; rec[f'{k}_zero'] = zz
        rows.append(rec)
    return pd.DataFrame(rows).sort_values('rid')

if __name__ == '__main__':
    for var in ['asis', 'forced']:
        df = build(var)
        if df is None: continue
        df.to_csv(OUT / f'race_level_{var}.csv', index=False)
        print(var, len(df), df.date.min(), df.date.max(), df.model_kind.value_counts().to_dict())
