#!/usr/bin/env python3
"""B1＋乾馬場対戦歴の前向き検証（保存済みBOXの再集計のみ・学習/再推論なし）。
既存ファイルは読み取りのみ。出力は forward_check_b1_h2h_20270101/ のみ（既存名は上書きしない）。"""
import os, ast, pickle, json
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = os.path.join(V, 'forward_check_b1_h2h_20270101')

def opath(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        i = 2
        while os.path.exists(os.path.join(OUT, f'run{i}_{name}')):
            i += 1
        p = os.path.join(OUT, f'run{i}_{name}')
    return p

base = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv', encoding='utf-8-sig')
rl = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv', encoding='utf-8-sig')
assert (base.rid.values == rl.rid.values).all()
base['year'] = base.date.str[:4].astype(int)
mon = base.date.str[5:7].astype(int)
base['half'] = base.year.astype(str) + 'H' + ((mon > 6) + 1).astype(str)
PAYS = [ast.literal_eval(s) for s in rl.pays]
TOP3 = [set(int(x) for x in str(s).split('-')) for s in rl.placed]
DEAD = [len(p) >= 2 for p in PAYS]
N = len(base)

def norm_box(b):
    s = str(b).strip()
    return tuple(sorted(int(x) for x in s.replace(',', '-').split('-') if x != ''))

def eval_box(bx, i):
    bs = set(bx); hit, pay = 0, 0.0
    for combo, amt in PAYS[i]:
        if set(combo) == bs:
            hit = 1; pay += amt
    k = len(bs & TOP3[i])
    zero = int(k == 0) if not (DEAD[i] and hit == 0) else 0
    return hit, pay, zero

BB = [norm_box(x) for x in base.box]
BOXEVAL = {}
def box_outcomes(boxes):
    h = np.zeros(N); p = np.zeros(N); z = np.zeros(N)
    for i, bx in enumerate(boxes):
        key = (i, bx)
        if key not in BOXEVAL:
            BOXEVAL[key] = eval_box(bx, i)
        h[i], p[i], z[i] = BOXEVAL[key]
    return h, p, z

BH, BP, BZ = box_outcomes(BB)
assert (BH == base.hit.values).all() and np.allclose(BP, base.pay.values) and (BZ == base.zero.values).all()

layer = base.layer.values; band = base.band.values; half = base.half.values
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
BANDS = ['乾<1.8', '雨1.8-2.9', '重≥3.0']
PARTS = [('全体', np.ones(N, bool))] + [('層:' + L, layer == L) for L in LAYERS] + [('水分帯:' + b, band == b) for b in BANDS] + \
        [(f'{L}|{b}', (layer == L) & (band == b)) for L in LAYERS for b in BANDS]
PN = [p[0] for p in PARTS]; PM = [p[1] for p in PARTS]

# ---------- 候補BOXの読み込み ----------
def load_wide(path, exclude_prefix):
    d = pd.read_csv(path, encoding='utf-8-sig')
    assert (d.rid.values == base.rid.values).all()
    out = {}
    for c in sorted(set(c.split('__', 1)[1] for c in d.columns if c.startswith('box__'))):
        if any(c.startswith(x) for x in exclude_prefix):
            continue
        out[c] = [norm_box(x) for x in d[f'box__{c}']]
    return out

A_BOX = load_wide(f'{V}/continuous_moisture_feature_20261228/race_boxes_by_candidate.csv', ['A_H_prev_all3'])
C_BOX = load_wide(f'{V}/moisture_planC_deep_dive_20261228/race_boxes_by_candidate.csv', ['baseline_H_prev_all3'])
hc = pickle.load(open(f'{V}/h2h_feature_trial_20261228/_eval_cache.pkl', 'rb'))
B_BOX = {}
for key, d in hc.items():
    feat, w, gate = key
    if (d.rid.values != base.rid.values).any():
        d = d.set_index('rid').loc[base.rid].reset_index()
    B_BOX[f'{feat}|w={w}|gate={gate or "none"}'] = [norm_box(x) for x in d.box]
print('A variants', len(A_BOX), 'B variants', len(B_BOX), 'C variants', len(C_BOX))

def changed(boxes):
    return np.array([a != b for a, b in zip(boxes, BB)])

# ---------- 構成の生成 ----------
# 構成 = dict(a=(name,part) or None, b=..., c=...) ; 優先順位 A → B で上書き → C で上書き
def build(cfg, src):
    boxes = list(BB)
    for slot in ['a', 'b', 'c']:
        if cfg.get(slot) is None:
            continue
        name, part = cfg[slot]
        m = PM[PN.index(part)]
        bx = src[slot][name]
        for i in np.where(m)[0]:
            boxes[i] = bx[i]
    return boxes

SRC = dict(a=A_BOX, b=B_BOX, c=C_BOX)

def outcomes_cfg(cfg):
    return box_outcomes(build(cfg, SRC))

# ---------- 12月28日の固定構成の再現 ----------
A_FIX = dict(a=('B1_band4_features', '全体'))
BKEY = "combo_rank_margin|w=(('≤3歳', 0.2), ('≥4歳平場', 0.1), ('重賞', 0.0))|gate=none"
assert BKEY in B_BOX, BKEY
B_FIX = dict(b=(BKEY, '水分帯:乾<1.8'))
AB_FIX = dict(a=('B1_band4_features', '全体'), b=(BKEY, '水分帯:乾<1.8'))
ABC_FIX = dict(a=('B1_band4_features', '全体'), b=(BKEY, '水分帯:乾<1.8'), c=('ramp_off_m01.8_m12.2', '水分帯:雨1.8-2.9'))
FIXED = {'基準': {}, 'A: B1全体': A_FIX, 'B: 対戦歴 乾のみ': B_FIX, 'A+B': AB_FIX, 'A+B+C': ABC_FIX}
FO = {k: outcomes_cfg(v) for k, v in FIXED.items()}
repro = {k: (int(v[0].sum()), round(v[1].sum() / (600 * N) * 100, 2), int(v[2].sum())) for k, v in FO.items()}
print('reproduction', repro)
assert repro['基準'] == (456, 89.21, 691)
assert repro['A: B1全体'] == (471, 91.82, 686)
assert repro['B: 対戦歴 乾のみ'] == (473, 91.18, 663)
assert repro['A+B'] == (480, 93.36, 655)
assert repro['A+B+C'] == (484, 93.84, 656)

# ---------- 前向き選択 ----------
HALVES = ['2024H1', '2024H2', '2025H1', '2025H2', '2026H1', '2026H2']
order = ['2023H1', '2023H2'] + HALVES

def slot_options(slot, boxes_dict):
    """各選択肢の (ラベル, 差し替え後の hit/pay/zero, 差し替え範囲index, 候補index)"""
    opts = []
    names = sorted(boxes_dict)
    cache = {n: box_outcomes(boxes_dict[n]) for n in names}
    for n in names:
        h, p, z = cache[n]
        for pi, (pn, pm) in enumerate(PARTS):
            if not (changed(boxes_dict[n]) & pm).any():
                continue
            opts.append(dict(name=n, part=pn, pi=pi, h=np.where(pm, h, BH), p=np.where(pm, p, BP), z=np.where(pm, z, BZ)))
    return opts

AO = slot_options('a', A_BOX)
BO = slot_options('b', B_BOX)
CO = slot_options('c', C_BOX)
print('options A', len(AO), 'B', len(BO), 'C', len(CO))

def select(cands, mask, rule):
    """cands: list of dict(h,p,z,label,k). 前期間 mask で選ぶ。"""
    n = mask.sum()
    bh = BH[mask].sum(); bp = BP[mask].sum()
    best = None
    for c in cands:
        h = c['h'][mask].sum(); p = c['p'][mask].sum(); z = c['z'][mask].sum()
        dh = h - bh; dp = p - bp
        if rule == 'R1':
            ok = dh >= 0 and dp >= -1e-9 and not (dh == 0 and abs(dp) < 1e-9)
            key = (dh, dp, -z, -c['k'])
        elif rule == 'R2':
            ok = dh >= 0 and not (dh == 0 and abs(dp) < 1e-9)
            key = (dp, dh, -z, -c['k'])
        elif rule == 'R3':
            score = dh / n + (dp / (600 * n) * 100) / 100
            ok = score > 0
            key = (score, dh, -z, -c['k'])
        if not ok:
            continue
        if best is None or key > best[0] or (key == best[0] and c['label'] < best[1]['label']):
            best = (key, c)
    if best is None:
        return None
    return best[1]

# AB 組み合わせ候補を行列で作る（前期間ごとに評価）
# combo outcome = A_out + maskB*(B_out - A_out)
def ab_candidates_eval(mask):
    """全 AB 組み合わせの前期間集計を返す"""
    n = mask.sum()
    A_list = [dict(h=BH, p=BP, z=BZ, name=None, part=None, pi=None)] + AO
    B_list = [dict(h=BH, p=BP, z=BZ, name=None, part=None, pi=None)] + BO
    # A側
    Ah = np.stack([a['h'] for a in A_list]); Ap = np.stack([a['p'] for a in A_list]); Az = np.stack([a['z'] for a in A_list])
    res = []
    # Bなし
    res.append(dict(bh_none=True))
    out = []
    for ai, a in enumerate(A_list):
        out.append(dict(ai=ai, bi=0, h=Ah[ai], p=Ap[ai], z=Az[ai]))
    # B の範囲ごとに
    for pi in range(len(PARTS)):
        bis = [j + 1 for j, b in enumerate(BO) if b['pi'] == pi]
        if not bis:
            continue
        m = PM[pi] & mask
        # sum over m of A outcomes
        sAh = Ah[:, m].sum(1); sAp = Ap[:, m].sum(1); sAz = Az[:, m].sum(1)
        tAh = Ah[:, mask].sum(1); tAp = Ap[:, mask].sum(1); tAz = Az[:, mask].sum(1)
        for bi in bis:
            b = BO[bi - 1]
            bmh = b['h'][m].sum(); bmp = b['p'][m].sum(); bmz = b['z'][m].sum()
            H = tAh - sAh + bmh; P = tAp - sAp + bmp; Z = tAz - sAz + bmz
            for ai in range(len(A_list)):
                out.append(dict(ai=ai, bi=bi, H=H[ai], P=P[ai], Z=Z[ai], n=n))
    return A_list, B_list, out

def label_cfg(cfg):
    parts = []
    for s, nm in [('a', 'A'), ('b', 'B'), ('c', 'C')]:
        if cfg.get(s):
            parts.append(f"{nm}={cfg[s][0]}@{cfg[s][1]}")
    return ' + '.join(parts) if parts else '基準のまま'

sel_rows = []
FWD = {r: {h: None for h in HALVES} for r in ['R1', 'R2', 'R3']}
FWD_ABC = {h: None for h in HALVES}
fwd_out = {r: dict(h=BH.copy(), p=BP.copy(), z=BZ.copy()) for r in ['R1', 'R2', 'R3']}
fwdabc_out = dict(h=BH.copy(), p=BP.copy(), z=BZ.copy())
fwd_boxes = {r: list(BB) for r in ['R1', 'R2', 'R3']}

for th in HALVES:
    prior = np.isin(half, order[:order.index(th)])
    test = half == th
    A_list, B_list, combos = ab_candidates_eval(prior)
    bh = BH[prior].sum(); bp = BP[prior].sum(); bz = BZ[prior].sum(); n = prior.sum()
    cands = []
    for c in combos:
        a = A_list[c['ai']]; b = B_list[c['bi']]
        cfg = {}
        if a['name'] is not None: cfg['a'] = (a['name'], a['part'])
        if b['name'] is not None: cfg['b'] = (b['name'], b['part'])
        if 'H' in c:
            H, P, Z = c['H'], c['P'], c['Z']
        else:
            H, P, Z = c['h'][prior].sum(), c['p'][prior].sum(), c['z'][prior].sum()
        k = int(bool(cfg.get('a'))) + int(bool(cfg.get('b')))
        cands.append(dict(cfg=cfg, label=label_cfg(cfg), k=k, H=H, P=P, Z=Z,
                          h=None))
    # select 用に配列の代わりに前期間合計を使う
    def select_sums(cands, rule):
        best = None
        for c in cands:
            dh = c['H'] - bh; dp = c['P'] - bp
            if c['k'] == 0:
                continue
            if rule == 'R1':
                ok = dh >= 0 and dp >= -1e-9 and not (dh == 0 and abs(dp) < 1e-9)
                key = (dh, dp, -c['Z'], -c['k'])
            elif rule == 'R2':
                ok = dh >= 0 and not (dh == 0 and abs(dp) < 1e-9)
                key = (dp, dh, -c['Z'], -c['k'])
            elif rule == 'R3':
                score = dh / n + (dp / (600 * n) * 100) / 100
                ok = score > 0
                key = (score, dh, -c['Z'], -c['k'])
            if not ok:
                continue
            if best is None or key > best[0] or (key == best[0] and c['label'] < best[1]['label']):
                best = (key, c)
        return None if best is None else best[1]
    for rule in ['R1', 'R2', 'R3']:
        s = select_sums(cands, rule)
        cfg = {} if s is None else s['cfg']
        FWD[rule][th] = cfg
        bx = build(cfg, SRC)
        h, p, z = box_outcomes(bx)
        for i in np.where(test)[0]:
            fwd_out[rule]['h'][i] = h[i]; fwd_out[rule]['p'][i] = p[i]; fwd_out[rule]['z'][i] = z[i]
            fwd_boxes[rule][i] = bx[i]
        sel_rows.append(dict(test_half=th, rule=rule, space='AB組み合わせ', prior_races=int(n), choice=label_cfg(cfg),
                             prior_base_hits=bh, prior_hits=(bh if s is None else s['H']), prior_d_hits=(0 if s is None else s['H'] - bh),
                             prior_base_roi=bp / (600 * n) * 100, prior_roi=(bp if s is None else s['P']) / (600 * n) * 100,
                             prior_d_zero=(0 if s is None else s['Z'] - bz), n_candidates=len(cands)))
    # 参考: 前向きAB(R1) の上に C を足すか
    base_cfg = dict(FWD['R1'][th])
    ab_boxes = build(base_cfg, SRC)
    abh, abp, abz = box_outcomes(ab_boxes)
    best = None
    for c in CO:
        m = PM[c['pi']]
        h = np.where(m, c['h'], abh); p = np.where(m, c['p'], abp); z = np.where(m, c['z'], abz)
        H = h[prior].sum(); P = p[prior].sum(); Z = z[prior].sum()
        dh = H - bh; dp = P - bp
        if not (dh >= 0 and dp >= -1e-9):
            continue
        if H <= abh[prior].sum() and not (H == abh[prior].sum() and P > abp[prior].sum() + 1e-9):
            continue  # ABより前期間の的中が増えないなら足さない
        lab = f"C={c['name']}@{c['part']}"
        key = (H, P, -Z)
        if best is None or key > best[0] or (key == best[0] and lab < best[1]):
            best = (key, lab, (c['name'], c['part']), h, p, z)
    cfg2 = dict(base_cfg)
    if best is not None:
        cfg2['c'] = best[2]
        h, p, z = best[3], best[4], best[5]
    else:
        h, p, z = abh, abp, abz
    FWD_ABC[th] = cfg2
    for i in np.where(test)[0]:
        fwdabc_out['h'][i] = h[i]; fwdabc_out['p'][i] = p[i]; fwdabc_out['z'][i] = z[i]
    sel_rows.append(dict(test_half=th, rule='R1', space='AB+C（参考）', prior_races=int(n), choice=label_cfg(cfg2),
                         prior_base_hits=bh, prior_hits=h[prior].sum(), prior_d_hits=h[prior].sum() - bh,
                         prior_base_roi=bp / (600 * n) * 100, prior_roi=p[prior].sum() / (600 * n) * 100,
                         prior_d_zero=z[prior].sum() - bz, n_candidates=len(CO)))
    print(th, {r: label_cfg(FWD[r][th]) for r in FWD}, '| ABC:', label_cfg(cfg2), flush=True)

pd.DataFrame(sel_rows).to_csv(opath('forward_selections.csv'), index=False, encoding='utf-8-sig')

# ---------- 前向き単独（部分採用ハイブリッド全体空間から1つ選ぶ）参考 ----------
# ---------- 集計 ----------
OOS = np.isin(half, HALVES)
SERIES = {'基準': (BH, BP, BZ)}
for k, v in FO.items():
    if k != '基準':
        SERIES['固定 ' + k] = v
SERIES['前向きAB R1'] = (fwd_out['R1']['h'], fwd_out['R1']['p'], fwd_out['R1']['z'])
SERIES['前向きAB R2'] = (fwd_out['R2']['h'], fwd_out['R2']['p'], fwd_out['R2']['z'])
SERIES['前向きAB R3'] = (fwd_out['R3']['h'], fwd_out['R3']['p'], fwd_out['R3']['z'])
SERIES['前向きAB+C R1'] = (fwdabc_out['h'], fwdabc_out['p'], fwdabc_out['z'])

def metrics(s, m):
    h, p, z = s
    n = int(m.sum())
    if n == 0:
        return dict(races=0)
    return dict(races=n, hits=int(h[m].sum()), hit_rate=h[m].sum() / n * 100, roi=p[m].sum() / (600 * n) * 100, zero=int(z[m].sum()))

rows = []
periods = [(h, half == h) for h in HALVES] + [('前向き期間通算(2024年前半〜2026年後半)', OOS), ('全期間(2023年含む)', np.ones(N, bool))]
slices = [('全体', '全', np.ones(N, bool))] + [('層', L, layer == L) for L in LAYERS] + [('水分帯', b, band == b) for b in BANDS + ['水分不明']] + \
         [('層×水分帯', f'{L}|{b}', (layer == L) & (band == b)) for L in LAYERS for b in BANDS]
for pname, pm in periods:
    for st, sv, sm in slices:
        m = pm & sm
        bm = metrics(SERIES['基準'], m)
        for sname, s in SERIES.items():
            r = metrics(s, m)
            rec = dict(period=pname, slice_type=st, slice=sv, series=sname, **r)
            if r['races']:
                rec.update(base_hits=bm['hits'], base_hit_rate=bm['hit_rate'], base_roi=bm['roi'], base_zero=bm['zero'],
                           d_hits=r['hits'] - bm['hits'], d_roi=r['roi'] - bm['roi'], d_zero=r['zero'] - bm['zero'])
            rows.append(rec)
M = pd.DataFrame(rows)
M.to_csv(opath('metrics_by_half_slice.csv'), index=False, encoding='utf-8-sig')

# レース単位出力
race = base[['rid', 'date', 'half', 'layer', 'band', 'moisture']].copy()
race['base_box'] = ['-'.join(map(str, b)) for b in BB]
for sname, s in SERIES.items():
    race[f'hit|{sname}'] = s[0].astype(int); race[f'pay|{sname}'] = s[1]; race[f'zero|{sname}'] = s[2].astype(int)
for r in ['R1', 'R2', 'R3']:
    race[f'box|前向きAB {r}'] = ['-'.join(map(str, b)) for b in fwd_boxes[r]]
race.to_csv(opath('race_level_outcomes.csv'), index=False, encoding='utf-8-sig')

# ---------- 勝敗 ----------
wl = []
for sname, s in SERIES.items():
    if sname == '基準':
        continue
    rec = dict(series=sname)
    wh = dh_ = lh = 0; wr = dr = lr = 0
    for hlf in HALVES:
        m = half == hlf
        d = s[0][m].sum() - BH[m].sum(); droi = s[1][m].sum() - BP[m].sum()
        rec[f'{hlf}_d_hits'] = int(d); rec[f'{hlf}_d_roi'] = droi / (600 * m.sum()) * 100
        rec[f'{hlf}_hits_result'] = '勝' if d > 0 else ('分' if d == 0 else '負')
        rec[f'{hlf}_roi_result'] = '勝' if droi > 1e-9 else ('分' if abs(droi) < 1e-9 else '負')
        wh += d > 0; lh += d < 0; dh_ += d == 0
        wr += droi > 1e-9; lr += droi < -1e-9; dr += abs(droi) < 1e-9
    rec.update(hits_W=wh, hits_D=dh_, hits_L=lh, roi_W=wr, roi_D=dr, roi_L=lr)
    wl.append(rec)
pd.DataFrame(wl).to_csv(opath('win_loss_by_half.csv'), index=False, encoding='utf-8-sig')

# ---------- 偶然性の目安 ----------
from math import comb
def sign_p(w, l):
    n = w + l
    if n == 0:
        return np.nan
    return sum(comb(n, k) for k in range(w, n + 1)) / 2 ** n

rng = np.random.default_rng(20270101)
stats = []
for sname, s in SERIES.items():
    if sname == '基準':
        continue
    idx = np.where(OOS)[0]
    dh = s[0][idx] - BH[idx]; dp = s[1][idx] - BP[idx]
    bs_h = []; bs_r = []
    for _ in range(5000):
        j = rng.integers(0, len(idx), len(idx))
        bs_h.append(dh[j].sum()); bs_r.append(dp[j].sum())
    bs_h = np.array(bs_h); bs_r = np.array(bs_r)
    # 開催日単位ブロックブートストラップ
    days = base.date.values[idx]
    ud = np.unique(days)
    day_h = np.array([dh[days == d].sum() for d in ud]); day_p = np.array([dp[days == d].sum() for d in ud]); day_n = np.array([(days == d).sum() for d in ud])
    bl_h = []; bl_r = []
    for _ in range(5000):
        j = rng.integers(0, len(ud), len(ud))
        bl_h.append(day_h[j].sum()); bl_r.append(day_p[j].sum() / (600 * day_n[j].sum()) * 100)
    bl_h = np.array(bl_h); bl_r = np.array(bl_r)
    w = pd.DataFrame(wl).set_index('series').loc[sname]
    stats.append(dict(series=sname, oos_d_hits=int(dh.sum()), oos_d_roi=dp.sum() / (600 * len(idx)) * 100,
                      races_changed_outcome=int(((dh != 0) | (dp != 0)).sum()),
                      boot_race_d_hits_p2.5=np.percentile(bs_h, 2.5), boot_race_d_hits_p97.5=np.percentile(bs_h, 97.5),
                      boot_race_p_d_hits_le0=float((bs_h <= 0).mean()),
                      boot_day_d_hits_p2.5=np.percentile(bl_h, 2.5), boot_day_d_hits_p97.5=np.percentile(bl_h, 97.5),
                      boot_day_p_d_hits_le0=float((bl_h <= 0).mean()),
                      boot_day_d_roi_p2.5=np.percentile(bl_r, 2.5), boot_day_d_roi_p97.5=np.percentile(bl_r, 97.5),
                      boot_day_p_d_roi_le0=float((bl_r <= 0).mean()),
                      sign_hits_W=w.hits_W, sign_hits_L=w.hits_L, sign_hits_p_one_sided=sign_p(w.hits_W, w.hits_L),
                      sign_roi_W=w.roi_W, sign_roi_L=w.roi_L, sign_roi_p_one_sided=sign_p(w.roi_W, w.roi_L)))
pd.DataFrame(stats).to_csv(opath('chance_diagnostics.csv'), index=False, encoding='utf-8-sig')
print('done')
