#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-143: 馬体重3特徴を前走値に統一し、騎手5特徴を履歴ベースにして、Y層(≤3歳)ウォークフォワードを一から再学習する。
入力はすべて読み取り専用。出力はこのディレクトリのみ。本番リポジトリ・保護モデルは変更しない。

ウォークフォワード: capture_walkforward_models.py（engine_rr.run_pool の B_cur 経路の逐語コピー）と同じループ。
  通常リッジ(lam 0.92/開催日, ridge 1) + 雨モデル(学習行 OWN>=1.8, 切替 LAG>=1.8) + 高水分交互作用モデル(学習 [x, x*(OWN>=3.0)], ゲート S2>=3.0)
  各開催日 i について DN < i の行だけで標準化・学習（日次更新）。
条件:
  2_ideal_daybw_jkhist   既存WF（当日馬体重＋騎手履歴, 6c468e3 基準）= 再学習なし
  1_before_old_prevbw_jkconst  旧モデル(当日馬体重学習) × 推論: 前走馬体重＋騎手定数
  1b_current_prod_nullbw_jkhist 旧モデル × 推論: 馬体重null＋騎手履歴（現行本番 dad0166 相当）
  3_retrain_prevbw_jkconst  馬体重のみ前走値統一・騎手定数のまま再学習
  4_retrain_nullbw_jkhist   騎手のみ履歴ベース・馬体重null固定で再学習
  5_retrain_prevbw_jkhist   本命: 前走馬体重統一＋騎手履歴ベースで再学習
