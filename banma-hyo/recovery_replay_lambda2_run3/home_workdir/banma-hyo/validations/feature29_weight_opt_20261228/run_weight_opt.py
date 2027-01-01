#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-148: 新本番 H_prev_all3 の29特徴重みに対する乗数最適化の検証。
時系列分離:
  内部学習 = 2023〜2024年、内部検証 = 2025年（候補手法・正則化強度・打ち切りの選定はここだけ）
  選定後、連続最適化は 2023〜2025年全体で再fit。2026年test は完全ホールドアウト（評価のみ）。
入力は読み取り専用。出力はこのディレクトリのみ。本番・保護モデルは変更しない。
"""
import os, json, time
import numpy as np, pandas as pd
from scipy.optimize import minimize
import engine as EN

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)
PROT_BEFORE = EN.prot_hashes()
assert all(v['unchanged'] for v in PROT_BEFORE.values())

E = EN.Engine()
P = EN.PERIODS
ONE = np.ones(29)
BASE = E.evaluate(ONE)
F = EN.FEATS29

# ---------------- 基準再現
rep = {p: EN.pick(BASE, p) for p in ['train_2023_2025', 'test_2026', 'all_2023_2026']}
assert (rep['train_2023_2025']['hits'], rep['train_2023_2025']['zero']) == (318, 518)
assert (rep['test_2026']['hits'], rep['test_2026']['zero']) == (138, 173)
assert (rep['all_2023_2026']['hits'], rep['all_2023_2026']['zero']) == (456, 691)
assert abs(rep['train_2023_2025']['roi_pct'] - 77.74) < 0.01 and abs(rep['test_2026']['roi_pct'] - 123.57) < 0.01 and abs(rep['all_2023_2026']['roi_pct'] - 89.21) < 0.01
log('baseline reproduced', rep)

# レース内定数の特徴（乗数を変えてもレース内順位・確率が変わらない）→ 最適化では 1.0 に固定
RACE_CONST = [i for i in range(29) if all(np.ptp(r['C'][:, i]) < 1e-12 for r in E.R)]
log('race-constant features', [F[i] for i in RACE_CONST])

def sel_key(E_, period='inner_val_2025'):
    a = EN.pick(E_, period)
    return (a['hits'], a['roi_pct'])

# ============================================================
# 1. グループ削減・縮小
# ============================================================
def ablation_table():
    rows = []
    for i, f in enumerate(F):
        m = ONE.copy(); m[i] = 0.0
        A = E.evaluate(m)
        row = dict(feature_idx=i, feature=f, race_constant=i in RACE_CONST)
        for p in ['inner_train_2023_2024', 'inner_val_2025', 'train_2023_2025']:
            b = EN.pick(BASE, p); a = EN.pick(A, p)
            row[f'{p}_delta_hits'] = b['hits'] - a['hits']          # 正 = 除去で的中が減る = その特徴が効いている
            row[f'{p}_delta_roi_pt'] = round(b['roi_pct'] - a['roi_pct'], 4)
            row[f'{p}_delta_zero'] = b['zero'] - a['zero']
        rows.append(row)
    return pd.DataFrame(rows)
ABL = ablation_table()

def classify(df, p):
    """train系期間のみの除去Δで分類。
    負寄与: Δ的中 < 0（除去すると的中が増える）
    寄与ほぼゼロ: Δ的中 = 0 かつ |Δ回収率| < 1.0pt
    それ以外: 正寄与
    """
    out = []
    for _, r in df.iterrows():
        dh = r[f'{p}_delta_hits']; dr = r[f'{p}_delta_roi_pt']
        if dh < 0: out.append('負寄与')
        elif dh == 0 and abs(dr) < 1.0: out.append('寄与ほぼゼロ')
        else: out.append('正寄与')
    return out
ABL['class_inner_train_2023_2024'] = classify(ABL, 'inner_train_2023_2024')
ABL['class_train_2023_2025'] = classify(ABL, 'train_2023_2025')
# 参考: 既存ランキング（分類には2026年test情報を含むため、そのままは使わない）
old = pd.read_csv(f'{EN.V}/feature29_importance_20261227/feature29_ranking.csv', encoding='utf-8-sig')
rt = pd.read_csv(f'{EN.V}/retrain_prevweight_jockey_20261228/feature29_retrained_ranking.csv', encoding='utf-8-sig')
ABL['ref_T140_classification_incl_test'] = ABL.feature.map(old.set_index('feature').classification)
ABL['ref_retrain5_classification_incl_test'] = ABL.feature.map(rt.set_index('feature').classification)
ABL.to_csv(f'{HERE}/feature29_ablation_train_only.csv', index=False, encoding='utf-8-sig')

SCHEMES = {
    'G1_neg_to_0': {'負寄与': 0.0},
    'G2_neg_to_0.5': {'負寄与': 0.5},
    'G3_zero_to_0': {'寄与ほぼゼロ': 0.0},
    'G4_neg_to_0_zero_to_0': {'負寄与': 0.0, '寄与ほぼゼロ': 0.0},
    'G5_neg_to_0.5_zero_to_0': {'負寄与': 0.5, '寄与ほぼゼロ': 0.0},
}
def scheme_mult(classes, scheme):
    m = ONE.copy()
    for i, c in enumerate(classes):
        if c in SCHEMES[scheme]: m[i] = SCHEMES[scheme][c]
    return m

CAND = {}   # name -> dict(m=..., family=..., note=...)
group_rows = []
for s in SCHEMES:
    m_in = scheme_mult(ABL.class_inner_train_2023_2024.tolist(), s)
    Ev = E.evaluate(m_in)
    a = EN.pick(Ev, 'inner_val_2025')
    group_rows.append(dict(scheme=s, stage='inner(2023-24分類→2025検証)', multipliers=json.dumps([round(x, 3) for x in m_in]), changed=', '.join(f'{F[i]}={m_in[i]:g}' for i in range(29) if m_in[i] != 1),
                           val2025_hits=a['hits'], val2025_roi=a['roi_pct'], val2025_zero=a['zero']))
    CAND[f'1_{s}_inner'] = dict(m=m_in, family='1_group', note='2023〜2024年分類')
b = EN.pick(BASE, 'inner_val_2025')
group_rows.append(dict(scheme='baseline', stage='inner', multipliers='', changed='', val2025_hits=b['hits'], val2025_roi=b['roi_pct'], val2025_zero=b['zero']))
GR = pd.DataFrame(group_rows)
# 2025内部検証で選定（的中数→回収率→変更数の少ない方）
GR['n_changed'] = GR.changed.map(lambda s: 0 if s == '' else len(s.split(', ')))
gsel = GR.sort_values(['val2025_hits', 'val2025_roi', 'n_changed'], ascending=[False, False, True]).iloc[0]
GROUP_SEL = gsel.scheme
log('group schemes on 2025 val\n', GR.drop(columns=['multipliers']).to_string())
if GROUP_SEL == 'baseline':
    m_group_refit = ONE.copy()
else:
    m_group_refit = scheme_mult(ABL.class_train_2023_2025.tolist(), GROUP_SEL)
CAND['1_group_selected_refit_train'] = dict(m=m_group_refit, family='1_group', note=f'2025内部検証で選定={GROUP_SEL}、2023〜2025年trainで分類し直して適用')
log('group selected', GROUP_SEL, [f'{F[i]}={m_group_refit[i]:g}' for i in range(29) if m_group_refit[i] != 1])

# ============================================================
# 2. L2正則化付き連続重み倍率最適化
# ============================================================
LAMBDAS = [0.0, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0, 5000.0]
BOUNDS = [(1.0, 1.0) if i in RACE_CONST else (0.0, 2.5) for i in range(29)]
def fit_cont(kind, lam, period):
    def obj(m):
        ll, _ = E.loglik(m, P[period], kind)
        return -(ll - lam * np.sum((m - 1.0) ** 2))
    res = minimize(obj, ONE.copy(), method='L-BFGS-B', bounds=BOUNDS, options=dict(maxiter=500, ftol=1e-12, gtol=1e-7))
    return np.clip(res.x, 0.0, 2.5), bool(res.success)

cont_rows = []
CONT_FIT = {}
for kind in ['pl', 'top3']:
    for lam in LAMBDAS:
        m, ok = fit_cont(kind, lam, 'inner_train_2023_2024')
        CONT_FIT[(kind, lam)] = m
        Ev = E.evaluate(m)
        vi = EN.pick(Ev, 'inner_train_2023_2024'); va = EN.pick(Ev, 'inner_val_2025')
        llv, nv = E.loglik(m, P['inner_val_2025'], kind)
        cont_rows.append(dict(likelihood=kind, lam=lam, success=ok, l2_dist=round(float(np.sqrt(np.sum((m - 1) ** 2))), 4),
                              n_changed=int((np.abs(m - 1) > 1e-3).sum()),
                              inner_hits=vi['hits'], inner_roi=vi['roi_pct'], val2025_hits=va['hits'], val2025_roi=va['roi_pct'], val2025_zero=va['zero'],
                              val2025_mean_loglik=round(llv / nv, 5), multipliers=json.dumps([round(float(x), 4) for x in m])))
        log('cont', kind, lam, 'inner', vi['hits'], 'val', va['hits'], va['roi_pct'])
CONT = pd.DataFrame(cont_rows)
base_ll = {k: (lambda t: round(t[0] / t[1], 5))(E.loglik(ONE, P['inner_val_2025'], k)) for k in ['pl', 'top3']}
CONT.to_csv(f'{HERE}/continuous_lambda_grid_inner.csv', index=False, encoding='utf-8-sig')
# 尤度ごとに2025内部検証で最良λ（的中→回収率→λ大＝1に近い方）
kind_best = {}
for kind in ['pl', 'top3']:
    sub = CONT[CONT.likelihood == kind].sort_values(['val2025_hits', 'val2025_roi', 'lam'], ascending=[False, False, False])
    kind_best[kind] = sub.iloc[0]
# 主候補の尤度: 2025内部検証の的中→回収率で良い方（同点ならPL）
kb = sorted(['pl', 'top3'], key=lambda k: (-kind_best[k].val2025_hits, -kind_best[k].val2025_roi, 0 if k == 'pl' else 1))
MAIN_KIND = kb[0]
cont_selected = {}
for kind in ['pl', 'top3']:
    lam = float(kind_best[kind].lam)
    m_refit, ok = fit_cont(kind, lam, 'train_2023_2025')
    cont_selected[kind] = dict(lam=lam, m_inner=CONT_FIT[(kind, lam)], m_refit=m_refit)
    CAND[f'2_cont_{kind}_refit_train'] = dict(m=m_refit, family='2_cont', note=f'{kind}, λ={lam:g}（2025内部検証で選定）, 2023〜2025年で再fit')
    CAND[f'2_cont_{kind}_innerfit'] = dict(m=CONT_FIT[(kind, lam)], family='2_cont_ref', note=f'{kind}, λ={lam:g}, 2023〜2024年fit（参考）')
log('cont selected', {k: v['lam'] for k, v in cont_selected.items()}, 'main', MAIN_KIND)

# ============================================================
# 3. 座標降下（離散倍率）
# ============================================================
GRID = [0.0, 0.5, 0.75, 1.0, 1.25, 1.5]
MAXPASS = 6
def coord_descent(kind, lam, period):
    m = ONE.copy()
    snaps = [m.copy()]
    def score(mm):
        ll, _ = E.loglik(mm, P[period], kind)
        return ll - lam * np.sum((mm - 1.0) ** 2)
    cur = score(m)
    for ps in range(MAXPASS):
        changed = False
        for i in range(29):
            if i in RACE_CONST: continue
            best_v, best_s = m[i], cur
            for g in GRID:
                if g == m[i]: continue
                mm = m.copy(); mm[i] = g
                s = score(mm)
                if s > best_s + 1e-9:
                    best_v, best_s = g, s
            if best_v != m[i]:
                m[i] = best_v; cur = best_s; changed = True
        snaps.append(m.copy())
        if not changed: break
    return snaps

CD_LAMBDAS = [0.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0, 1000.0]
cd_rows = []
CD_SNAPS = {}
for kind in ['pl', 'top3']:
    for lam in CD_LAMBDAS:
        snaps = coord_descent(kind, lam, 'inner_train_2023_2024')
        CD_SNAPS[(kind, lam)] = snaps
        for pi, m in enumerate(snaps):
            Ev = E.evaluate(m)
            vi = EN.pick(Ev, 'inner_train_2023_2024'); va = EN.pick(Ev, 'inner_val_2025')
            cd_rows.append(dict(likelihood=kind, lam=lam, passes=pi, l2_dist=round(float(np.sqrt(np.sum((m - 1) ** 2))), 4),
                                n_changed=int((np.abs(m - 1) > 1e-9).sum()),
                                inner_hits=vi['hits'], inner_roi=vi['roi_pct'], val2025_hits=va['hits'], val2025_roi=va['roi_pct'], val2025_zero=va['zero'],
                                multipliers=json.dumps([float(x) for x in m])))
        log('cd', kind, lam, 'passes', len(snaps) - 1)
CD = pd.DataFrame(cd_rows)
CD.to_csv(f'{HERE}/coord_descent_path_inner.csv', index=False, encoding='utf-8-sig')
# 2025内部検証で λ と打ち切りパスを選定（的中→回収率→変更の少ない方→パスの少ない方）
cd_sorted = CD.sort_values(['val2025_hits', 'val2025_roi', 'n_changed', 'passes'], ascending=[False, False, True, True])
cd_best = cd_sorted.iloc[0]
CD_KIND, CD_LAM, CD_PASS = cd_best.likelihood, float(cd_best.lam), int(cd_best.passes)
m_cd = CD_SNAPS[(CD_KIND, CD_LAM)][CD_PASS]
CAND['3_coord_descent_selected'] = dict(m=m_cd, family='3_cd', note=f'{CD_KIND}, λ={CD_LAM:g}, {CD_PASS}パスで打ち切り（2025内部検証で選定）, 2023〜2024年で降下')
# 参考: 同じ λ・パス数で 2023〜2025年全体に座標降下をやり直したもの
snaps_refit = coord_descent(CD_KIND, CD_LAM, 'train_2023_2025')
m_cd_refit = snaps_refit[min(CD_PASS, len(snaps_refit) - 1)]
CAND['3_coord_descent_refit_train_ref'] = dict(m=m_cd_refit, family='3_cd_ref', note=f'参考: 同設定で2023〜2025年に座標降下（2025を含むため選定には使わない）')
log('cd selected', CD_KIND, CD_LAM, CD_PASS, [f'{F[i]}={m_cd[i]:g}' for i in range(29) if m_cd[i] != 1])

# ============================================================
# 評価
# ============================================================
CAND_ALL = {'0_baseline_H_prev_all3': dict(m=ONE.copy(), family='baseline', note='新本番 H_prev_all3')}
CAND_ALL.update(CAND)
EVS = {k: E.evaluate(v['m']) for k, v in CAND_ALL.items()}
rows = []
for k, Ev in EVS.items():
    for r in EN.metrics_rows(k, Ev, BASE):
        r['family'] = CAND_ALL[k]['family']; r['note'] = CAND_ALL[k]['note']
        rows.append(r)
M = pd.DataFrame(rows)
M.to_csv(f'{HERE}/candidate_metrics.csv', index=False, encoding='utf-8-sig')

# 3アプローチそれぞれの代表候補から、2025内部検証で最良のものを最終候補とする
REPS = ['1_group_selected_refit_train', '2_cont_pl_refit_train', '2_cont_top3_refit_train', '3_coord_descent_selected']
def vkey(k):
    a = EN.pick(EVS[k], 'inner_val_2025')
    return (a['hits'], a['roi_pct'], -float(np.sum((CAND_ALL[k]['m'] - 1) ** 2)))
FINAL = max(REPS + ['0_baseline_H_prev_all3'], key=vkey)
log('final candidate by 2025 val', FINAL)

# 倍率一覧
MR = pd.DataFrame(dict(feature_idx=range(29), feature=F, race_constant=[i in RACE_CONST for i in range(29)],
                       class_inner_train_2023_2024=ABL.class_inner_train_2023_2024, class_train_2023_2025=ABL.class_train_2023_2025))
for k, v in CAND_ALL.items():
    MR[k] = np.round(v['m'], 4)
MR.to_csv(f'{HERE}/feature29_multipliers.csv', index=False, encoding='utf-8-sig')

# レース単位BOX
RB = BASE[['rid', 'date', 'layer']].copy()
for k, Ev in EVS.items():
    for c in ['box', 'hit', 'pay', 'zero']:
        RB[f'{c}__{k}'] = Ev[c].values
RB.to_csv(f'{HERE}/race_boxes_by_candidate.csv', index=False, encoding='utf-8-sig')

PROT_AFTER = EN.prot_hashes()
assert PROT_AFTER == PROT_BEFORE and all(v['unchanged'] for v in PROT_AFTER.values())
info = dict(
    baseline_reproduction=rep,
    race_constant_features=[F[i] for i in RACE_CONST],
    group=dict(selected_on_2025=GROUP_SEL, table=GR.drop(columns=['multipliers']).to_dict('records')),
    continuous=dict(kind_best_lambda={k: float(kind_best[k].lam) for k in ['pl', 'top3']}, main_kind=MAIN_KIND,
                    baseline_val2025_mean_loglik=base_ll,
                    kind_best_val2025={k: dict(hits=int(kind_best[k].val2025_hits), roi=float(kind_best[k].val2025_roi), ll=float(kind_best[k].val2025_mean_loglik)) for k in ['pl', 'top3']}),
    coord_descent=dict(kind=CD_KIND, lam=CD_LAM, passes=CD_PASS),
    representatives=REPS, final_candidate_by_2025=FINAL,
    protection_before=PROT_BEFORE, protection_after=PROT_AFTER, protection_all_unchanged=True,
    elapsed_sec=round(time.time() - T0, 1))
json.dump(info, open(f'{HERE}/_run_info.json', 'w'), ensure_ascii=False, indent=1, default=str)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 60)
print(M[M.layer == '3層合計'][['candidate', 'period', 'races', 'hits', 'hit_rate_pct', 'roi_pct', 'zero', 'd_hits_vs_base', 'd_roi_pt_vs_base', 'd_zero_vs_base']].to_string(index=False))
print(MR.to_string())
log('done')
