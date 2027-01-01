#!/usr/bin/env python3
"""構成A・構成B・基準H・本番アプリの2026年通し比較（入力は読むだけ、出力は out/ の新規ファイル）。
usage: analyze.py [--h-ext CSV]   # --h-ext: 11月8日以降の延長Hスコア（rid,umaban,score 列）。あれば期間P2の構成Bを再集計する。
"""
import sys, json, glob, argparse, pathlib
import numpy as np, pandas as pd
ap = argparse.ArgumentParser(); ap.add_argument('--h-ext'); ap.add_argument('--tag', default='v2'); ap.add_argument('--work', default='work2'); ap.add_argument('--dry', default='v2')
A_ = ap.parse_args()
W = pathlib.Path('/home/workdir/banma-hyo/validations/prod_full_config_2026_20270101'); VAL = W.parent
OUT = W / ('out' + (('_' + A_.tag) if A_.tag else '')); OUT.mkdir(exist_ok=True)
DRY = pathlib.Path('/home/workdir/banma-hyo/shadow_records/_dryrun/prod_full_config_2026_20270101') / A_.dry
RD = pd.read_csv(VAL / 'missed_horse_profile_20270101/race_dataset.csv'); RD = RD[(RD.date >= '2026-01-01') & (RD.date <= '2026-12-21')].copy()
RD['pays_l'] = RD.pays.map(json.loads); RD['t3'] = RD.top3set.map(lambda s: set(json.loads(s)))
INFO = RD.set_index('rid')
def bset(s): return frozenset(int(x) for x in str(s).split('-') if x.strip().isdigit())
def bstr(b): return '-'.join(map(str, sorted(b)))
def judge(rid, box):
    r = INFO.loc[rid]; box = frozenset(box)
    pay = sum(p for c, p in r.pays_l if frozenset(c) == box); hit = int(pay > 0); k = len(box & r.t3)
    return hit, float(pay), int((not hit) and (not bool(r.deadheat)) and k == 0)
# ---- H（現行＝保存値）と馬別順位
HD = pd.read_pickle(VAL / 'missed_horse_profile_20270101/horse_dataset.pkl'); HD = HD[HD.rid.isin(RD.rid)]
HR, HNAME = {}, {}
for rid, g in HD.groupby('rid'):
    g = g.sort_values(['in_box', 'model_rank', 'umaban'], ascending=[False, True, True])
    HR[rid] = {int(u): i + 1 for i, u in enumerate(g.umaban)}
    HNAME[rid] = {int(u): str(n) for u, n in zip(g.umaban, g.horse)}
if A_.h_ext:
    X = pd.read_csv(A_.h_ext); X = X[X.rid.isin(RD.rid) & (X.rid.str[:8] >= '20261108')]
    for rid, g in X.groupby('rid'):
        g = g.sort_values(['score', 'umaban'], ascending=[False, True]); HR[rid] = {int(u): i + 1 for i, u in enumerate(g.umaban)}
HBOX = {rid: frozenset(u for u, k in r.items() if k <= 3) for rid, r in HR.items()}
# H(b) 朝揃え版: leak_check のレース別BOX。馬別順位は (b) のBOX3頭を元のH順で先頭、残りは元のH順（近似）。
MA = pd.read_csv(VAL / 'leak_check_20270101/morning_align_race_level.csv', encoding='utf-8-sig')
MA = MA[(MA.model == 'H_prev_all3') & (MA.variant == 'b')].set_index('rid')
HBR = {}
for rid, r in HR.items():
    bb = bset(MA.box[rid]) if rid in MA.index else HBOX[rid]
    seq = sorted(r, key=lambda u: (u not in bb, r[u], u)); HBR[rid] = {u: i + 1 for i, u in enumerate(seq)}