"""
import sys, os, json, hashlib, collections, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
IMP = f'{V}/feature29_importance_20261227'
FIX = f'{V}/pipeline_fix_weight_jockey_20261228'
DEPLOY = f'{V}/pipeline_deploy_20261228/repo'
sys.path.insert(0, IMP)
sys.path.insert(0, '/workspace/banma_rain_review_20261206/scripts')
import baseline_check as BC
import engine_rr as E
B = E.B

STAKE = 600
NSEED = 30
FEATS29 = ["est_moist", "sled_weight", "body_weight", "age", "sex_male", "sex_gelding", "field", "race_no", "gate", "umaban", "jockey_count", "horse_starts", "horse_prev_fin_mean", "moist_x_body", "moist_x_sled", "body_x_sled", "last5_fin_std", "last5_fin_mean", "same_jockey_n", "same_jockey_fin_mean", "same_moist_bucket_n", "same_moist_bucket_fin_mean", "sled_change_prev", "sled_change_vs_last3mean", "horse_win_streak", "horse_win_rate_10", "jockey_win_streak", "jockey_win_rate_100", "is_grade"]
EX7 = ["form_last1", "form_slope", "top3_streak", "class_up", "class_down", "wet_x_class_up", "sled_rel_band"]
NAMES = FEATS29 + EX7
NF = 36
BW3 = [2, 13, 15]
JK_CONST = {10: 0.0, 18: 0.0, 26: 0.0, 19: np.nan, 27: np.nan}   # 本番修正前の実測どおり（NaN は学習平均補完）
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)

# ------------------------------------------------------------------ data
D = E.Data()
cfg = json.load(open(E.OUT / 'run_configs.json'))['B_cur']
X0 = D.feats(cfg.get("feats", ["29", "ex"]), cfg.get("msrc", "LAG"))
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
assert (IDX.rid.values == D.rid).all()

def previous_body_weight():
    """各行について、同じ馬の直近の過去開催日（strict < race_date）の当日計量馬体重。無ければ NaN。"""
    uni = json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
    key = {(r['rid'], int(h['no'])): h['key'] for r in uni for h in r['horses']}
    keys = np.array([key[(r, int(u))] for r, u in zip(IDX.rid, IDX.u)])
    bw = X0[:, 2]
    prev = np.full(len(bw), np.nan); prev_date = np.array([''] * len(bw), dtype=object)
    order = np.lexsort((IDX.rid.values, IDX.date.values))
    by = collections.defaultdict(list)
    for i in order: by[keys[i]].append(i)
    for k, rows in by.items():
        for t, i in enumerate(rows):
            for s in range(t - 1, -1, -1):
                j = rows[s]
                if D.date[j] < D.date[i] and np.isfinite(bw[j]) and bw[j] > 0:
                    prev[i] = bw[j]; prev_date[i] = D.date[j]; break
    # leak check: every used previous record is strictly earlier date
    used = prev_date != ''
    assert all(prev_date[i] < D.date[i] for i in np.where(used)[0])
    return prev, prev_date

PREV_BW, PREV_DATE = previous_body_weight()

def set_bw(X, new):
    X = X.copy()
    X[:, 2] = new
    X[:, 13] = X[:, 0] * new
    X[:, 15] = new * X[:, 1]
    return X

def set_jk_const(X):
    X = X.copy()
    for j, v in JK_CONST.items(): X[:, j] = v
    return X

X_PREV = set_bw(X0, PREV_BW)
X_NULL = set_bw(X0, np.full(len(X0), np.nan))
DESIGNS = {
    'day': X0,
    'prev_jkconst': set_jk_const(X_PREV),
    'null_jkhist': X_NULL,
    'prev_jkhist': X_PREV,
    'prev_jkconst_infer': set_jk_const(X_PREV),
}

# ------------------------------------------------------------------ walk-forward (copy of capture loop, X injectable)
def walkforward(X, record=True):
    msw = D.ms(cfg.get("sw", "LAG")); mtr = D.ms(cfg.get("tr_rain", "OWNTR"))
    thr = cfg.get("rain", 1.8); lam = cfg.get("lam", 0.92)
    heavy = cfg.get("heavy"); hlab = cfg.get("heavy_lab", heavy)
    hgate = D.ms(cfg.get("hgate", "S2")) if heavy else None
    htr = D.ms("OWNTR")
    y = D.y; ok = np.isfinite(y)
    raw = np.full(len(y), np.nan); used = np.array([""] * len(y), dtype=object)
    train_mask = D.is_y; pred_mask = D.row_layer == "Y"
    tr = train_mask & ok
    days_before = E._subs_has(D, tr)
    rain_before = E._subs_has(D, tr & (mtr >= thr))
    heavy_before = E._subs_has(D, tr & (htr >= hlab))
    hl = (htr >= hlab)
    ci = list(range(X.shape[1]))
    XiT = np.hstack([X, X[:, ci] * hl[:, None]])
    WARM = B.WARM
    models = []; model_of_row = np.full(len(y), -1); design = np.full((len(y), 72), np.nan)
    train_last_day = []   # leak audit: last training date used by each model
    def reg(m, kind, i):
        models.append((m[1], m[2], m[3], kind)); train_last_day.append(i); return len(models) - 1
    for i in range(len(D.days)):
        cur = (D.DN == i) & pred_mask
        if days_before[i] < WARM or not np.any(cur): continue
        past = tr & (D.DN < i)
        age = (i - 1 - D.DN).astype(float)
        w = lam ** age
        mn = B.fit_ridge(X[past], y[past], w[past])
        if mn is None: continue
        raw[cur] = B.apply(mn, X[cur]); used[cur] = "n"
        mid = reg(mn, 'n', i); model_of_row[cur] = mid; design[np.ix_(cur, range(36))] = X[cur]
        if thr is not None and rain_before[i] >= WARM:
            pr = past & (mtr >= thr)
            if pr.sum() >= 10:
                mr = B.fit_ridge(X[pr], y[pr], w[pr])
                rc = cur & (msw >= thr)
                if mr is not None and rc.any():
                    raw[rc] = B.apply(mr, X[rc]); used[rc] = "r"
                    mid = reg(mr, 'r', i); model_of_row[rc] = mid; design[np.ix_(rc, range(36))] = X[rc]
        if heavy and heavy_before[i] >= WARM:
            hc = cur & (hgate >= heavy)
            if not hc.any(): continue
            ph = past.copy()
            if not (ph & hl).any(): continue
            mh = B.fit_ridge(XiT[ph], y[ph], w[ph], lam=1.0)
            if mh is not None:
                Xd = np.hstack([X[hc], X[hc][:, ci]])
                raw[hc] = B.apply(mh, Xd); used[hc] = "hi"
                mid = reg(mh, 'hi', i); model_of_row[hc] = mid; design[hc] = Xd
    pack = dict(raw=raw, used=used, model_of_row=model_of_row, design=design,
                mu=np.array([np.pad(m[0], (0, 72 - len(m[0])), constant_values=np.nan) for m in models]),
                sd=np.array([np.pad(m[1], (0, 72 - len(m[1])), constant_values=np.nan) for m in models]),
                b=np.array([np.pad(m[2], (0, 73 - len(m[2])), constant_values=np.nan) for m in models]),
                kind=np.array([m[3] for m in models]), train_day=np.array(train_last_day))
    return pack

WF = {}
WF['day'] = walkforward(X0)
ref = np.load(f'{IMP}/_wf_models.npz', allow_pickle=True)
chk = {k: bool(np.array_equal(WF['day'][k], ref[k]) if k == 'kind' else np.array_equal(np.nan_to_num(WF['day'][k].astype(float), nan=-9e9), np.nan_to_num(ref[k].astype(float), nan=-9e9))) for k in ['raw', 'model_of_row', 'design', 'mu', 'sd', 'b', 'kind']}
refraw = np.load('/workspace/banma_rain_review_20261206/outputs/raw_scores/Y__B_cur.npz')
chk['raw_vs_Y__B_cur'] = bool(np.array_equal(np.nan_to_num(WF['day']['raw'], nan=-999), np.nan_to_num(refraw['raw'], nan=-999)))
chk['used_vs_Y__B_cur'] = bool(np.array_equal(WF['day']['used'].astype(str), refraw['used'].astype(str)))
log('baseline WF reproduction', chk)
assert all(chk.values())
for nm in ['prev_jkconst', 'null_jkhist', 'prev_jkhist']:
    WF[nm] = walkforward(DESIGNS[nm])
    log('retrained', nm, 'models', len(WF[nm]['kind']), pd.Series(WF[nm]['kind']).value_counts().to_dict())
    np.savez_compressed(os.path.join(HERE, f'_wf_{nm}.npz'), **WF[nm])

# leak audit: model training day index equals prediction day index (past = DN < i)
leak = {}
for nm, P in WF.items():
    mor = P['model_of_row']; m = mor >= 0
    leak[nm] = dict(rows=int(m.sum()), model_day_equals_row_day=bool(np.array_equal(P['train_day'][mor[m]], D.DN[m])))
log('leak audit (model fitted on DN < prediction day)', leak)

# ------------------------------------------------------------------ races
races = BC.load_races()
KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
for rc in races:
    n = len(rc['u'])
    rc['modeled'] = False
    if rc['layer'] != '≤3歳': continue
    idx = [KEY.get((rc['rid'], int(u)), -1) for u in rc['u']]
    if any(i < 0 or WF['day']['model_of_row'][i] < 0 for i in idx): continue
    rc['idx'] = np.array(idx); rc['modeled'] = True

def raw_of(P, idx, design=None):
    mor = P['model_of_row'][idx]; Dg = P['design'][idx] if design is None else design
    out = np.empty(len(idx)); C = np.zeros((len(idx), NF))
    for h in range(len(idx)):
        m = mor[h]; w = 72 if P['kind'][m] == 'hi' else 36
        x = Dg[h, :w]; mu = P['mu'][m, :w]; sd = np.maximum(P['sd'][m, :w], 1e-9); b = P['b'][m]
        z = (np.where(np.isnan(x), mu, x) - mu) / sd
        c = b[1:w + 1] * z
        out[h] = b[0] + c.sum()
        C[h] = c[:36] + (c[36:] if w == 72 else 0)
    return out, C

def infer_design(P, idx, Xnew):
    """prediction design for rows idx under model pack P, replacing the 36 features by Xnew (hi: duplicate)."""
    Dg = P['design'][idx].copy()
    mor = P['model_of_row'][idx]
    for h in range(len(idx)):
        Dg[h, :36] = Xnew[idx[h]]
        if P['kind'][mor[h]] == 'hi': Dg[h, 36:] = Xnew[idx[h]]
    return Dg

def final_score(rc, s0):
    if rc['layer'] == '≤3歳':
        return s0 - np.where(rc['lowj'], 0.05 * float(np.std(s0)), 0.0)
    return s0

def s0_of(rc, raw):
    hs = WF['day']['design'][rc['idx'], 24]   # horse_win_streak: unchanged by all modifications
    pen = np.where(rc['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))
    return np.maximum(raw, 0.001) - pen

# condition -> (model pack, design source or None = own design)
COND = {
    '2_ideal_daybw_jkhist': ('day', None),
    '1_before_old_prevbw_jkconst': ('day', 'prev_jkconst_infer'),
    '1b_current_prod_nullbw_jkhist': ('day', 'null_jkhist'),
    '3_retrain_prevbw_jkconst': ('prev_jkconst', None),
    '4_retrain_nullbw_jkhist': ('null_jkhist', None),
    '5_retrain_prevbw_jkhist': ('prev_jkhist', None),
}
max_err = 0.0
SCORES = {}
for cond, (pk, ds) in COND.items():
    P = WF[pk]; sc = []
    for rc in races:
        if not rc['modeled']:
            s0 = rc['s0']
        else:
            Dg = None if ds is None else infer_design(P, rc['idx'], DESIGNS[ds])
            raw, C = raw_of(P, rc['idx'], Dg)
            s0 = s0_of(rc, raw)
            if cond == '2_ideal_daybw_jkhist':
                max_err = max(max_err, float(np.max(np.abs(s0 - rc['s0']))))
            if cond == '5_retrain_prevbw_jkhist':
                rc['raw5'] = raw; rc['C5'] = C; rc['X5'] = P['design'][rc['idx']][:, :36].copy()
                rc['mids5'] = P['model_of_row'][rc['idx']]; rc['P5w'] = [72 if P['kind'][m] == 'hi' else 36 for m in rc['mids5']]
        sc.append(final_score(rc, s0))
    SCORES[cond] = sc
log('ideal baseline s0 reconstruction max err', max_err)
assert max_err < 1e-9

EVAL = {c: BC.evaluate(races, s) for c, s in SCORES.items()}
for c, Edf in EVAL.items():
    Edf['zero'] = (Edf.cat == '0頭絡み').astype(int)
meta = pd.DataFrame([dict(rid=rc['rid'], date=rc['date'], layer=rc['layer'], method=rc['method'], source=rc['source'], modeled=rc['modeled']) for rc in races])
for c in EVAL: EVAL[c]['method'] = meta.method.values; EVAL[c]['modeled'] = meta.modeled.values

base = EVAL['2_ideal_daybw_jkhist']
assert (int(base.hit.sum()), int(base.zero.sum())) == (463, 678), (base.hit.sum(), base.zero.sum())

PERIODS = {'train_2023_2025': lambda d: d <= '2025-12-31', 'test_2026': lambda d: d >= '2026-01-01', 'all_2023_2026': lambda d: d >= '2023',
           'card252_2026-11-06_2026-12-21': lambda d: d >= '2026-11-06'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞', '3層合計']
def agg(Edf, m):
    n = int(m.sum())
    h = int(Edf.hit[m].sum()); z = int(Edf.zero[m].sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 2) if n else np.nan,
                roi_pct=round(float(Edf.pay[m].sum()) / (n * STAKE) * 100, 2) if n else np.nan, zero=z)

rows = []
b1 = EVAL['1_before_old_prevbw_jkconst']
for cond, Edf in EVAL.items():
    for pn, f in PERIODS.items():
        pm = Edf.date.map(f).values
        groups = [(L, 'all', pm if L == '3層合計' else pm & (Edf.layer == L).values) for L in LAYERS]
        groups += [('≤3歳', 'kit_modeled(〜2026-11-07)', pm & Edf.modeled.values),
                   ('≤3歳', 'saved_fixed(2026-11-08〜12-21)', pm & (~Edf.modeled.values) & (Edf.layer == '≤3歳').values)]
        for L, meth in [('≥4歳平場', 'age4_pl'), ('≥4歳平場', 'top3'), ('≥4歳平場', 'graded_top3'), ('重賞', 'top3'), ('重賞', 'graded_top3'), ('重賞', 'age4_pl')]:
            m = pm & (Edf.layer == L).values & (Edf.method == meth).values
            if m.sum(): groups.append((L, f'method={meth}', m))
        for L, sg, m in groups:
            if m.sum() == 0: continue
            a = agg(Edf, m); a1 = agg(b1, m); a2 = agg(base, m)
            rows.append(dict(block='long6979', period=pn, layer=L, subgroup=sg, condition=cond, **a,
                             d_hits_vs_1before=a['hits'] - a1['hits'], d_roi_pt_vs_1before=round(a['roi_pct'] - a1['roi_pct'], 2), d_zero_vs_1before=a['zero'] - a1['zero'],
                             d_hits_vs_2ideal=a['hits'] - a2['hits'], d_roi_pt_vs_2ideal=round(a['roi_pct'] - a2['roi_pct'], 2), d_zero_vs_2ideal=a['zero'] - a2['zero'],
                             box_changed_vs_1before=int(((Edf.box != b1.box) & m).sum()), box_changed_vs_2ideal=int(((Edf.box != base.box) & m).sum())))

# production card 252R: previously computed JS outputs (production inference variants, no retraining)
R = {rc['rid']: rc for rc in races}
card_map = {'before': 'card_js_before(旧本番: 前走馬体重＋騎手定数)', 'after_y_only': 'card_js_after_y_only(当日計量値＋Y層騎手履歴)',
            'after_prenight_null': 'card_js_prenight_null(馬体重null＋全層騎手履歴)', 'weight_only': 'card_js_weight_only', 'jockey_only': 'card_js_jockey_only'}
for cond, label in card_map.items():
    recs = []
    for r in json.load(open(f'{FIX}/_card_runs/{cond}.json'))['rows']:
        rc = R[r['race_id']]
        b = frozenset(int(x) for x in r['top3'])
        hp = [y for c, y in rc['pays'] if c == b]
        k = len(b & rc['top3set'])
        cat = '的中' if hp else ('同着例外' if rc['deadheat'] else f'{k}頭絡み')
        recs.append(dict(layer=rc['layer'], hit=1 if hp else 0, pay=sum(hp), zero=int(cat == '0頭絡み')))
    Cdf = pd.DataFrame(recs)
    for L in LAYERS:
        m = np.ones(len(Cdf), bool) if L == '3層合計' else (Cdf.layer == L).values
        a = agg(Cdf, m)
        rows.append(dict(block='card252_js_reference', period='card_2026-11-06_2026-12-21', layer=L, subgroup='all', condition=label, **a))
CMP = pd.DataFrame(rows)
CMP.to_csv(os.path.join(HERE, 'comparison_before_after.csv'), index=False, encoding='utf-8-sig')
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 800)
print(CMP[(CMP.subgroup == 'all')][['block', 'period', 'layer', 'condition', 'races', 'hits', 'hit_rate_pct', 'roi_pct', 'zero', 'd_hits_vs_1before', 'd_roi_pt_vs_1before', 'd_zero_vs_1before']].to_string())

# per-race boxes
BX = meta.copy()
for c, Edf in EVAL.items():
    BX[f'box_{c}'] = Edf.box.values; BX[f'hit_{c}'] = Edf.hit.values
BX.to_csv(os.path.join(HERE, '_race_boxes_by_condition.csv'), index=False, encoding='utf-8-sig')

# ------------------------------------------------------------------ feature audit
aud = []
Y = (D.row_layer == 'Y')
for nm, X in [('day(既存WF設計)', X0), ('prev_jkhist(⑤)', X_PREV), ('prev_jkconst(③)', DESIGNS['prev_jkconst']), ('null_jkhist(④)', X_NULL)]:
    for j in [2, 13, 15, 10, 18, 19, 26, 27]:
        c = X[Y, j]
        # race-constant rate
        df = pd.DataFrame(dict(rid=D.rid[Y], v=np.nan_to_num(c, nan=-1e18)))
        nun = df.groupby('rid').v.nunique()
        aud.append(dict(design=nm, feature=NAMES[j], y_rows=int(Y.sum()), nan_rows=int(np.isnan(c).sum()),
                        distinct_values=int(len(np.unique(c[np.isfinite(c)]))), race_constant_rate_pct=round(float((nun <= 1).mean() * 100), 2)))
AUD = pd.DataFrame(aud)
AUD.to_csv(os.path.join(HERE, 'feature_design_audit.csv'), index=False, encoding='utf-8-sig')
print(AUD.to_string())
ykit = Y & (D.date >= '2023-01-02')
pw = dict(y_rows_2023on=int(ykit.sum()), prev_found=int(np.isfinite(PREV_BW[ykit]).sum()), prev_missing=int((~np.isfinite(PREV_BW[ykit])).sum()))
cmpm = ykit & np.isfinite(PREV_BW) & np.isfinite(X0[:, 2])
pw['prev_eq_day'] = int((np.abs(PREV_BW[cmpm] - X0[cmpm, 2]) < 0.5).sum()); pw['cmp'] = int(cmpm.sum())
pw['mean_abs_diff_kg'] = float(np.abs(PREV_BW[cmpm] - X0[cmpm, 2]).mean())
log('prev bw', pw)

# ------------------------------------------------------------------ importance on ⑤ (same method as T-140)
P5 = WF['prev_jkhist']
MU, SD, BB = P5['mu'], P5['sd'], P5['b']
modeled = [r for r, rc in enumerate(races) if rc['modeled']]
for rc in races:
    if rc['modeled']:
        hs = rc['X5'][:, 24]
        rc['pen5'] = np.where(rc['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))

def eval_boxes(score_fn):
    hits = np.zeros(len(races), int); pays = np.zeros(len(races)); zeros = np.zeros(len(races), int); boxes = []
    for r, rc in enumerate(races):
        bidx = BC.box_idx(rc, score_fn(rc))
        b, hit, pay, cat = BC.outcome(rc, bidx)
        hits[r] = hit; pays[r] = pay; zeros[r] = int(cat == '0頭絡み'); boxes.append('-'.join(map(str, sorted(b))))
    return hits, pays, zeros, boxes

dates = np.array([rc['date'] for rc in races]); layers = np.array([rc['layer'] for rc in races])
masks = {}
for pn, f in {'train': lambda d: d <= '2025-12-31', 'test': lambda d: d >= '2026-01-01'}.items():
    pm = np.array([f(d) for d in dates])
    for L in ['3層合計', '≤3歳', '≥4歳平場', '重賞']:
        masks[(pn, L)] = pm if L == '3層合計' else pm & (layers == L)
def metrics(h, p, z):
    out = {}
    for k, m in masks.items():
        n = int(m.sum())
        out[k] = dict(races=n, hits=int(h[m].sum()), hit_rate=h[m].sum() / n * 100, roi=p[m].sum() / (n * STAKE) * 100, zero=int(z[m].sum()))
    return out

bh, bp, bz, bbox = eval_boxes(lambda rc: final_score(rc, s0_of(rc, rc['raw5'])) if rc['modeled'] else final_score(rc, rc['s0']))
BASE5 = metrics(bh, bp, bz)
e5 = EVAL['5_retrain_prevbw_jkhist']
assert int(bh.sum()) == int(e5.hit.sum()) and list(bbox) == ['-'.join(sorted(b.split('-'), key=int)) for b in e5.box]
log('importance baseline ⑤', {f'{a}|{b}': (v['hits'], round(v['roi'], 2), v['zero']) for (a, b), v in BASE5.items()})

rowsA = []
for j in range(NF):
    def fn(rc, j=j):
        if not rc['modeled']: return final_score(rc, rc['s0'])
        return final_score(rc, np.maximum(rc['raw5'] - rc['C5'][:, j], 0.001) - rc['pen5'])
    h, p, z, bx = eval_boxes(fn)
    M = metrics(h, p, z); ch = sum(1 for a, b in zip(bbox, bx) if a != b)
    for (pn, L), v in M.items():
        b0 = BASE5[(pn, L)]
        rowsA.append(dict(feature_idx=j, feature=NAMES[j], period=pn, layer=L, races=v['races'], base_hits=b0['hits'], abl_hits=v['hits'],
                          delta_hits=b0['hits'] - v['hits'], delta_hit_rate_pt=b0['hit_rate'] - v['hit_rate'], delta_roi_pt=b0['roi'] - v['roi'],
                          delta_zero_hit=v['zero'] - b0['zero'], box_changed_races_all=ch))
A = pd.DataFrame(rowsA)
A.to_csv(os.path.join(HERE, 'methodA_ablation_detail.csv'), index=False, encoding='utf-8-sig')
log('method A done')

def contrib_perm(rc, j, perm):
    out = np.empty(len(rc['u']))
    for h in range(len(rc['u'])):
        m = rc['mids5'][h]; w = rc['P5w'][h]
        x = rc['X5'][perm[h], j]
        mu = MU[m, j]; sd = max(SD[m, j], 1e-9)
        xf = mu if np.isnan(x) else x
        c = BB[m, 1 + j] * (xf - mu) / sd
        if w == 72:
            mu2 = MU[m, 36 + j]; sd2 = max(SD[m, 36 + j], 1e-9)
            xf2 = mu2 if np.isnan(x) else x
            c += BB[m, 1 + 36 + j] * (xf2 - mu2) / sd2
        out[h] = c
    return out

recsB = []
for j in range(NF):
    for seed in range(NSEED):
        rng = np.random.default_rng([20261227, j, seed])
        h = bh.copy(); p = bp.copy(); z = bz.copy(); ch = 0
        for r in modeled:
            rc = races[r]
            perm = rng.permutation(len(rc['u']))
            raw = rc['raw5'] - rc['C5'][:, j] + contrib_perm(rc, j, perm)
            bidx = BC.box_idx(rc, final_score(rc, np.maximum(raw, 0.001) - rc['pen5']))
            b, hit, pay, cat = BC.outcome(rc, bidx)
            h[r] = hit; p[r] = pay; z[r] = int(cat == '0頭絡み'); ch += int('-'.join(map(str, sorted(b))) != bbox[r])
        M = metrics(h, p, z)
        for (pn, L), v in M.items():
            b0 = BASE5[(pn, L)]
            recsB.append(dict(feature_idx=j, feature=NAMES[j], seed=seed, period=pn, layer=L, delta_hits=b0['hits'] - v['hits'],
                              delta_hit_rate_pt=b0['hit_rate'] - v['hit_rate'], delta_roi_pt=b0['roi'] - v['roi'], delta_zero_hit=v['zero'] - b0['zero'], box_changed=ch))
    log('method B feature', j, NAMES[j])
Bs = pd.DataFrame(recsB)
Bs.to_csv(os.path.join(HERE, 'methodB_permutation_by_seed.csv'), index=False, encoding='utf-8-sig')
aggB = Bs.groupby(['feature_idx', 'feature', 'period', 'layer']).agg(
    perm_delta_hits=('delta_hits', 'mean'), perm_delta_hits_sd=('delta_hits', 'std'),
    perm_delta_hit_rate_pt=('delta_hit_rate_pt', 'mean'), perm_delta_hit_rate_pt_sd=('delta_hit_rate_pt', 'std'),
    perm_delta_roi_pt=('delta_roi_pt', 'mean'), perm_delta_roi_pt_sd=('delta_roi_pt', 'std'),
    perm_delta_zero_hit=('delta_zero_hit', 'mean'), perm_delta_zero_hit_sd=('delta_zero_hit', 'std'),
    perm_box_changed_mean=('box_changed', 'mean')).reset_index()
aggB.to_csv(os.path.join(HERE, 'methodB_permutation_summary.csv'), index=False, encoding='utf-8-sig')

# ------------------------------------------------------------------ ranking (same rule as T-140)
def pick(df, j, pn, col, L='3層合計'):
    return float(df[(df.feature_idx == j) & (df.period == pn) & (df.layer == L)][col].iloc[0])
recs = []
for j in range(NF):
    r = dict(feature_idx=j, feature=NAMES[j], feature_group='29特徴量' if j < 29 else '追加7信号(参考)')
    for pn in ['train', 'test']:
        for col in ['delta_hits', 'delta_hit_rate_pt', 'delta_roi_pt', 'delta_zero_hit']:
            r[f'A_{pn}_{col}'] = pick(A, j, pn, col)
        for col in ['perm_delta_hits', 'perm_delta_hits_sd', 'perm_delta_hit_rate_pt', 'perm_delta_roi_pt', 'perm_delta_roi_pt_sd', 'perm_delta_zero_hit', 'perm_delta_zero_hit_sd']:
            r[f'B_{pn}_{col}'] = pick(aggB, j, pn, col)
    H = [r['A_train_delta_hits'], r['A_test_delta_hits'], r['B_train_perm_delta_hits'], r['B_test_perm_delta_hits']]
    Rr = [r['A_train_delta_roi_pt'], r['A_test_delta_roi_pt'], r['B_train_perm_delta_roi_pt'], r['B_test_perm_delta_roi_pt']]
    r['mean_delta_hits_AB_traintest'] = float(np.mean(H)); r['mean_delta_roi_pt_AB_traintest'] = float(np.mean(Rr))
    near0 = all(abs(v) <= 2.0 for v in H) and all(abs(v) <= 3.0 for v in Rr)
    hr = all(v > 0 for v in H); rr = all(v > 0 for v in Rr)
    if near0: cls = '3. 寄与ほぼゼロ'
    elif hr and rr: cls = '1. 両軸再現（train・testとも的中＆回収率がプラス）'
    elif hr or rr: cls = '2. 片軸再現（' + ('的中のみ' if hr else '回収率のみ') + '）'
    else: cls = '4. 過学習・不安定'
    r['classification'] = cls
    recs.append(r)
RK = pd.DataFrame(recs)
RK['rank_hits'] = RK.groupby('feature_group').mean_delta_hits_AB_traintest.rank(ascending=False, method='min').astype(int)
RK['rank_roi'] = RK.groupby('feature_group').mean_delta_roi_pt_AB_traintest.rank(ascending=False, method='min').astype(int)
RK['composite_score'] = (RK.rank_hits + RK.rank_roi) / 2
for grp, sub in RK.groupby('feature_group'):
    order = sub.sort_values(['composite_score', 'mean_delta_hits_AB_traintest', 'mean_delta_roi_pt_AB_traintest'], ascending=[True, False, False]).index
    RK.loc[order, 'rank'] = np.arange(1, len(order) + 1)
RK['rank'] = RK['rank'].astype(int)
OLD = pd.read_csv(f'{IMP}/feature29_ranking.csv')[['feature', 'rank', 'classification', 'mean_delta_hits_AB_traintest', 'mean_delta_roi_pt_AB_traintest']]
OLD.columns = ['feature', 'old_rank_T140', 'old_classification_T140', 'old_mean_delta_hits', 'old_mean_delta_roi_pt']
RK = RK.merge(OLD, on='feature', how='left')
RK['rank_change_old_minus_new'] = RK.old_rank_T140 - RK['rank']
RK['target_group'] = np.where(RK.feature.isin(['body_weight', 'moist_x_body', 'body_x_sled']), '馬体重3特徴',
                       np.where(RK.feature.isin(['jockey_count', 'same_jockey_n', 'same_jockey_fin_mean', 'jockey_win_streak', 'jockey_win_rate_100']), '騎手5特徴', ''))
RK = RK.sort_values(['feature_group', 'rank'], ascending=[True, True])
num = RK.select_dtypes('number').columns.difference(['rank', 'feature_idx', 'rank_hits', 'rank_roi', 'old_rank_T140', 'rank_change_old_minus_new'])
RK[num] = RK[num].round(4)
RK.to_csv(os.path.join(HERE, 'feature29_retrained_ranking.csv'), index=False, encoding='utf-8-sig')
print(RK[['feature_group', 'rank', 'feature', 'classification', 'A_train_delta_hits', 'A_test_delta_hits', 'B_train_perm_delta_hits', 'B_test_perm_delta_hits',
          'A_train_delta_roi_pt', 'A_test_delta_roi_pt', 'B_train_perm_delta_roi_pt', 'B_test_perm_delta_roi_pt', 'A_train_delta_zero_hit', 'A_test_delta_zero_hit',
          'old_rank_T140', 'old_classification_T140', 'rank_change_old_minus_new']].round(2).to_string())

# ------------------------------------------------------------------ protection check
PROT = {'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
        'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
        'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
prot = {}
for repo in [DEPLOY, f'{V}/proposal1_prod_20261227/repo']:
    for f, hsh in PROT.items():
        p = f'{repo}/frontend/src/data/{f}'
        if os.path.exists(p):
            g = sha(p); prot[p] = dict(sha256=g, unchanged=g == hsh)
for p, v in prot.items(): print('sha256', p, v)
info = dict(baseline_reproduction=chk, leak_audit=leak, ideal_s0_recon_max_err=max_err, prev_bw=pw, protection=prot,
            modeled_le3_races=int(meta.modeled.sum()), saved_fixed_le3_races=int(((~meta.modeled) & (meta.layer == '≤3歳')).sum()))
json.dump(info, open(os.path.join(HERE, '_run_info.json'), 'w'), ensure_ascii=False, indent=1, default=str)
log('done')
