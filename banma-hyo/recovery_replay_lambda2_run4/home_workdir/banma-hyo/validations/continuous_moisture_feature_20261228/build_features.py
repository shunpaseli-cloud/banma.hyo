#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""連続水分・4バンド特徴の構築（発走前情報のみ）。
対象: 再計算対象の ≤3歳 modeled レース（3,795R）。履歴は同一馬の「当該レース日より前の開催日」の出走のみ（同日先行レースも含めない）。
水分: NAR公式の当日測定含水率（horse_moisture_band_20261228/_starts.pkl の moisture）。
馬体重: 本番採用済みの前走公式馬体重（H_prev_all3 の設計行列）。当日計量馬体重は使わない。
"""
import sys, os, collections
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as EN

V = EN.V
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
ST = pd.read_pickle(f'{V}/horse_moisture_band_20261228/_starts.pkl')
HS = {0.5, 1.0, 1.5}
K_BAND = 3.0      # 4バンド特徴のベイズ平滑化の事前件数
K_SLOPE = 5.0     # 傾きの収縮（事前件数）

def band4(m):
    return 0 if m < 1.5 else 1 if m < 1.8 else 2 if m < 3.0 else 3

def build():
    E = EN.Engine()
    P2 = EN.load_pack(f'{EN.IMP}/_wf_models.npz')
    PP = EN.load_pack(f'{EN.SRC}/_wf_prev_jkhist.npz')
    MOR = P2['model_of_row']
    XD = P2['design'][:, :36].astype(float); XP = PP['design'][:, :36].astype(float)
    XH = XD.copy()
    for j in EN.BW3: XH[:, j] = XP[:, j]
    KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
    st = ST.set_index(['rid', 'umaban'])
    # 履歴: 馬ごと（古い順）
    S = ST.sort_values(['date', 'race_no', 'umaban'])
    hist = collections.defaultdict(list)
    for r in S.itertuples():
        hist[r.horse_key].append((r.date, float(r.moisture), float(r.fin_score), int(r.top3), bool(r.finished)))
    rows = []
    for r in E.R:
        idx = np.array([KEY[(r['rid'], int(u))] for u in r['u']])
        s0 = np.maximum(r['raw'], 0.001) - r['pen']
        sfin = s0 - np.where(r['lowj'], 0.05 * float(np.std(s0)), 0.0)
        for h, u in enumerate(r['u']):
            i = idx[h]
            sr = st.loc[(r['rid'], int(u))]
            x = XH[i]
            rows.append(dict(rid=r['rid'], date=r['date'], u=int(u), horse_key=sr.horse_key, horse=sr.horse,
                             finish=float(r['finish'][h]), top3=int(int(u) in r['top3set']),
                             m_off=float(sr.moisture), est_moist=float(x[0]), sled=float(x[1]), prev_bw=float(x[2]), age=float(x[3]),
                             last5=float(x[17]), horse_starts=float(x[11]),
                             raw=float(r['raw'][h]), base_score=float(sfin[h]), pen=float(r['pen'][h]), lowj=bool(r['lowj'][h]),
                             same_bucket_n=float(x[20]), same_bucket_fin=float(x[21])))
    D = pd.DataFrame(rows)
    D['band'] = D.m_off.map(band4)
    # ---- 履歴特徴
    out = collections.defaultdict(lambda: np.full(len(D), np.nan))
    for n_, row in enumerate(D.itertuples()):
        past = [q for q in hist.get(row.horse_key, []) if q[0] < row.date]
        out['n_prior'][n_] = len(past)
        if not past:
            continue
        pm = np.array([q[1] for q in past]); py = np.array([q[2] for q in past]); pt = np.array([q[3] for q in past], float)
        hm, hy, ht = pm.mean(), py.mean(), pt.mean()
        out['h_fin_mean'][n_] = hy; out['h_top3_mean'][n_] = ht; out['h_m_mean'][n_] = hm
        mt = row.m_off
        # B1: 4バンド
        pb = np.array([band4(v) for v in pm]); sel = pb == row.band
        nb = int(sel.sum()); out['b1_n'][n_] = nb
        out['b1_fin'][n_] = (py[sel].sum() + K_BAND * hy) / (nb + K_BAND)
        out['b1_top3'][n_] = (pt[sel].sum() + K_BAND * ht) / (nb + K_BAND)
        out['b1_fin_d'][n_] = out['b1_fin'][n_] - hy
        out['b1_top3_d'][n_] = out['b1_top3'][n_] - ht
        # C1: 連続カーネル
        for hh in sorted(HS):
            w = np.exp(-((mt - pm) / hh) ** 2); sw = w.sum()
            tag = f'h{hh:g}'.replace('.', '')
            if sw > 1e-9:
                kf = (w * py).sum() / sw; kt = (w * pt).sum() / sw
            else:
                kf, kt = hy, ht
            out[f'c1_fin_{tag}'][n_] = kf; out[f'c1_top3_{tag}'][n_] = kt
            out[f'c1_fin_d_{tag}'][n_] = kf - hy; out[f'c1_top3_d_{tag}'][n_] = kt - ht
            out[f'c1_neff_{tag}'][n_] = sw
        # C2: 傾き（水分1%あたり着順スコア）
        vm = ((pm - hm) ** 2).sum()
        slope = ((pm - hm) * (py - hy)).sum() / vm if vm > 1e-9 else 0.0
        npr = len(past)
        out['c2_slope_raw'][n_] = slope
        out['c2_slope'][n_] = slope * npr / (npr + K_SLOPE)
        out['c2_slope_adj'][n_] = out['c2_slope'][n_] * (mt - hm)
        vt = ((pm - hm) ** 2).sum()
        slt = ((pm - hm) * (pt - ht)).sum() / vt if vt > 1e-9 else 0.0
        out['c2_slope_top3_adj'][n_] = slt * npr / (npr + K_SLOPE) * (mt - hm)
    for k, v in out.items(): D[k] = v
    # 連続交互作用（レース内で馬ごとに変わる）
    mc = D.m_off - D.m_off.mean()
    for c in ['prev_bw', 'sled', 'last5', 'age', 'horse_starts', 'h_fin_mean']:
        D[f'c2_m_x_{c}'] = D.m_off * D[c]
    D['m_off_centered'] = mc
    return E, D

if __name__ == '__main__':
    E, D = build()
    D.to_pickle(f'{HERE}/_modeled_rows_features.pkl')
    print(D.shape, D.rid.nunique())
    print(D[['n_prior', 'b1_n', 'b1_fin_d', 'c1_fin_d_h05', 'c1_fin_d_h1', 'c1_fin_d_h15', 'c2_slope_adj']].describe().T)
    print('missing', D.isna().sum()[D.isna().sum() > 0].to_dict())
    print('corr est vs official', D[['est_moist', 'm_off']].corr().iloc[0, 1], 'equal share', float((np.abs(D.est_moist - D.m_off) < 1e-9).mean()))