HBBOX = {rid: frozenset(u for u, k in r.items() if k <= 3) for rid, r in HBR.items()}
# ---- 朝の水分（S1、無い日は前日予報）
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv', usecols=['rid'])
Z = np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz', allow_pickle=True); IDX['S1'] = Z['S1']
s1 = IDX.groupby('rid').S1.first()
RD['S1'] = RD.rid.map(s1)
RD['morn'] = RD.S1.where(RD.S1.notna(), RD.pred_prevday_moisture)
RD['morn_src'] = np.where(RD.S1.notna(), '朝S1', np.where(RD.pred_prevday_moisture.notna(), '前日予報', 'なし'))
def band(m):
    if m != m or m is None: return '不明'
    return '乾<1.8' if m < 1.8 else ('雨1.8-2.9' if m < 3.0 else '重≥3.0')
RD['band_morn'] = RD.morn.map(band)
INFO = RD.set_index('rid')
# ---- 再建スコア（Split3_Fold2026）
P = pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/phase4_scores.csv.gz')
P = P[(P.split == 'Split3_Fold2026') & P.model.isin(['NP_blend', 'P4_basebag+P3rank']) & P.rid.isin(RD.rid)]
NPR, P4SEQ = {}, {}
for (m, rid), g in P.groupby(['model', 'rid']):
    seq = list(g.sort_values(['score', 'umaban'], ascending=[False, True]).umaban.astype(int))
    if m == 'NP_blend': NPR[rid] = {u: i + 1 for i, u in enumerate(seq)}
    else: P4SEQ[rid] = seq
FIXED = set(json.load(open('/home/workdir/banma-hyo/ops/prod/fixed_horses.json'))['fixed_horses'])
def graded_box(rid):
    if rid not in P4SEQ: return None, 'p4なし'
    b = P4SEQ[rid][:3]; src = 'p4'
    for u, n in HNAME.get(rid, {}).items():
        if n in FIXED and u not in b: b = b[:2] + [u]; src = 'p4+fixed'
    return frozenset(b), src
def r1(rb, rp):
    if set(rb) != set(rp): return None
    return frozenset(sorted(rb, key=lambda u: (rb[u] + rp[u], rb[u], u))[:3])
# ---- 本番アプリと構成A（本番コードの dryrun 出力）
PR, AF = {}, {}
for d in sorted(glob.glob(str(W / A_.work / 'prod_dirs/*/races.csv'))):
    R = pd.read_csv(d); H = pd.read_csv(d.replace('races.csv', 'horses.csv')); hb = {k: g for k, g in H.groupby('race_id')}
    for r in R.itertuples():
        if not isinstance(r.box_rank_order, str) or r.box_rank_order.count('-') != 2: continue
        order = [int(x) for x in r.box_rank_order.split('-')]; g = hb[r.race_id].copy(); g['score'] = pd.to_numeric(g.score, errors='coerce')
        rk = {u: i + 1 for i, u in enumerate(order)}
        for u in g[~g.umaban.isin(order)].sort_values(['score', 'umaban'], ascending=[False, True]).umaban: rk[int(u)] = len(rk) + 1
        PR[r.race_id] = dict(rank=rk, box=frozenset(order), moist=r.moisture_model_pct, layer_prod=r.layer)
    DN = pathlib.Path(d).parent.name
    for q in pd.read_csv(DRY / 'consensus_rain_prod' / DN / 'consensus_rain_boxes.csv').itertuples():
        AF[q.race_id] = dict(box=bset(q.box), src=q.box_source, cur=bset(q.cur_box), cur_src=q.cur_box_source, layer_used=q.layer, rain=q.rain_band)
