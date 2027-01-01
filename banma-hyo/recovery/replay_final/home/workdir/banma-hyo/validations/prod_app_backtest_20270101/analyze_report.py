#!/usr/bin/env python3
import json, pathlib, itertools
import pandas as pd, numpy as np
V = pathlib.Path('/home/workdir/banma-hyo/validations/prod_app_backtest_20270101'); OUT = V / 'out'
import importlib.util
spec = importlib.util.spec_from_file_location('ab', str(V / 'analyze_build.py')); AB = importlib.util.module_from_spec(spec); spec.loader.exec_module(AB)
M = AB.metrics
SYS = ['PROD', 'PROD_P4', 'H', 'F1', 'F2', 'F3', 'F4']
LAY = ['≤3歳', '≥4歳平場', '重賞']
def mt(df, s): return M(df, hit=f'{s}_hit', pay=f'{s}_pay', zero=f'{s}_zero')
def table(df, systems=SYS, by=None, order=None):
    rows = []
    groups = [('全体', df)] if by is None else [(k, g) for k, g in df.groupby(by)]
    if order: groups = sorted(groups, key=lambda kg: order.index(kg[0]) if kg[0] in order else 99)
    for k, g in groups:
        for s in systems:
            m = mt(g, s); rows.append(dict(group=k, system=s, **m))
    return pd.DataFrame(rows)
def md(t, cols=('group', 'system', 'races', 'hits', 'hit_rate', 'roi', 'roi_ex_top3', 'zero')):
    t = t[list(cols)]
    h = '| ' + ' | '.join(cols) + ' |\n|' + '---|' * len(cols) + '\n'
    return h + '\n'.join('| ' + ' | '.join('' if (isinstance(v, float) and np.isnan(v)) else (f'{v:.2f}' if isinstance(v, float) else str(v)) for v in r) + ' |' for r in t.itertuples(index=False))
def lay_all(df, systems=SYS):
    return pd.concat([table(df, systems), table(df, systems, by='layer', order=LAY)])
