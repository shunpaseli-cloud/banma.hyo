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
