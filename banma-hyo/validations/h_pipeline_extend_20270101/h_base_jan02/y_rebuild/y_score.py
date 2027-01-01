#!/usr/bin/env python3
"""≤3歳 H_prev_all3 の作り直し: 特徴量照合（11月7日以前）→ 凍結前の各行の元モデルで前走体重版を採点 → 候補との比較 → 1月2日（model 929）。"""
import sys, json, collections, unicodedata
import numpy as np, pandas as pd
B = '/workspace/banma-hyo/validations/h_pipeline_extend_20270101/h_base_jan02/y_rebuild'; A4 = '/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'
sys.path.insert(0, A4); import age4flat_daily as AD
AM = '/workspace/banma_age_models/outputs'
a = np.load(f'{AM}/horse_arrays.npz'); idx = pd.read_csv(f'{AM}/horse_index.csv')
Z = np.load(f'{B}/_wf_models.npz', allow_pickle=True); P2 = {k: Z[k] for k in Z.files}
HR = json.load(open(f'{B}/horse_rows_ext_y.json'))['rows']
hr = {(r['rid'], int(r['u'])): r for r in HR}
LOWJ = {'中山直樹', '松本秀克', '村上章', '中山直', '松本秀'}
# ---- A1: X29 照合
X29n = np.array([[np.nan if v is None else v for v in hr[(r, int(u))]['x']] for r, u in zip(idx.rid, idx.u)], float)
eqA1 = np.isclose(np.nan_to_num(X29n, nan=-9e9), np.nan_to_num(a['X29'], nan=-9e9), rtol=0, atol=1e-9).all(1)
print('A1 X29 rows equal', int(eqA1.sum()), '/', len(eqA1), flush=True)
# ---- extras（01_build_dataset.py と同じ規則）
CAN = json.load(open(f'{B}/canonical_races_ext_y.json'))
U = json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json')); have = {r['rid'] for r in U}
for r in CAN:
    if r['race_id'] in have or r['date'] < '2026-11-08': continue
    hs = [dict(no=int(e['umaban']), key=AD.N(e['name']) + '|' + str(e['birth_date']), age=int(e['age']), starter=True, finish=e['finish'],
               status={'finished': 'finished', '競走中止': 'did_not_finish', '失格': 'disqualified', 'card': 'card'}[e['status']]) for e in r['entries']]
    ct, cv, _ = AD.parse_class(r['name']); U.append(dict(rid=r['race_id'], date=r['date'], ctype=ct, cval=cv, horses=hs))
hist = collections.defaultdict(list); chist = {}; ext = {}; byd = collections.defaultdict(list)
for r in U: byd[r['date']].append(r)
for d in sorted(byd):
    pend = []
    for race in byd[d]:
        st = [h for h in race['horses'] if h.get('starter')]
        for h in st:
            H = hist[h['key']]; last = H[-1] if H else None
            fl = last['nf'] if last and last['nf'] is not None else None
            t3 = 0
            for x in reversed(H):
                if x['top3']: t3 += 1
                else: break
            pc = chist.get(h['key']); cu = cd = None
            if pc and race.get('ctype') and pc[1] == race.get('ctype') and pc[2] is not None and race.get('cval') is not None:
                cu, cd = (1.0, 0.0) if race['cval'] < pc[2] else ((0.0, 1.0) if race['cval'] > pc[2] else (0.0, 0.0))
            ext[(race['rid'], int(h['no']))] = dict(form_last1=fl, top3_streak=float(t3), class_up=cu, class_down=cd)
        pend.append((race, st))
    for race, st in pend:
        n = max(len(st), 1)
        for h in st:
            if h.get('status') == 'card': continue
            dnf = h.get('status') in ('did_not_finish', 'disqualified') or h.get('finish') is None; fin = None if dnf else h['finish']
            nf = None if dnf else ((n - fin) / (n - 1) if n > 1 else 1.0)
            hist[h['key']].append(dict(nf=nf, top3=(not dnf) and fin <= 3)); chist[h['key']] = (d, race.get('ctype'), race.get('cval'))