def halves(df):
    ds = sorted(df.date.unique()); cut = ds[len(ds) // 2]
    return df[df.date < cut], df[df.date >= cut], ds[0], cut, ds[-1]
def winner(g, a='PROD', b='H'):
    ma, mb = mt(g, a), mt(g, b)
    if ma['races'] == 0: return '—', ma, mb
    if ma['hits'] >= mb['hits'] and ma['roi'] >= mb['roi'] and (ma['hits'], ma['roi']) != (mb['hits'], mb['roi']): w = '本番アプリ'
    elif mb['hits'] >= ma['hits'] and mb['roi'] >= ma['roi'] and (ma['hits'], ma['roi']) != (mb['hits'], mb['roi']): w = 'H_prev_all3'
    elif (ma['hits'], ma['roi']) == (mb['hits'], mb['roi']): w = '同じ'
    else: w = '割れ（' + ('的中は本番' if ma['hits'] > mb['hits'] else '的中はH' if mb['hits'] > ma['hits'] else '的中同数') + '・' + ('回収は本番' if ma['roi'] > mb['roi'] else '回収はH') + '）'
    return w, ma, mb
def wl(df, dim, order=None):
    h1, h2, *_ = halves(df)
    rows = []
    keys = order or sorted(df[dim].dropna().unique())
    for k in keys:
        g = df[df[dim] == k]
        w, ma, mb = winner(g); w1, *_ = winner(h1[h1[dim] == k]); w2, *_ = winner(h2[h2[dim] == k])
        rows.append(dict(dim=dim, key=k, races=ma['races'], prod_hits=ma['hits'], prod_roi=ma['roi'], h_hits=mb['hits'], h_roi=mb['roi'], winner=w, first_half=w1, second_half=w2,
                         reproduced=('再現' if w1 == w2 == w and w in ('本番アプリ', 'H_prev_all3') else '再現せず')))
    return pd.DataFrame(rows)
def combos(df):
    rows = []
    for ch in itertools.product(['PROD', 'H'], repeat=3):
        ass = dict(zip(LAY, ch)); g = df.copy()
        for c in ['hit', 'pay', 'zero']: g[f'C_{c}'] = [r[f'{ass[r.layer]}_{c}'] for _, r in g.iterrows()]
        m = M(g, hit='C_hit', pay='C_pay', zero='C_zero'); h1, h2, *_ = halves(g)
        m1 = M(h1, hit='C_hit', pay='C_pay', zero='C_zero'); m2 = M(h2, hit='C_hit', pay='C_pay', zero='C_zero')
        rows.append(dict(assign='/'.join(f'{l}={"本番" if ass[l]=="PROD" else "H"}' for l in LAY), **{k: m[k] for k in ['races', 'hits', 'roi', 'roi_ex_top3', 'zero']},
                         h1_hits=m1['hits'], h1_roi=m1['roi'], h2_hits=m2['hits'], h2_roi=m2['roi']))
    return pd.DataFrame(rows)
def judge_sys(df, systems=('PROD', 'PROD_P4', 'F1', 'F2', 'F3', 'F4')):
    h1, h2, a, cut, b = halves(df); base = mt(df, 'H'); b1 = mt(h1, 'H'); b2 = mt(h2, 'H')
    rows = []
    for s in systems:
        m = mt(df, s); m1 = mt(h1, s); m2 = mt(h2, s)
        j = '本命' if (m['hits'] >= base['hits'] and m['roi'] >= base['roi']) else '回収率改善のみ' if m['roi'] > base['roi'] else '的中のみ上' if m['hits'] > base['hits'] else '不採用'
        rep = '両半期とも両方基準以上' if (m1['hits'] >= b1['hits'] and m1['roi'] >= b1['roi'] and m2['hits'] >= b2['hits'] and m2['roi'] >= b2['roi']) else '再現せず'
        rows.append(dict(system=s, hits=m['hits'], roi=m['roi'], roi_ex_top3=m['roi_ex_top3'], zero=m['zero'], H_hits=base['hits'], H_roi=base['roi'], judge=j,
                         h1=f"{m1['hits']}/{m1['roi']}% (H {b1['hits']}/{b1['roi']}%)", h2=f"{m2['hits']}/{m2['roi']}% (H {b2['hits']}/{b2['roi']}%)", halves=rep))
    return pd.DataFrame(rows)

if __name__ == '__main__':
    A = pd.read_csv(OUT / 'race_level_asis.csv'); Fo = pd.read_csv(OUT / 'race_level_forced.csv')
    A['model_kind'] = A.model_kind.fillna('')
    first_model = A[A.model_kind != ''].date.min()
    MAIN = A[A.date >= first_model].copy()
    res = {}
    out = []
    out.append(f'## main period asis: {MAIN.date.min()}〜{MAIN.date.max()} races={len(MAIN)} days={MAIN.date.nunique()} (model_kind empty before {first_model}: {len(A[A.date < first_model])}R)')
    out.append(f"model_kind counts in MAIN: {MAIN.model_kind.value_counts().to_dict()}  h_box_mismatch: {int(MAIN.get('h_box_mismatch', pd.Series(dtype=float)).fillna(0).sum())}")
    t = lay_all(MAIN); t.to_csv(OUT / 'T1_main_layers.csv', index=False); out.append('### T1 main overall+layer\n' + md(t))
    h1, h2, a, cut, b = halves(MAIN); out.append(f'halves: {a}〜(<{cut}) / {cut}〜{b}  n={len(h1)}/{len(h2)}')
    t = pd.concat([lay_all(h1).assign(half='前半'), lay_all(h2).assign(half='後半')]); t.to_csv(OUT / 'T2_halves.csv', index=False)
    out.append('### T2 halves (overall only)\n' + md(t[t.group == '全体'], cols=('half', 'system', 'races', 'hits', 'hit_rate', 'roi', 'roi_ex_top3', 'zero')))
    out.append('### T2b halves by layer PROD/H\n' + md(t[t.system.isin(['PROD', 'H']) & (t.group != '全体')], cols=('half', 'group', 'system', 'races', 'hits', 'roi', 'roi_ex_top3', 'zero')))
    S = A[(A.date >= '2026-11-14') & (A.date <= '2026-12-21')]
    t = lay_all(S); t.to_csv(OUT / 'T3_1114_1221_asis.csv', index=False); out.append(f'### T3 11/14-12/21 asis n={len(S)}\n' + md(t))
    Fm = Fo[(Fo.date >= '2026-11-08') & (Fo.date <= '2026-12-21')].copy(); Fm['model_kind'] = Fm.model_kind.fillna('')
    t = lay_all(Fm); t.to_csv(OUT / 'T3b_forced_1108_1221.csv', index=False); out.append(f'### T3b forced 11/08-12/21 n={len(Fm)} days={Fm.date.nunique()}\n' + md(t))
    Fs = Fm[Fm.date >= '2026-11-14']; t = lay_all(Fs); t.to_csv(OUT / 'T3c_forced_1114_1221.csv', index=False); out.append(f'### T3c forced 11/14-12/21 n={len(Fs)}\n' + md(t))
    Am = A[(A.date >= '2026-11-08') & (A.date <= '2026-12-21')]; out.append(f'### asis 11/08-12/21 same races n={len(Am)}\n' + md(lay_all(Am)))
    t = table(MAIN, ['PROD', 'H'], by='month'); t.to_csv(OUT / 'T4_month.csv', index=False); out.append('### T4 month\n' + md(t))
    t = table(MAIN, ['PROD', 'H', 'F1', 'F2', 'F3', 'F4'], by='band', order=['乾<1.8', '雨1.8-2.9', '重≥3.0']); t.to_csv(OUT / 'T5_band.csv', index=False); out.append('### T5 band\n' + md(t))
    W = pd.concat([wl(MAIN, 'layer', LAY), wl(MAIN, 'band', ['乾<1.8', '雨1.8-2.9', '重≥3.0']), wl(MAIN, 'month')]); W.to_csv(OUT / 'T6_winloss.csv', index=False)
    out.append('### T6 win/loss\n' + md(W, cols=tuple(W.columns)))
    MAIN['lb'] = MAIN.layer + '×' + MAIN.band.astype(str)
    W2 = wl(MAIN, 'lb'); W2.to_csv(OUT / 'T6b_winloss_layer_band.csv', index=False); out.append('### T6b layer×band\n' + md(W2, cols=tuple(W2.columns)))
    C = combos(MAIN); C.to_csv(OUT / 'T7_layer_combos_posthoc.csv', index=False); out.append('### T7 layer combos (事後)\n' + md(C, cols=tuple(C.columns)))
    J = judge_sys(MAIN); J.to_csv(OUT / 'T8_judgement_main.csv', index=False); out.append('### T8 judgement main\n' + md(J, cols=tuple(J.columns)))
    J2 = judge_sys(Fm); J2.to_csv(OUT / 'T8b_judgement_forced.csv', index=False); out.append('### T8b judgement forced 11/08-12/21\n' + md(J2, cols=tuple(J2.columns)))
    # P4 availability
    g = MAIN[MAIN.layer == '重賞']; out.append(f"graded races main: {len(g)}, P4 available: {int(g.p4_available.fillna(0).sum())}")
    # agreement of top3 sets
    for nm, d in [('MAIN', MAIN), ('forced', Fm), ('asis_1114_1221', S)]:
        ag = (d.PROD_box == d.H_box); out.append(f"BOX一致 {nm}: {ag.mean()*100:.1f}% ; by layer {d.assign(ag=ag).groupby('layer').ag.mean().round(3).to_dict()}")
    (OUT / 'summary_tables.md').write_text('\n\n'.join(out))
    print('\n\n'.join(out))
