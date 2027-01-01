#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-148 共通エンジン: 新本番 H_prev_all3（保護モデル3ファイル＋前走公式馬体重＋after_y_only騎手履歴）の
≤3歳 modeled レースについて、各馬の raw と 29特徴（＋追加7信号）の線形寄与を作り、
29特徴への乗数 m（29次元）を与えたときのスコア・BOX・的中/払戻/0頭絡みを高速に再計算する。
入力は読み取り専用。再学習はしない（日次WFモデルの係数は保護モデル相当のまま）。
"""
import sys, os, json, hashlib
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
SRC = f'{V}/retrain_prevweight_jockey_20261228'
IMP = f'{V}/feature29_importance_20261227'
sys.path.insert(0, IMP)
import baseline_check as BC

STAKE = 600
FEATS29 = ["est_moist", "sled_weight", "body_weight", "age", "sex_male", "sex_gelding", "field", "race_no", "gate", "umaban", "jockey_count", "horse_starts", "horse_prev_fin_mean", "moist_x_body", "moist_x_sled", "body_x_sled", "last5_fin_std", "last5_fin_mean", "same_jockey_n", "same_jockey_fin_mean", "same_moist_bucket_n", "same_moist_bucket_fin_mean", "sled_change_prev", "sled_change_vs_last3mean", "horse_win_streak", "horse_win_rate_10", "jockey_win_streak", "jockey_win_rate_100", "is_grade"]
EX7 = ["form_last1", "form_slope", "top3_streak", "class_up", "class_down", "wet_x_class_up", "sled_rel_band"]
BW3 = [2, 13, 15]

def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
PROT_EXPECT = {'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
               'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
               'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
def prot_hashes():
    out = {}
    for repo in [f'{V}/pipeline_deploy_20261228/repo', f'{V}/proposal1_prod_20261227/repo', f'{V}/prev_weight_prod_deploy_20261228/repo']:
        for f, h in PROT_EXPECT.items():
            p = f'{repo}/frontend/src/data/{f}'
            g = sha(p); out[p] = dict(sha256=g, unchanged=g == h)
    return out

def load_pack(p):
    z = np.load(p, allow_pickle=True)
    return {k: z[k] for k in z.files}

class Engine:
    def __init__(self):
        P2 = load_pack(f'{IMP}/_wf_models.npz')
        PP = load_pack(f'{SRC}/_wf_prev_jkhist.npz')
        MOR = P2['model_of_row']
        IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
        KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
        BX = pd.read_csv(f'{SRC}/_race_boxes_by_condition.csv', encoding='utf-8-sig').set_index('rid')
        races = BC.load_races()
        XD = P2['design'][:, :36].astype(float)
        XP = PP['design'][:, :36].astype(float)
        XH = XD.copy()
        for j in BW3: XH[:, j] = XP[:, j]
        self.races = races
        self.R = []   # modeled races
        for k, rc in enumerate(races):
            rc['modeled'] = bool(BX.loc[rc['rid'], 'modeled'])
            rc['k'] = k
            if not rc['modeled']:
                continue
            idx = np.array([KEY[(rc['rid'], int(u))] for u in rc['u']])
            assert (MOR[idx] >= 0).all() and rc['layer'] == '≤3歳'
            n = len(idx); raw = np.empty(n); C = np.zeros((n, 36))
            for h in range(n):
                m = MOR[idx[h]]; hi = P2['kind'][m] == 'hi'
                x = XH[idx[h]]; w = 72 if hi else 36
                xx = np.concatenate([x, x]) if hi else x
                mu = P2['mu'][m, :w]; sd = np.maximum(P2['sd'][m, :w], 1e-9); b = P2['b'][m]
                z = (np.where(np.isnan(xx), mu, xx) - mu) / sd
                c = b[1:w + 1] * z
                raw[h] = b[0] + c.sum()
                C[h] = c[:36] + (c[36:] if hi else 0.0)
            hs = XD[idx, 24]
            pen = np.where(rc['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))
            fin = rc['finish']
            order = [int(np.where(rc['u'] == u)[0][0]) for u in sorted(rc['top3set'], key=lambda u: fin[np.where(rc['u'] == u)[0][0]])]
            self.R.append(dict(k=k, rid=rc['rid'], date=rc['date'], raw=raw, C=C, pen=pen, lowj=rc['lowj'], u=rc['u'],
                               top3=order, finish=fin, pays=rc['pays'], paysets=rc['paysets'], top3set=rc['top3set'], deadheat=rc['deadheat']))
        # race-level meta for all races
        self.meta = pd.DataFrame(dict(rid=[r['rid'] for r in races], date=[r['date'] for r in races], layer=[r['layer'] for r in races]))
        self.BX = BX
        # fixed (non-modeled) race outcomes under baseline final score
        self.fixed = {}
        for rc in races:
            if rc['modeled']: continue
            s = rc['s0'] - np.where(rc['lowj'], 0.05 * float(np.std(rc['s0'])), 0.0) if rc['layer'] == '≤3歳' else rc['s0']
            bidx = BC.box_idx(rc, s)
            b, hit, pay, cat = BC.outcome(rc, bidx)
            self.fixed[rc['k']] = (hit, pay, int(cat == '0頭絡み'), '-'.join(map(str, sorted(b))))

    # ---------- scoring ----------
    def race_scores(self, r, m):
        m = np.asarray(m, float)
        raw = r['raw'] + r['C'][:, :29] @ (m - 1.0)
        s0 = np.maximum(raw, 0.001) - r['pen']
        return s0 - np.where(r['lowj'], 0.05 * float(np.std(s0)), 0.0)

    def evaluate(self, m, detail=False):
        """全6,979Rの hit/pay/zero を返す（modeled 以外は固定）。"""
        n = len(self.races)
        hit = np.zeros(n, int); pay = np.zeros(n); zero = np.zeros(n, int); box = [''] * n
        for k, v in self.fixed.items():
            hit[k], pay[k], zero[k], box[k] = v
        for r in self.R:
            s = self.race_scores(r, m)
            order = sorted(range(len(s)), key=lambda q: (-s[q], r['u'][q]))
            b = frozenset(int(r['u'][q]) for q in order[:3])
            hp = [y for c, y in r['pays'] if c == b]
            k = r['k']
            hit[k] = 1 if hp else 0
            pay[k] = sum(hp)
            kk = len(b & r['top3set'])
            zero[k] = int((not hp) and (not r['deadheat']) and kk == 0)
            box[k] = '-'.join(map(str, sorted(b)))
        E = self.meta.copy()
        E['hit'] = hit; E['pay'] = pay; E['zero'] = zero; E['box'] = box
        return E

    @staticmethod
    def _ll_one(e, Z, idx, kind):
        i, j, kk = idx
        if kind == 'top3':
            return float(np.log(e[i]) + np.log(e[j]) + np.log(e[kk]) - 3 * np.log(Z))
        return float(np.log(e[i]) - np.log(Z) + np.log(e[j]) - np.log(Z - e[i]) + np.log(e[kk]) - np.log(Z - e[i] - e[j]))

    # ---------- likelihoods (modeled races only) ----------
    def loglik(self, m, period, kind):
        """period: callable(date)->bool。kind: 'pl'（1〜3着の順序尤度）/ 'top3'（3着内3頭のソフトマックス対数尤度の和）"""
        tot = 0.0; cnt = 0
        for r in self.R:
            if not period(r['date']): continue
            s = self.race_scores(r, m)
            s = s - s.max(); e = np.exp(s); Z = e.sum()
            if r['deadheat'] or len(r['top3']) != 3:
                # 同着: 払戻対象となった各三連単組について同じ尤度を計算し平均
                vals = []
                for cs in r['paysets']:
                    idx = [int(np.where(r['u'] == u)[0][0]) for u in cs]
                    idx = sorted(idx, key=lambda q: r['finish'][q])
                    vals.append(self._ll_one(e, Z, idx, kind))
                tot += float(np.mean(vals))
            else:
                tot += self._ll_one(e, Z, r['top3'], kind)
            cnt += 1
        return tot, cnt

PERIODS = {
    'inner_train_2023_2024': lambda d: d <= '2024-12-31',
    'inner_val_2025': lambda d: '2025-01-01' <= d <= '2025-12-31',
    'train_2023_2025': lambda d: d <= '2025-12-31',
    'test_2026': lambda d: d >= '2026-01-01',
    'all_2023_2026': lambda d: d >= '2023-01-01',
}
LAYERS = ['≤3歳', '≥4歳平場', '重賞', '3層合計']

def agg(E, m):
    n = int(m.sum()); h = int(E.hit[m].sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 4) if n else np.nan,
                roi_pct=round(float(E.pay[m].sum()) / (n * STAKE) * 100, 4) if n else np.nan,
                zero=int(E.zero[m].sum()))

def metrics_rows(name, E, base=None):
    rows = []
    for pn, f in PERIODS.items():
        pm = E.date.map(f).values
        for L in LAYERS:
            mm = pm if L == '3層合計' else pm & (E.layer == L).values
            a = agg(E, mm)
            row = dict(candidate=name, period=pn, layer=L, **a)
            if base is not None:
                b = agg(base, mm)
                row.update(d_hits_vs_base=a['hits'] - b['hits'], d_roi_pt_vs_base=round(a['roi_pct'] - b['roi_pct'], 4), d_zero_vs_base=a['zero'] - b['zero'],
                           box_changed_vs_base=int((E.box[mm].values != base.box[mm].values).sum()))
            rows.append(row)
    return rows

def pick(E, period, layer='3層合計'):
    f = PERIODS[period]
    pm = E.date.map(f).values
    mm = pm if layer == '3層合計' else pm & (E.layer == layer).values
    return agg(E, mm)