def xex_rows(keys):
    rows = []
    for (rid, u) in keys:
        r = hr[(rid, u)]; x = [np.nan if v is None else v for v in r['x']]; e = ext.get((rid, u), {})
        fl = e.get('form_last1'); fs = (fl - x[17]) if (fl is not None and not np.isnan(x[17])) else None
        cu = e.get('class_up'); m = r['m']; wx = None if cu is None else (1.0 if (m is not None and m >= 1.8 and cu == 1.0) else 0.0)
        rows.append([fl, fs, e.get('top3_streak', 0.0), cu, e.get('class_down'), wx, None])
    X = np.array([[np.nan if v is None else float(v) for v in rr] for rr in rows], float)
    # sled_rel_band（レース内・年齢帯別平均との差）: レース全体の行から計算
    byr = collections.defaultdict(list)
    for i, (rid, u) in enumerate(keys): byr[rid].append(i)
    for rid, ii in byr.items():
        allu = [rr for rr in HR_by_rid[rid]]; bands = collections.defaultdict(list)
        for rr in allu:
            ag, sl = rr['x'][3], rr['x'][1]
            b = 'unk' if ag is None else ('Y' if ag <= 3 else 'O')
            if sl is not None: bands[b].append(sl)
        mean = {b: float(np.mean(v)) for b, v in bands.items() if v}
        for i in ii:
            xr = hr[keys[i]]['x']; ag, sl = xr[3], xr[1]; b = 'unk' if ag is None else ('Y' if ag <= 3 else 'O')
            X[i, 6] = (sl - mean[b]) if (b in mean and sl is not None) else np.nan
    return X
HR_by_rid = collections.defaultdict(list)
for r in HR: HR_by_rid[r['rid']].append(r)
keys_old = [(r, int(u)) for r, u in zip(idx.rid, idx.u)]
Xex_n = xex_rows(keys_old)
eqA2 = np.isclose(np.nan_to_num(Xex_n, nan=-9e9), np.nan_to_num(a['Xex'], nan=-9e9), rtol=0, atol=1e-9).all(1)
print('A2 Xex rows equal', int(eqA2.sum()), '/', len(eqA2), 'per col', [int(np.isclose(np.nan_to_num(Xex_n[:, j], nan=-9e9), np.nan_to_num(a['Xex'][:, j], nan=-9e9)).sum()) for j in range(7)], flush=True)
# ---- 前走体重（前の開催日の公式馬体重。同じ馬の、当日より前で最後に体重がある出走）
KEY = lambda e: unicodedata.normalize('NFKC', str(e['name'])) + '|' + str(e['birth_date'])
bwh = collections.defaultdict(list)
for r in CAN:
    for e in r['entries']:
        if e.get('body_weight'): bwh[KEY(e)].append((r['date'], float(e['body_weight'])))
for k in bwh: bwh[k].sort()
KM = {(r['race_id'], int(e['umaban'])): KEY(e) for r in CAN for e in r['entries']}
JK = {(r['race_id'], int(e['umaban'])): e['jockey'] for r in CAN for e in r['entries']}
DT = {r['race_id']: r['date'] for r in CAN}
def prevw(rid, u):
    L = bwh.get(KM[(rid, u)], []); d = DT[rid]; v = [w for dd, w in L if dd < d]; return v[-1] if v else np.nan
def design(keys, X29, Xex):
    X = np.hstack([X29, Xex]).copy(); pw = np.array([prevw(r, u) for r, u in keys])
    X[:, 2] = pw; X[:, 13] = X[:, 0] * pw; X[:, 15] = pw * X[:, 1]; return X
def apply(m, x):
    hi = P2['kind'][m] == 'hi'; w = 72 if hi else 36; xx = np.concatenate([x, x]) if hi else x
    mu = P2['mu'][m, :w]; sd = np.maximum(P2['sd'][m, :w], 1e-9); b = P2['b'][m]
    return b[0] + (b[1:w + 1] * ((np.where(np.isnan(xx), mu, xx) - mu) / sd)).sum()
def finalize(df):
    df = df.copy(); df['pen'] = np.where(df.mem == 1, 0.0, 0.05 * np.minimum(np.nan_to_num(df.hs, nan=0.0), 3.0))
    df['s0'] = np.maximum(df.raw, 0.001) - df.pen; df['lowj'] = df.jockey.isin(LOWJ) & (df.mem == 0)
    sd = df.groupby('rid').s0.transform(lambda s: float(np.std(s))); df['score'] = df.s0 - np.where(df.lowj, 0.05 * sd, 0.0)
    ib = {}; rk = {}
    for r_, g in df.groupby('rid', sort=False):
        o = g.sort_values(['score', 'umaban'], ascending=[False, True]); order = list(o.umaban[o.mem == 1]) + list(o.umaban[o.mem != 1])
        for i, u in enumerate(order): rk[(r_, u)] = i + 1; ib[(r_, u)] = int(i < 3)
    df['rank'] = [rk[(a_, b_)] for a_, b_ in zip(df.rid, df.umaban)]; df['in_box'] = [ib[(a_, b_)] for a_, b_ in zip(df.rid, df.umaban)]; return df
