#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""連続水分特徴 vs 4バンド帯別モデル vs 現行 H_prev_all3 の比較検証（隔離）。
本番リポジトリ・保護モデル3ファイルは読み取りのみ。
- 基準A: 現行本番 H_prev_all3（engine.py で完全再現）
- 追加特徴は再計算対象の ≤3歳 modeled レース（3,795R）の raw スコアにだけ足す。≥4歳平場・重賞・保存スナップショットの ≤3歳 は基準のまま固定。
- 線形候補: raw' = raw + Σ β_j z_j（追加特徴）。β はレース内 Plackett–Luce（1〜3着順）尤度 + L2 で推定。
  選定: 2023〜2024年で学習 → 2025年内部検証（1,656R）の ≤3歳 的中数→回収率→0頭絡み少 で L2（と帯幅h）を選ぶ。
  最終: 選んだ設定で 2023〜2025年 train で再学習し、2026年test を評価。
- 非線形候補 C3: HistGradientBoosting（3着内分類）。base_score を特徴に含め、予測確率を 2023〜2024 で標準化して α 倍を raw に足す。
"""
import sys, os, json, time, collections, itertools
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd
from scipy.optimize import minimize
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as EN
import build_features as BF

T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)
STAKE = 600
PROT_BEFORE = EN.prot_hashes()
assert all(v['unchanged'] for v in PROT_BEFORE.values())

E, D = BF.build()
D = D.reset_index(drop=True)
BASE = E.evaluate(np.ones(29))
EXP = {'inner_val_2025': (133, 87.10, 169), 'train_2023_2025': (318, 77.74, 518), 'test_2026': (138, 123.57, 173), 'all_2023_2026': (456, 89.21, 691)}
for p, (h, roi, z) in EXP.items():
    a = EN.pick(BASE, p)
    assert a['hits'] == h and abs(a['roi_pct'] - roi) < 0.006 and a['zero'] == z, (p, a)
log('baseline reproduced')

# ---------------- modeled レース構造
RID_ROWS = {rid: g.index.values for rid, g in D.groupby('rid', sort=False)}
RACES = []
for r in E.R:
    rows = RID_ROWS[r['rid']]
    assert list(D.u.values[rows]) == list(r['u'])
    RACES.append(dict(r=r, rows=rows, date=r['date'], band=int(D.band.values[rows][0])))
assert len(RACES) == 3795

def final_from_raw(r, raw):
    s0 = np.maximum(raw, 0.001) - r['pen']
    return s0 - np.where(r['lowj'], 0.05 * float(np.std(s0)), 0.0)

def evaluate_add(add):
    """add: modeled 行に足す値（D の行順）。None なら基準。戻り: E表, modeled の最終スコア配列"""
    n = len(E.races)
    hit = np.zeros(n, int); pay = np.zeros(n); zero = np.zeros(n, int); box = [''] * n
    for k, v in E.fixed.items():
        hit[k], pay[k], zero[k], box[k] = v
    SC = np.full(len(D), np.nan)
    for R in RACES:
        r = R['r']
        raw = r['raw'] if add is None else r['raw'] + add[R['rows']]
        s = final_from_raw(r, raw)
        SC[R['rows']] = s
        order = sorted(range(len(s)), key=lambda q: (-s[q], r['u'][q]))
        b = frozenset(int(r['u'][q]) for q in order[:3])
        hp = [y for c, y in r['pays'] if c == b]
        k = r['k']
        hit[k] = 1 if hp else 0
        pay[k] = sum(hp)
        kk = len(b & r['top3set'])
        zero[k] = int((not hp) and (not r['deadheat']) and kk == 0)
        box[k] = '-'.join(map(str, sorted(b)))
    out = E.meta.copy()
    out['hit'] = hit; out['pay'] = pay; out['zero'] = zero; out['box'] = box
    return out, SC

E0, SC0 = evaluate_add(None)
assert (E0.box.values == BASE.box.values).all() and (E0.hit.values == BASE.hit.values).all()
log('raw-addition scorer matches baseline')

# スカラー定数不変性の確認: レース共通の公式水分 m_t をそのまま raw に足しても BOX は変わらない
Esc, _ = evaluate_add(D.m_off.values.copy())
INVAR = dict(boxes_changed=int((Esc.box.values != BASE.box.values).sum()), hits_all=int(Esc.hit.sum()))
log('scalar invariance', INVAR)

# ---------------- 標準化（学習期間の modeled 行だけで平均・SD）
def standardize(cols, fit_mask):
    Z = np.zeros((len(D), len(cols))); info = {}
    for j, c in enumerate(cols):
        v = D[c].values.astype(float)
        f = v[fit_mask & np.isfinite(v)]
        mu, sd = float(f.mean()), float(f.std())
        sd = sd if sd > 1e-12 else 1.0
        z = (v - mu) / sd
        Z[:, j] = np.where(np.isfinite(z), z, 0.0)
        info[c] = dict(mu=mu, sd=sd, missing=int((~np.isfinite(v)).sum()))
    return Z, info

# ---------------- PL 尤度
def pl_fit(Z, fit_period, l2, band=None, beta0=None):
    p = Z.shape[1]
    races = [R for R in RACES if fit_period(R['date']) and (band is None or R['band'] == band)]
    def nll_grad(beta):
        nll = 0.0; g = np.zeros(p)
        for R in races:
            r = R['r']; rows = R['rows']
            Zr = Z[rows]
            u = r['raw'] + Zr @ beta
            u = u - u.max(); e = np.exp(u)
            if r['deadheat'] or len(r['top3']) != 3:
                sets = []
                for cs in r['paysets']:
                    ix = [int(np.where(r['u'] == q)[0][0]) for q in cs]
                    sets.append(sorted(ix, key=lambda q: r['finish'][q]))
            else:
                sets = [r['top3']]
            for (i, j, k) in sets:
                Zs = e.sum(); Z2 = Zs - e[i]; Z3 = Z2 - e[j]
                nll -= (u[i] - np.log(Zs) + u[j] - np.log(Z2) + u[k] - np.log(Z3)) / len(sets)
                gu = np.zeros(len(u))
                gu += -e / Zs; gu[i] += 1
                m2 = np.ones(len(u), bool); m2[i] = False
                gu += -np.where(m2, e, 0.0) / Z2; gu[j] += 1
                m3 = m2.copy(); m3[j] = False
                gu += -np.where(m3, e, 0.0) / Z3; gu[k] += 1
                g -= (Zr.T @ gu) / len(sets)
        nll = nll / len(races) + 0.5 * l2 * float(beta @ beta) / max(len(races), 1) * 100.0
        g = g / len(races) + l2 * beta / max(len(races), 1) * 100.0
        return nll, g
    x0 = np.zeros(p) if beta0 is None else beta0
    res = minimize(nll_grad, x0, jac=True, method='L-BFGS-B', options=dict(maxiter=500))
    return res.x, len(races)

INNER = lambda d: d <= '2024-12-31'
TRAIN = lambda d: d <= '2025-12-31'
L2S = [0.3, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0]

def sel_key(a):
    return (a['hits'], a['roi_pct'], -a['zero'])

def y_layer(Ev, period):
    return EN.pick(Ev, period, '≤3歳')

CAND = collections.OrderedDict()   # name -> dict(Ev, SC, family, desc, sel)
def register(name, Ev, SC, family, desc, sel=None):
    CAND[name] = dict(Ev=Ev, SC=SC, family=family, desc=desc, sel=sel or {})

register('A_H_prev_all3', BASE, SC0, 'A', '現行本番 H_prev_all3（完全再現）')

SEARCH = []   # 全探索点の記録
def linear_family(fam, variants, per_band=False):
    """variants: list of (vname, cols, desc). 各 variant × L2 を内部学習→2025内部検証で評価し、最良を選ぶ。"""
    best = None
    for vname, cols, desc in variants:
        Zi, info_i = standardize(cols, (D.date <= '2024-12-31').values)
        for l2 in L2S:
            if per_band:
                add = np.zeros(len(D)); betas = {}
                for b in range(4):
                    beta, nr = pl_fit(Zi, INNER, l2, band=b)
                    betas[b] = beta
                    m = (D.band == b).values
                    add[m] = Zi[m] @ beta
            else:
                beta, nr = pl_fit(Zi, INNER, l2)
                betas = beta; add = Zi @ beta
            Ev, SC = evaluate_add(add)
            a = y_layer(Ev, 'inner_val_2025'); at = EN.pick(Ev, 'inner_val_2025')
            SEARCH.append(dict(family=fam, variant=vname, l2=l2, stage='inner_fit_2023_2024',
                               val2025_Y_hits=a['hits'], val2025_Y_roi=a['roi_pct'], val2025_Y_zero=a['zero'],
                               val2025_all_hits=at['hits'], val2025_all_roi=at['roi_pct'],
                               beta=json.dumps({str(k): np.round(v, 5).tolist() for k, v in betas.items()}) if per_band else json.dumps(np.round(betas, 5).tolist())))
            key = sel_key(a)
            if best is None or key > best[0]:
                best = (key, vname, cols, desc, l2)
    _, vname, cols, desc, l2 = best
    # 最終: train 2023〜2025 で再学習
    Zt, info_t = standardize(cols, (D.date <= '2025-12-31').values)
    if per_band:
        add = np.zeros(len(D)); betas = {}
        for b in range(4):
            beta, nr = pl_fit(Zt, TRAIN, l2, band=b); betas[b] = beta
            m = (D.band == b).values; add[m] = Zt[m] @ beta
        bser = {['dry', 'mid', 'wet', 'heavy'][k]: np.round(v, 5).tolist() for k, v in betas.items()}
    else:
        beta, nr = pl_fit(Zt, TRAIN, l2); add = Zt @ beta
        bser = np.round(beta, 5).tolist()
    Ev, SC = evaluate_add(add)
    register(fam, Ev, SC, fam.split('_')[0], desc, dict(variant=vname, cols=cols, l2=l2, beta_train=bser, std=info_t))
    log(fam, 'selected', vname, 'l2', l2, 'beta', bser, EN.pick(Ev, 'test_2026'))
    return add

# ---------------- B1: 4バンド馬別過去成績（平滑化）
linear_family('B1_band4_features', [
    ('fin_d', ['b1_fin_d'], '4バンド同帯の過去着順スコア（馬平均との差、k=3平滑化）'),
    ('fin_top3', ['b1_fin_d', 'b1_top3_d'], '4バンド同帯の過去着順スコア差＋3着内率差'),
    ('fin_top3_n', ['b1_fin', 'b1_top3', 'b1_n'], '4バンド同帯の平滑化着順スコア・3着内率・件数'),
])
# ---------------- B2: 4バンド別に追加特徴の重みを学習
linear_family('B2_band4_weights', [
    ('band_feats', ['b1_fin_d', 'b1_top3_d'], '帯別に B1 特徴の重みを学習'),
    ('horse_feats', ['prev_bw', 'sled', 'last5', 'age', 'b1_fin_d'], '帯別に 馬体重・橇重量・last5・年齢・同帯着順差 の重みを学習'),
], per_band=True)
# ---------------- C1: 連続水分カーネル
linear_family('C1_kernel', [
    (f'h{h:g}', [f'c1_fin_d_{h:g}'.replace('.', ''), f'c1_top3_d_{h:g}'.replace('.', '')], f'連続水分カーネル適性（帯幅 h={h:g}）着順スコア差＋3着内率差')
    for h in [0.5, 1.0, 1.5]
])
# ---------------- C2: 傾き＋連続交互作用
IX = ['c2_m_x_prev_bw', 'c2_m_x_sled', 'c2_m_x_last5', 'c2_m_x_age']
linear_family('C2_slope_interactions', [
    ('slope', ['c2_slope_adj'], '馬別の水分傾き（収縮付き）×(m_t − 馬平均水分)'),
    ('slope_top3', ['c2_slope_adj', 'c2_slope_top3_adj'], '傾き（着順スコア）＋傾き（3着内）'),
    ('inter', IX, '公式連続水分 m_t × 前走馬体重・橇重量・last5・年齢'),
    ('slope_inter', ['c2_slope_adj'] + IX, '傾き＋連続交互作用'),
    ('slope_inter_kernel', ['c2_slope_adj'] + IX + ['c1_fin_d_h1', 'c1_top3_d_h1'], '傾き＋連続交互作用＋カーネル適性(h=1)'),
])

# ---------------- C3: 非線形 GBDT
HORSE = ['base_score', 'prev_bw', 'sled', 'age', 'last5', 'horse_starts', 'h_fin_mean', 'n_prior']
BAND_OH = []
for b, nm in enumerate(['dry', 'mid', 'wet', 'heavy']):
    D[f'band_{nm}'] = (D.band == b).astype(float); BAND_OH.append(f'band_{nm}')
C3_SETS = {
    'none': HORSE,
    'band4_onehot': HORSE + BAND_OH + ['b1_fin_d', 'b1_top3_d'],
    'cont_m': HORSE + ['m_off'] + ['c1_fin_d_h1', 'c1_top3_d_h1', 'c2_slope_adj'],
    'cont_m_only': HORSE + ['m_off'],
    'band4_onehot_only': HORSE + BAND_OH,
}
GRID = list(itertools.product([2, 3], [50, 200], [0.05]))
ALPHAS = [0.0, 0.02, 0.05, 0.1, 0.2, 0.4]

def gbdt_pred(cols, fit_period, params):
    depth, leaf, lr = params
    m = D.date.map(fit_period).values
    X = D[cols].astype(float).values
    clf = HistGradientBoostingClassifier(max_depth=depth, min_samples_leaf=leaf, learning_rate=lr, max_iter=300,
                                         l2_regularization=1.0, random_state=0, early_stopping=False)
    clf.fit(X[m], D.top3.values[m])
    return clf.predict_proba(X)[:, 1]

C3_SEL = {}
for sname, cols in C3_SETS.items():
    best = None
    preds_inner = {}
    for params in GRID:
        p = gbdt_pred(cols, INNER, params)
        preds_inner[params] = p
        fitm = (D.date <= '2024-12-31').values
        mu, sd = p[fitm].mean(), p[fitm].std()
        zp = (p - mu) / sd
        for al in ALPHAS:
            Ev, SC = evaluate_add(al * zp)
            a = y_layer(Ev, 'inner_val_2025'); at = EN.pick(Ev, 'inner_val_2025')
            SEARCH.append(dict(family='C3_' + sname, variant=f'd{params[0]}_leaf{params[1]}_lr{params[2]}', l2=al, stage='inner_fit_2023_2024',
                               val2025_Y_hits=a['hits'], val2025_Y_roi=a['roi_pct'], val2025_Y_zero=a['zero'], val2025_all_hits=at['hits'], val2025_all_roi=at['roi_pct']))
            key = sel_key(a) + (-al,)   # 同点なら小さい α（基準に近い）
            if best is None or key > best[0]:
                best = (key, params, al)
    _, params, al = best
    p = gbdt_pred(cols, TRAIN, params)
    fitm = (D.date <= '2025-12-31').values
    zp = (p - p[fitm].mean()) / p[fitm].std()
    Ev, SC = evaluate_add(al * zp)
    fam = 'C3_' + sname
    register(fam, Ev, SC, 'C3', f'GBDT 3着内分類（特徴: {sname}）の標準化予測 × α を raw に加算', dict(cols=cols, params=params, alpha=al))
    C3_SEL[fam] = dict(params=params, alpha=al)
    log(fam, 'selected', params, 'alpha', al, EN.pick(Ev, 'test_2026'))

# ---------------- AUC
REP = pd.read_csv(f'{EN.V}/jockey_penalty_prod_20261227/replay_horse_scores.csv', encoding='utf-8-sig')
REP['top3'] = REP.race_id.map(lambda x: None)
top3map = {}
for rc in E.races:
    for u in rc['top3set']:
        top3map[(rc['rid'], int(u))] = 1
REP['t3'] = [top3map.get((a, int(b)), 0) for a, b in zip(REP.race_id, REP.umaban)]
modeled_rids = set(D.rid)
FIXED_REP = REP[~REP.race_id.isin(modeled_rids)]
LAYER = E.meta.set_index('rid').layer.to_dict()

def auc_rows(name, SC):
    rows = []
    md = D[['rid', 'date', 'u', 'top3']].copy(); md['score'] = SC
    fx = FIXED_REP[['race_id', 'date', 'score', 't3']].rename(columns={'race_id': 'rid', 't3': 'top3'})
    allr = pd.concat([md[['rid', 'date', 'score', 'top3']], fx], ignore_index=True)
    allr['layer'] = allr.rid.map(LAYER)
    for pn, f in EN.PERIODS.items():
        pm = allr.date.map(f).values
        for L in EN.LAYERS:
            mm = pm if L == '3層合計' else pm & (allr.layer == L).values
            sub = allr[mm]
            auc = roc_auc_score(sub.top3, sub.score) if sub.top3.nunique() == 2 else np.nan
            # レース内ペア一致率（3着内 vs 着外）
            conc = 0.0; tot = 0
            for rid, g in sub.groupby('rid'):
                pos = g.score.values[g.top3.values == 1]; neg = g.score.values[g.top3.values == 0]
                if len(pos) == 0 or len(neg) == 0: continue
                diff = pos[:, None] - neg[None, :]
                conc += (diff > 0).sum() + 0.5 * (diff == 0).sum(); tot += diff.size
            rows.append(dict(candidate=name, period=pn, layer=L, auc_top3=round(float(auc), 5), within_race_pair_acc=round(conc / tot, 5) if tot else np.nan))
    return rows

# ---------------- 出力
M = []; AU = []
for nm, c in CAND.items():
    for rr in EN.metrics_rows(nm, c['Ev'], BASE):
        rr.update(family=c['family'], desc=c['desc']); M.append(rr)
    AU.extend(auc_rows(nm, c['SC']))
M = pd.DataFrame(M); AU = pd.DataFrame(AU)
M = M.merge(AU, on=['candidate', 'period', 'layer'], how='left')
M.to_csv(f'{HERE}/candidate_metrics.csv', index=False, encoding='utf-8-sig')
pd.DataFrame(SEARCH).to_csv(f'{HERE}/selection_search_inner_val2025.csv', index=False, encoding='utf-8-sig')

RB = BASE[['rid', 'date', 'layer']].copy()
RB['modeled'] = [rc['modeled'] for rc in E.races]
for nm, c in CAND.items():
    for k in ['box', 'hit', 'pay', 'zero']:
        RB[f'{k}__{nm}'] = c['Ev'][k].values
RB.to_csv(f'{HERE}/race_boxes_by_candidate.csv', index=False, encoding='utf-8-sig')
DIFF = BASE[['rid', 'date', 'layer']].copy()
for nm, c in CAND.items():
    if nm == 'A_H_prev_all3': continue
    DIFF[f'd_hit__{nm}'] = c['Ev'].hit.values - BASE.hit.values
    DIFF[f'box_changed__{nm}'] = (c['Ev'].box.values != BASE.box.values).astype(int)
    DIFF[f'd_pay__{nm}'] = c['Ev'].pay.values - BASE.pay.values
DIFF.to_csv(f'{HERE}/race_diffs_vs_base.csv', index=False, encoding='utf-8-sig')

pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 60)
for per in ['inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026']:
    sub = M[(M.period == per) & (M.layer == '3層合計')]
    print('=====', per)
    print(sub[['candidate', 'races', 'hits', 'hit_rate_pct', 'roi_pct', 'zero', 'd_hits_vs_base', 'd_roi_pt_vs_base', 'auc_top3', 'within_race_pair_acc', 'box_changed_vs_base']].to_string(index=False))
SELINFO = {nm: c['sel'] for nm, c in CAND.items()}
json.dump(dict(selection=SELINFO, scalar_invariance=INVAR, protection_before=PROT_BEFORE), open(f'{HERE}/_run_info.json', 'w'), ensure_ascii=False, indent=1, default=str)
PROT_AFTER = EN.prot_hashes()
json.dump(PROT_AFTER, open(f'{HERE}/protected_after.json', 'w'), indent=1)
assert PROT_AFTER == PROT_BEFORE and all(v['unchanged'] for v in PROT_AFTER.values())
log('done; protection unchanged')