PMO = pd.Series({k: v['moist'] for k, v in PR.items()}, dtype=float)
miss = RD.morn.isna()
RD.loc[miss, 'morn_src'] = np.where(RD.loc[miss, 'rid'].map(PMO).notna(), '本番アプリ朝の水分(v2)', np.where(RD.loc[miss, 'prerace_moist'].notna(), '発走前採用値', 'なし'))
RD.loc[miss, 'morn'] = RD.loc[miss, 'rid'].map(PMO).where(RD.loc[miss, 'rid'].map(PMO).notna(), RD.loc[miss, 'prerace_moist'])
RD['band_morn'] = RD.morn.map(band); INFO = RD.set_index('rid')
def f1(prk, hrk, pbox, hbox):
    horses = sorted(set(prk) | set(hrk)); mp, mh = max(prk.values()) + 1, max(hrk.values()) + 1
    rp = {u: prk.get(u, mp) for u in horses}; rh = {u: hrk.get(u, mh) for u in horses}
    key = lambda u: (rp[u] + rh[u], rh[u], u)
    common = [u for u in horses if u in pbox and u in hbox]; rest = sorted([u for u in horses if u not in common], key=key)
    return frozenset((sorted(common, key=key) + rest)[:3])
def period(d):
    if d <= '2026-04-16': return 'P0 1月2日〜4月16日'
    if d <= '2026-05-03': return 'P0b 4月17日〜5月3日'
    if d <= '2026-11-07': return 'P1 5月4日〜11月7日'
    return 'P2 11月8日〜12月21日'
rows = []
for r in RD.itertuples():
    rec0 = None
    rid = r.rid
    if rid not in HR: continue
    rec = dict(rid=rid, date=r.date, layer=r.layer, period=period(r.date), half='前半(1〜6月)' if r.date < '2026-07-01' else '後半(7〜12月)',
               band_morn=r.band_morn, morn=r.morn, morn_src=r.morn_src, band_prerace=r.band_prerace)
    bx, notes = {}, []
    bx['H'] = bset(r.box); bx['Hb'] = HBBOX[rid]
    if HBOX[rid] != bx['H'] and not A_.h_ext: notes.append('Hbox順位不一致')
    if A_.h_ext and r.date >= '2026-11-08': bx['H'] = HBOX[rid]
    gb, gsrc = graded_box(rid) if r.layer == '重賞' else (None, '')
    npk = NPR.get(rid)
    p = PR.get(rid)
    if p: rec.update(prod_moist=p['moist'], layer_prod=p['layer_prod']); bx['PROD'] = p['box']
    a = AF.get(rid)
    if a: bx['A'] = a['box']; bx['OLD'] = a['cur']; rec.update(A_src=a['src'], OLD_src=a['cur_src'], A_layer_used=a['layer_used'])
    for tag, hrk, hbox in (('B', HR[rid], bx['H']), ('Bb', HBR[rid], bx['Hb'])):
        rain = r1(hrk, npk) if npk else None
        comp = {}
        comp['graded'] = gb if (r.layer == '重賞' and gb) else None
        comp['rain'] = rain if (r.layer != '重賞' and r.band_morn == '雨1.8-2.9' and rain) else None
        comp['dry'] = f1(p['rank'], hrk, p['box'], hbox) if (p and r.layer != '重賞' and r.band_morn == '乾<1.8') else None
        # 部品ごとの差し替え（Hから1部品ずつ）
        for k, v in comp.items(): bx[f'{tag}_only_{k}'] = v if v is not None else hbox
        full = comp['graded'] or comp['rain'] or comp['dry'] or hbox
        if p or r.layer == '重賞' or r.band_morn != '乾<1.8': bx[tag] = full   # 乾で本番アプリが無い日は作れない
        bx[f'{tag}0'] = comp['graded'] or comp['rain'] or hbox             # 乾=H（本番アプリ不要、通年で作れる）
        if tag == 'B':
            rec['B_route'] = '重賞P4' if comp['graded'] else ('雨帯合議' if comp['rain'] else ('乾F1' if comp['dry'] else ('重H' if r.band_morn == '重≥3.0' else 'H')))
            if p and r.layer != '重賞' and r.band_morn == '雨1.8-2.9' and npk: bx['B_rainprod'] = (r1(p['rank'], npk) or hbox) if set(p['rank']) == set(npk) else hbox
            if 'B_rainprod' in bx: bx['B_rainprod'] = bx['B_rainprod'] if r.layer != '重賞' else full
    if 'B' in bx and 'B_rainprod' not in bx: bx['B_rainprod'] = bx['B']
    rec['graded_src'] = gsrc; rec['notes'] = ';'.join(notes)
    for k, b in bx.items():
        if b is None: continue
        h, pp, z = judge(rid, b); rec[f'{k}_box'] = bstr(b); rec[f'{k}_hit'] = h; rec[f'{k}_pay'] = pp; rec[f'{k}_zero'] = z
    rows.append(rec)