sel = np.where(P2['model_of_row'] >= 0)[0]
XH = design([keys_old[i] for i in sel], X29n[sel], Xex_n[sel])
raw = np.array([apply(int(P2['model_of_row'][i]), XH[k]) for k, i in enumerate(sel)])
raw_same = P2['raw'][sel]
df = pd.DataFrame(dict(rid=idx.rid.values[sel], date=idx.date.values[sel], umaban=idx.u.values[sel].astype(int), raw=raw, raw_sameday_bw=raw_same, mem=a['mem'][sel], hs=a['X29'][sel, 24],
                       jockey=[JK[(r, int(u))] for r, u in zip(idx.rid.values[sel], idx.u.values[sel])], model=P2['model_of_row'][sel]))
df = finalize(df); df.to_csv(f'{B}/h_prev_y_rebuilt_le_20261107.csv', index=False)
print('rebuilt Y rows', len(df), 'races', df.rid.nunique(), 'prev-weight missing', int(np.isnan(XH[:, 2]).sum()), flush=True)
# ---- 候補との比較（BOX 一致）
box = df[df.in_box == 1].groupby('rid').umaban.apply(lambda s: '-'.join(map(str, sorted(s))))
KR = pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv').set_index('rid')
KF = pd.read_csv('/workspace/banma_band_winner_profiles/prevday_v2/kit/frozen/races.csv')
res = {}
pb = KR.prod_box.reindex(box.index).astype(str).str.replace(r'[^0-9]+', '-', regex=True).map(lambda s: '-'.join(sorted(s.strip('-').split('-'), key=int)) if s and s != 'nan' else '')
res['kit_prod_box'] = dict(races=int(pb.ne('').sum()), box_agree=int((pb == box).sum()))
# 同じ行で当日体重版（B_cur の raw＝Y__B_cur とビット一致）に同じ仕上げをかけたBOX
df2 = finalize(df.assign(raw=df.raw_sameday_bw)); box2 = df2[df2.in_box == 1].groupby('rid').umaban.apply(lambda s: '-'.join(map(str, sorted(s))))
res['sameday_bw_same_finish'] = dict(races=len(box2), box_agree_vs_rebuilt=int((box2 == box).sum()), box_agree_vs_kit_prod=int((box2 == pb).sum()))
import glob
for f in sorted(glob.glob('/workspace/banma_exp_age3_heavy_prevday/outputs/raw_H_PREV*_h3.0.npy')):
    rr = np.load(f)
    if len(rr) != len(idx): res[f.split('/')[-1]] = f'len {len(rr)} != {len(idx)}'; continue
    d3 = finalize(df.assign(raw=rr[sel])); b3 = d3[d3.in_box == 1].groupby('rid').umaban.apply(lambda s: '-'.join(map(str, sorted(s))))
    res[f.split('/')[-1]] = dict(box_agree_vs_rebuilt=int((b3 == box).sum()), box_agree_vs_kit_prod=int((b3 == pb).sum()), races=len(b3))
print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
json.dump(dict(A1=f'{int(eqA1.sum())}/{len(eqA1)}', A2=f'{int(eqA2.sum())}/{len(eqA2)}', cand=res), open(f'{B}/y_checks.json', 'w'), ensure_ascii=False, indent=1)
# ---- 1月2日（朝の水分 MORN=2.9 → 雨 model 929）。未検証出力
jk = [(r['rid'], int(r['u'])) for r in HR if r['d'] == '2027-01-02']
lay = {r['race_id']: r.get('layer_card') for r in CAN if r['date'] == '2027-01-02'}
jk = [k for k in jk if lay[k[0]] == 'Y']
X29j = np.array([[np.nan if v is None else v for v in hr[k]['x']] for k in jk], float); Xexj = xex_rows(jk); XHj = design(jk, X29j, Xexj)
MORN = 2.9; mk = 'hi' if MORN >= 3.0 else ('r' if MORN >= 1.8 else 'n'); mid = {'n': 926, 'r': 929, 'hi': 863}[mk]
rawj = np.array([apply(mid, XHj[i]) for i in range(len(jk))])
dj = finalize(pd.DataFrame(dict(rid=[k[0] for k in jk], umaban=[k[1] for k in jk], raw=rawj, mem=[hr[k]['mem'] for k in jk], hs=X29j[:, 24], jockey=[JK[k] for k in jk], model=mid)))
dj['est_moist'] = X29j[:, 0]; dj['prev_bw'] = XHj[:, 2]
dj.to_csv(f'{B}/h_prev_y_20270102_UNVERIFIED.csv', index=False)
print('Jan2 Y', dj.rid.nunique(), 'races', len(dj), 'rows; prev_bw missing', int(dj.prev_bw.isna().sum()), 'est_moist', sorted(set(dj.est_moist)))
print(dj[dj.in_box == 1].groupby('rid').umaban.apply(lambda s: '-'.join(map(str, sorted(s)))).to_dict())
