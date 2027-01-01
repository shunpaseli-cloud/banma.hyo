#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""目的関数差し替えの複数時系列分割再比較（再学習なし・保存済み出力の再集計のみ）。
候補空間: moisture_planC_deep_dive_20261228 の固定ルール候補（階段/ランプ × est/off）＋全体一律混合比 w（11通り）＋現行。
≤3歳 modeled 3,795R の BOX だけが候補ごとに変わり、他レースは基準 H_prev_all3 で固定。
馬ごとの最終スコア（通常n/雨r の混合 → finalize）から PL対数尤度・NDCG@3・Top-3内包含数を計算。
入力はすべて読み取り専用。出力は本フォルダのみ（既存ファイルがあれば書かずに停止）。"""
import sys, os, json, time
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
HERE = os.path.dirname(os.path.abspath(__file__))
PC = '/home/workdir/banma-hyo/validations/moisture_planC_deep_dive_20261228'
sys.path.insert(0, PC)
from light import *   # R, NR, ALLR, BASE, finalize, box_of, outcome, A, BH, KEY, MO, STAKE
HERE = os.path.dirname(os.path.abspath(__file__))  # light の HERE を上書きで戻す
import numpy as np, pandas as pd

def out(name):
    p = os.path.join(HERE, name)
    assert not os.path.exists(p), f'exists, refuse overwrite: {p}'
    return p

T0 = time.time()
P = np.load(f'{PC}/_precomp.npz', allow_pickle=True)
Z = np.load(f'{PC}/_planC1_choices.npz')
WGRID = P['WGRID']
NOPT = 12  # opt0 = 現行の最終スコア(choice -1), opt1..11 = w=0.0..1.0

# ---------- per race x option metrics
HIT = np.zeros((NR, NOPT), int); PAY = np.zeros((NR, NOPT)); ZERO = np.zeros((NR, NOPT), int)
LL = np.zeros((NR, NOPT)); NDCG = np.zeros((NR, NOPT)); INC = np.zeros((NR, NOPT), int)

def pl_final(x, f):
    tot = 0.0
    for o in x['orders']:
        i, j, k = o
        for pos, excl in [(i, []), (j, [i]), (k, [i, j])]:
            mask = np.ones(len(f), bool); mask[excl] = False
            ff = f[mask]; mx = ff.max()
            tot += f[pos] - (mx + np.log(np.exp(ff - mx).sum()))
    return tot / len(x['orders'])

def ndcg3(x, f):
    fin = x['finish']
    rel = np.where((fin >= 1) & (fin <= 3), 4 - fin, 0.0)
    rel = np.nan_to_num(rel)
    order = sorted(range(len(f)), key=lambda q: (-f[q], x['u'][q]))[:3]
    disc = 1 / np.log2(np.arange(2, 5))
    dcg = float((rel[order] * disc).sum())
    idcg = float((np.sort(rel)[::-1][:3] * disc).sum())
    return dcg / idcg if idcg > 0 else 0.0

for i, x in enumerate(R):
    fin = x['finish']
    for o in range(NOPT):
        f = x['base_final'] if o == 0 else finalize(x, (1 - WGRID[o - 1]) * x['sn'] + WGRID[o - 1] * x['sr'])
        b = box_of(x, f)
        h, p, z, bs = outcome(x, b)
        HIT[i, o], PAY[i, o], ZERO[i, o] = h, p, z
        LL[i, o] = pl_final(x, f)
        NDCG[i, o] = ndcg3(x, f)
        uu = list(x['u'])
        INC[i, o] = int(sum(1 for q in b if 1 <= fin[uu.index(q)] <= 3))
assert (HIT[:, 1:] == P['HIT']).all() and np.allclose(PAY[:, 1:], P['PAY']) and (ZERO[:, 1:] == P['ZERO']).all()
assert (HIT[:, 0] == P['BHIT']).all() and np.allclose(PAY[:, 0], P['BPAY'])
assert np.allclose(LL[:, 1:], P['LL'])
print(f'[{time.time()-T0:.0f}s] race x option metrics ok', flush=True)

# ---------- candidates (fixed rules only; 2025選択済み/isotonic/C_indep は選定情報を含むので除外)
CANDS = {'baseline_H_prev_all3': np.full(NR, -1)}
for k in Z.files:
    if k.startswith(('step_', 'ramp_')) and not k.endswith('_selected'):
        CANDS[k] = Z[k]
for j, w in enumerate(WGRID):
    CANDS[f'wglobal_{w:.1f}'] = np.full(NR, j)
NAMES = list(CANDS)
POOL = {'est': [n for n in NAMES if '_off_' not in n], 'all': NAMES}
OPT = np.array([CANDS[n] + 1 for n in NAMES])  # ncand x NR
NC = len(NAMES)
print('candidates', NC, 'est pool', len(POOL['est']))

# ---------- halves
def half(d): return f'{d[:4]}H{1 if d[5:7] <= "06" else 2}'
ALLR['half'] = ALLR.date.map(half)
HALVES = sorted(ALLR.half.unique())
print(HALVES)
KMOD = np.array([x['k'] for x in R])
MODHALF = ALLR.half.values[KMOD]
hidx = {h: i for i, h in enumerate(HALVES)}
MH = np.array([hidx[h] for h in MODHALF]); NH = len(HALVES)
nonmod = ~ALLR.modeled.values
AH = np.array([hidx[h] for h in ALLR.half.values])
NM_hits = np.bincount(AH[nonmod], ALLR.hit.values[nonmod], NH)
NM_pay = np.bincount(AH[nonmod], ALLR.pay.values[nonmod], NH)
NM_zero = np.bincount(AH[nonmod], ALLR.zero.values[nonmod], NH)
N_all = np.bincount(AH, minlength=NH).astype(float)
N_mod = np.bincount(MH, minlength=NH).astype(float)
rr = np.arange(NR)
AGG = {m: np.zeros((NC, NH)) for m in ['hits', 'pay', 'zero', 'll', 'ndcg', 'inc']}
for c in range(NC):
    o = OPT[c]
    for m, M in [('hits', HIT), ('pay', PAY), ('zero', ZERO), ('ll', LL), ('ndcg', NDCG), ('inc', INC)]:
        AGG[m][c] = np.bincount(MH, M[rr, o], NH)
AGG['hits'] += NM_hits; AGG['pay'] += NM_pay; AGG['zero'] += NM_zero

def window(hs):
    ii = [hidx[h] for h in hs]
    n = N_all[ii].sum(); nm = N_mod[ii].sum()
    d = {m: AGG[m][:, ii].sum(1) for m in AGG}
    d['n'] = n; d['nmod'] = nm
    d['roi'] = d['pay'] / (n * STAKE) * 100
    d['rate'] = d['hits'] / n * 100
    d['zrate'] = d['zero'] / n * 100
    return d

def zs(v, ix):
    s = v[ix].std()
    return (v - v[ix].mean()) / s if s > 0 else v * 0

OBJ = ['hits', 'comp05', 'pl_nll', 'ndcg3', 'top3inc', 'zmix']
def obj_score(d, ob, ix):
    if ob == 'hits': return d['hits'] + 1e-4 * d['roi']  # 的中優先→回収率→0頭絡み（下の辞書順で処理）
    if ob == 'comp05': return d['hits'] + 0.5 * d['roi']
    if ob == 'pl_nll': return d['ll']           # 対数尤度最大 = 負の対数尤度最小
    if ob == 'ndcg3': return d['ndcg'] / d['nmod']
    if ob == 'top3inc': return d['inc']
    if ob == 'zmix': return zs(d['rate'], ix) + zs(d['roi'], ix) - zs(d['zrate'], ix)

def select(d, ob, ix):
    s = obj_score(d, ob, ix)
    if ob == 'hits':
        key = lambda c: (d['hits'][c], round(d['roi'][c], 6), -d['zero'][c], -c)
    else:
        key = lambda c: (round(float(s[c]), 9), d['hits'][c], round(d['roi'][c], 6), -d['zero'][c], -c)
    return max(ix, key=key), s

SCHEMES = {}
for i in range(2, NH):
    SCHEMES.setdefault('expanding', []).append((HALVES[:i], HALVES[i]))
    SCHEMES.setdefault('rolling_1y', []).append((HALVES[i - 2:i], HALVES[i]))
    if i >= 3: SCHEMES.setdefault('rolling_1.5y', []).append((HALVES[i - 3:i], HALVES[i]))

def spearman(a, b):
    ra = pd.Series(a).rank().values; rb = pd.Series(b).rank().values
    return float(np.corrcoef(ra, rb)[0, 1])

SEL = []; RC = []; TRADE = []
SELMAP = {}
for pool, pn in POOL.items():
    ix = [NAMES.index(n) for n in pn]
    for sch, cuts in SCHEMES.items():
        for sel_h, ev_h in cuts:
            ds = window(sel_h); de = window([ev_h])
            cur, _ = select(ds, 'hits', ix)
            bi = NAMES.index('baseline_H_prev_all3')
            # universe-level trade-off: candidates with fewer hits but higher ROI than current pick in selection window
            tr = [c for c in ix if ds['hits'][c] < ds['hits'][cur] and ds['roi'][c] > ds['roi'][cur]]
            TRADE.append(dict(pool=pool, scheme=sch, eval_half=ev_h, n_cands=len(ix), n_tradeoff_in_sel=len(tr),
                              n_tradeoff_roi_up_in_eval=int(sum(de['roi'][c] > de['roi'][cur] for c in tr)),
                              n_tradeoff_roi_up_and_hits_down_in_eval=int(sum((de['roi'][c] > de['roi'][cur]) and (de['hits'][c] < de['hits'][cur]) for c in tr))))
            for ob in OBJ:
                c, s = select(ds, ob, ix)
                se = obj_score(de, ob, ix)
                SELMAP[(pool, sch, ev_h, ob)] = c
                SEL.append(dict(pool=pool, scheme=sch, sel_window=f'{sel_h[0]}〜{sel_h[-1]}', eval_half=ev_h, objective=ob, selected=NAMES[c],
                                sel_hits=int(ds['hits'][c]), sel_roi=round(ds['roi'][c], 2), sel_zero=int(ds['zero'][c]),
                                cur_sel_hits=int(ds['hits'][cur]), cur_sel_roi=round(ds['roi'][cur], 2),
                                roi_leaning_in_sel=bool(ds['hits'][c] < ds['hits'][cur] and ds['roi'][c] > ds['roi'][cur]),
                                eval_races=int(de['n']), eval_hits=int(de['hits'][c]), eval_rate=round(de['rate'][c], 2), eval_roi=round(de['roi'][c], 2), eval_zero=int(de['zero'][c]),
                                d_hits_vs_cur=int(de['hits'][c] - de['hits'][cur]), d_roi_vs_cur=round(de['roi'][c] - de['roi'][cur], 2), d_zero_vs_cur=int(de['zero'][c] - de['zero'][cur]),
                                d_hits_vs_base=int(de['hits'][c] - de['hits'][bi]), d_roi_vs_base=round(de['roi'][c] - de['roi'][bi], 2), d_zero_vs_base=int(de['zero'][c] - de['zero'][bi])))
                RC.append(dict(pool=pool, scheme=sch, eval_half=ev_h, objective=ob,
                               spearman_selobj_vs_evalobj=round(spearman(s[ix], se[ix]), 3),
                               spearman_selobj_vs_evalroi=round(spearman(s[ix], de['roi'][ix]), 3),
                               spearman_selobj_vs_evalhits=round(spearman(s[ix], de['hits'][ix]), 3),
                               top10_overlap_obj=len(set(np.array(ix)[np.argsort(-s[ix])[:10]]) & set(np.array(ix)[np.argsort(-se[ix])[:10]])),
                               selected_rank_in_eval_obj=int((se[ix] > se[c]).sum() + 1),
                               selected_rank_in_eval_roi=int((de['roi'][ix] > de['roi'][c]).sum() + 1)))
SEL = pd.DataFrame(SEL); SEL.to_csv(out('selections_by_cut.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(RC).to_csv(out('rank_correlation_by_cut.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(TRADE).to_csv(out('tradeoff_universe_by_cut.csv'), index=False, encoding='utf-8-sig')
print(f'[{time.time()-T0:.0f}s] selections done', flush=True)

# ---------- concatenated race-level forward outcomes
def full_arrays(c):
    hit = ALLR.hit.values.astype(float).copy(); pay = ALLR.pay.values.astype(float).copy(); zero = ALLR.zero.values.astype(float).copy()
    o = OPT[c]
    hit[KMOD] = HIT[rr, o]; pay[KMOD] = PAY[rr, o]; zero[KMOD] = ZERO[rr, o]
    inc = np.full(len(ALLR), np.nan); inc[KMOD] = INC[rr, o]
    return hit, pay, zero

# pre-race moisture per race (est_moist; 本番が通常/雨切替に使う値)
BH2 = BH.copy()
BH2['ix'] = [KEY.get((r, int(u)), -1) for r, u in zip(BH2.rid.values, BH2.umaban.values)]
BH2['est'] = np.where(BH2.ix.values >= 0, A['XH'][np.maximum(BH2.ix.values, 0), 0], np.nan)
EST_R = BH2.groupby('rid').est.mean()
ALLR['m_est'] = ALLR.rid.map(EST_R).values
def band(m):
    return np.where(np.isnan(m), '不明', np.where(m < 1.8, '乾<1.8%', np.where(m < 3.0, '雨1.8〜2.9%', '重≥3.0%')))
ALLR['band_est'] = band(ALLR.m_est.values.astype(float))
ALLR['band_off'] = band(ALLR.m.values.astype(float))

RL = []
for (pool, sch, ev_h, ob), c in SELMAP.items():
    m = (ALLR.half.values == ev_h)
    h, p, z = full_arrays(c)
    df = pd.DataFrame(dict(rid=ALLR.rid.values[m], date=ALLR.date.values[m], half=ev_h, layer=ALLR.layer.values[m],
                           band_est=ALLR.band_est.values[m], band_off=ALLR.band_off.values[m],
                           hit=h[m].astype(int), pay=p[m], zero=z[m].astype(int),
                           base_hit=ALLR.hit.values[m], base_pay=ALLR.pay.values[m], base_zero=ALLR.zero.values[m]))
    df['pool'] = pool; df['scheme'] = sch; df['objective'] = ob; df['selected'] = NAMES[c]
    RL.append(df)
RL = pd.concat(RL, ignore_index=True)
RL.to_csv(out('race_level_forward_concat.csv.gz'), index=False, encoding='utf-8-sig', compression='gzip')

def met(h, p, z):
    n = len(h); return dict(races=n, hits=int(h.sum()), rate=round(h.sum() / n * 100, 2), roi=round(p.sum() / (n * STAKE) * 100, 2), zero=int(z.sum()))

rng = np.random.default_rng(20270101)
def boot_diff(df, pa, pb, B=2000):
    g = df.groupby('date')[[pa, pb]].sum(); n = df.groupby('date').size()
    a = g[pa].values; b = g[pb].values; nn = n.values.astype(float)
    D = len(a); res = np.empty(B)
    for t in range(B):
        k = rng.integers(0, D, D)
        res[t] = (a[k].sum() - b[k].sum()) / (nn[k].sum() * STAKE) * 100
    return round(float(np.percentile(res, 2.5)), 2), round(float(np.percentile(res, 97.5)), 2), round(float((res > 0).mean()), 3)

CON = []; BRK = []
for (pool, sch), g0 in RL.groupby(['pool', 'scheme']):
    cur = g0[g0.objective == 'hits'].set_index('rid')
    for ob in OBJ:
        g = g0[g0.objective == ob].set_index('rid')
        g = g.join(cur[['hit', 'pay', 'zero']].rename(columns=lambda q: 'cur_' + q))
        a = met(g.hit.values, g.pay.values, g.zero.values); b = met(g.base_hit.values, g.base_pay.values, g.base_zero.values)
        cc = met(g.cur_hit.values, g.cur_pay.values, g.cur_zero.values)
        lo, hi, pp = boot_diff(g.reset_index(), 'pay', 'cur_pay'); lo2, hi2, pp2 = boot_diff(g.reset_index(), 'pay', 'base_pay')
        sels = SEL[(SEL.pool == pool) & (SEL.scheme == sch) & (SEL.objective == ob)]
        CON.append(dict(pool=pool, scheme=sch, objective=ob, span=f'{g.half.min()}〜{g.half.max()}', cuts=len(sels), **a,
                        d_hits_vs_cur=a['hits'] - cc['hits'], d_roi_vs_cur=round(a['roi'] - cc['roi'], 2), d_zero_vs_cur=a['zero'] - cc['zero'],
                        roi_diff_vs_cur_ci95=f'[{lo}, {hi}]', p_boot_gt0_vs_cur=pp,
                        base_hits=b['hits'], base_roi=b['roi'], base_zero=b['zero'],
                        d_hits_vs_base=a['hits'] - b['hits'], d_roi_vs_base=round(a['roi'] - b['roi'], 2), d_zero_vs_base=a['zero'] - b['zero'],
                        roi_diff_vs_base_ci95=f'[{lo2}, {hi2}]',
                        n_distinct_selected=sels.selected.nunique(), selected_seq=' → '.join(sels.selected.str.replace('baseline_H_prev_all3', 'base')),
                        n_roi_leaning_cuts=int(sels.roi_leaning_in_sel.sum()),
                        n_roi_leaning_and_eval_roi_up=int((sels.roi_leaning_in_sel & (sels.d_roi_vs_cur > 0)).sum()),
                        n_cuts_roi_up_vs_cur=int((sels.d_roi_vs_cur > 0).sum()), n_cuts_roi_down_vs_cur=int((sels.d_roi_vs_cur < 0).sum())))
        for dim in ['layer', 'band_est', 'band_off']:
            for key, gg in list(g.groupby(dim)) + [('合計', g)]:
                a = met(gg.hit.values, gg.pay.values, gg.zero.values); b = met(gg.base_hit.values, gg.base_pay.values, gg.base_zero.values)
                cc = met(gg.cur_hit.values, gg.cur_pay.values, gg.cur_zero.values)
                BRK.append(dict(pool=pool, scheme=sch, objective=ob, dim=dim, group=key, **a, cur_hits=cc['hits'], cur_roi=cc['roi'], cur_zero=cc['zero'],
                                base_hits=b['hits'], base_roi=b['roi'], base_zero=b['zero']))
CON = pd.DataFrame(CON); CON.to_csv(out('concat_forward_by_objective.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(BRK).to_csv(out('breakdown_layer_moisture.csv'), index=False, encoding='utf-8-sig')
json.dump(dict(n_candidates=NC, pool_sizes={k: len(v) for k, v in POOL.items()}, halves=HALVES,
               schemes={k: [[s[0], s[-1], e] for s, e in v] for k, v in SCHEMES.items()}, names=NAMES,
               est_nan_races=int(ALLR.m_est.isna().sum())),
          open(out('_run_info.json'), 'w'), ensure_ascii=False, indent=1)
np.savez_compressed(out('_race_option_metrics.npz'), HIT=HIT, PAY=PAY, ZERO=ZERO, LL=LL, NDCG=NDCG, INC=INC, KMOD=KMOD)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
print(CON[['pool', 'scheme', 'objective', 'span', 'hits', 'rate', 'roi', 'zero', 'd_hits_vs_cur', 'd_roi_vs_cur', 'roi_diff_vs_cur_ci95', 'd_hits_vs_base', 'd_roi_vs_base', 'base_hits', 'base_roi', 'base_zero', 'n_distinct_selected', 'n_roi_leaning_cuts', 'n_roi_leaning_and_eval_roi_up']].to_string())
print(f'[{time.time()-T0:.0f}s] done', flush=True)