D = pd.DataFrame(rows).sort_values('rid'); D.to_csv(OUT / 'race_level.csv', index=False)
VARS = ['A', 'OLD', 'PROD', 'B', 'Bb', 'B_rainprod', 'B0', 'Bb0', 'H', 'Hb', 'B_only_dry', 'B_only_rain', 'B_only_graded', 'Bb_only_dry', 'Bb_only_rain', 'Bb_only_graded']
def met(df, v):
    x = df[df[f'{v}_hit'].notna()] if f'{v}_hit' in df else df.iloc[0:0]
    n = len(x)
    if n == 0: return dict(races=0, hits=0, hit_rate=np.nan, roi=np.nan, zero=0)
    return dict(races=n, hits=int(x[f'{v}_hit'].sum()), hit_rate=round(100 * x[f'{v}_hit'].mean(), 2), roi=round(100 * x[f'{v}_pay'].sum() / (600 * n), 2), zero=int(x[f'{v}_zero'].sum()))
def table(df, by, name, vars_=VARS, common=None):
    out = []
    groups = [('全体', df)] + [(k, g) for k, g in df.groupby('layer')] if by is None else []
    if by is None:
        for lk, g in groups:
            x = g if common is None else g.dropna(subset=[f'{c}_hit' for c in common])
            for v in vars_: out.append(dict(group=lk, variant=v, **met(x, v)))
    else:
        for key, g0 in df.groupby(by):
            for lk, g in [('全体', g0)] + [(k, gg) for k, gg in g0.groupby('layer')]:
                x = g if common is None else g.dropna(subset=[f'{c}_hit' for c in common])
                for v in vars_: out.append(dict(**dict(zip([by] if isinstance(by, str) else by, [key] if isinstance(by, str) else key)), group=lk, variant=v, **met(x, v)))
    T = pd.DataFrame(out); T.to_csv(OUT / f'{name}.csv', index=False); return T
COMMON = ['A', 'B', 'H', 'Hb', 'PROD']
table(D, 'period', 'T1_period_layers')
table(D[D.date >= '2026-05-04'], 'period', 'T1c_period_layers_common', common=COMMON)
M = D[D.date >= '2026-05-04']
table(M, None, 'T2_from0504_all', common=COMMON)
table(M[M.period.str.startswith('P1')], 'band_morn', 'T3_P1_band', common=COMMON)
table(M[M.period.str.startswith('P2')], 'band_morn', 'T3b_P2_band', common=COMMON)
table(D, 'half', 'T4_half')
table(D[D.date >= '2026-05-04'], 'half', 'T4c_half_common', common=COMMON)
table(D, None, 'T5_fullyear_B0_H', vars_=['B0', 'Bb0', 'H', 'Hb', 'B_only_rain', 'B_only_graded'])
D.groupby(['period', 'morn_src']).size().rename('races').to_csv(OUT / 'T6_morning_source.csv')
D.groupby(['period', 'B_route']).size().rename('races').to_csv(OUT / 'T7_B_route.csv')
if 'A_src' in D: D.groupby(['period', 'A_src']).size().rename('races').to_csv(OUT / 'T8_A_source.csv')
print('rows', len(D)); print(D.groupby('period').size().to_dict())
