#!/usr/bin/env python3
"""ハイブリッド評価・前向き割り当て・4通り比較・ブートストラップ。race_level_base_p4.csv（step1出力）を読む。"""
import json
import numpy as np, pandas as pd
OUT = '/home/workdir/banma-hyo/validations/layer_hybrid_prod_p4_20270101/'
STAKE = 600
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
D = pd.read_csv(OUT + 'race_level_base_p4.csv')
D['year'] = D.date.str[:4].astype(int)

def apply(df, p4_layers):
    df = df.copy()
    use = df.layer.isin(p4_layers)
    df['box_h'] = np.where(use, df.box_p4, df.box)
    df['h'] = np.where(use, df.p4_h, df.base_h)
    df['p'] = np.where(use, df.p4_p, df.base_p)
    df['z'] = np.where(use, df.p4_z, df.base_z)
    df['src'] = np.where(use, 'P4', '基準')
    return df

def met(g):
    n = len(g)
    if n == 0: return dict(races=0, hits=0, roi=None, zero=0, roi_ex_top3=None)
    P = g.p.values; top = np.sort(P)[::-1][:3]
    return dict(races=n, hits=int(g.h.sum()), roi=round(P.sum() / (n * STAKE) * 100, 2), zero=int(g.z.sum()),
                roi_ex_top3=round((P.sum() - top.sum()) / ((n - 3) * STAKE) * 100, 2) if n > 3 else None)

F = D[(D.date >= '2024-01-01') & (D.date <= '2026-12-21')].copy()

# ---------- 前向き割り当て ----------
def stats(g, pre):
    n = len(g)
    return int(g[pre + '_h'].sum()), (g[pre + '_p'].sum() / (n * STAKE) * 100 if n else np.nan), n

assign_rows = []
wf_parts = []
for Y in [2024, 2025, 2026]:
    prior = D[(D.year < Y) & D.box_p4.notna()]
    chosen = []
    for L in LAYERS:
        g = prior[prior.layer == L]
        bh, br, n = stats(g, 'base'); ph, pr, _ = stats(g, 'p4')
        pick = 'P4' if (ph >= bh and pr >= br and (ph > bh or pr > br)) else '基準'
        if pick == 'P4': chosen.append(L)
        assign_rows.append(dict(eval_year=Y, prior_period=f"{prior.date.min()}〜{prior.date.max()}", layer=L, prior_races=n,
                                base_hits=bh, base_roi=round(br, 2), p4_hits=ph, p4_roi=round(pr, 2), chosen=pick))
    y = D[D.year == Y]
    part = apply(y, chosen); part['wf_choice'] = '+'.join(chosen) if chosen else 'なし'
    wf_parts.append(part)
WF = pd.concat(wf_parts)
A = pd.DataFrame(assign_rows)
A.to_csv(OUT + 'walkforward_assignment.csv', index=False)
print(A.to_string())

# 参考: 2023年後半だけの層別（2024年の判断材料）と、2023年後半〜各年の累積
variants = {
    '基準（全部基準）': [],
    '≥4歳平場だけP4': ['≥4歳平場'],
    '重賞だけP4': ['重賞'],
    '≥4歳平場＋重賞をP4（提案）': ['≥4歳平場', '重賞'],
    '全部P4': LAYERS,
    '≤3歳だけP4': ['≤3歳'],
}
V = {k: apply(F, v) for k, v in variants.items()}
V['前向き割り当て（各年の直前までで決定）'] = WF[WF.date >= '2024-01-01'].copy()

# ---------- 全体・層別 ----------
rows = []
for name, df in V.items():
    for L in ['全体'] + LAYERS:
        g = df if L == '全体' else df[df.layer == L]
        rows.append(dict(variant=name, layer=L, **met(g), changed_races=int((g.box_h != g.box).sum())))
S = pd.DataFrame(rows)
b = S[S.variant == '基準（全部基準）'].set_index('layer')
S['d_hits'] = [r.hits - b.loc[r.layer, 'hits'] for r in S.itertuples()]
S['d_roi'] = [round(r.roi - b.loc[r.layer, 'roi'], 2) for r in S.itertuples()]
S['d_roi_ex_top3'] = [round(r.roi_ex_top3 - b.loc[r.layer, 'roi_ex_top3'], 2) for r in S.itertuples()]
S['both_ge_base'] = (S.d_hits >= 0) & (S.d_roi >= 0)
S.to_csv(OUT + 'summary_overall_layers.csv', index=False)
print(S.to_string())

# ---------- 内訳 ----------
rows = []
for dim, col in [('年', 'year'), ('半期', 'half'), ('水分帯(発走前)', 'band_prerace')]:
    for name, df in V.items():
        for key, g in df.groupby(col):
            rows.append(dict(dim=dim, key=key, variant=name, scope='全体', **met(g)))
        for (L, key), g in df.groupby(['layer', col]):
            rows.append(dict(dim=dim, key=key, variant=name, scope=L, **met(g)))
BD = pd.DataFrame(rows)
bb = BD[BD.variant == '基準（全部基準）'].set_index(['dim', 'key', 'scope'])
BD['d_hits'] = [r.hits - bb.loc[(r.dim, r.key, r.scope), 'hits'] for r in BD.itertuples()]
BD['d_roi'] = [round(r.roi - bb.loc[(r.dim, r.key, r.scope), 'roi'], 2) if r.roi is not None else None for r in BD.itertuples()]
BD.to_csv(OUT + 'breakdown_year_half_moisture.csv', index=False)
pd.set_option('display.width', 250)
print(BD[BD.scope == '全体'].to_string())
print(BD[(BD.scope != '全体') & (BD.variant.isin(['基準（全部基準）', '≥4歳平場＋重賞をP4（提案）', '前向き割り当て（各年の直前までで決定）']))].to_string())

# ---------- ブートストラップ（開催日ブロック） ----------
def boot(df, B=2000, seed=42):
    ud, inv = np.unique(df.date.values, return_inverse=True)
    nd = len(ud)
    n_d = np.bincount(inv, minlength=nd).astype(float)
    dh = np.bincount(inv, weights=(df.h - df.base_h).astype(float), minlength=nd)
    dp = np.bincount(inv, weights=(df.p - df.base_p).astype(float), minlength=nd)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nd, size=(B, nd))
    N = n_d[idx].sum(1)
    hits = dh[idx].sum(1)
    rr = dp[idx].sum(1) / (N * STAKE) * 100
    return dict(meeting_days=nd,
                d_hits=int((df.h - df.base_h).sum()), d_hits_lo=float(np.percentile(hits, 2.5)), d_hits_hi=float(np.percentile(hits, 97.5)),
                p_hits_le0=float((hits <= 0).mean()),
                d_roi=round(float((df.p - df.base_p).sum() / (len(df) * STAKE) * 100), 2),
                d_roi_lo=round(float(np.percentile(rr, 2.5)), 2), d_roi_hi=round(float(np.percentile(rr, 97.5)), 2),
                p_roi_le0=float((rr <= 0).mean()),
                p_both_ge=float(((hits >= 0) & (rr >= 0)).mean()))
rows = []
for name, df in V.items():
    if name.startswith('基準'): continue
    for L in ['全体'] + LAYERS:
        g = df if L == '全体' else df[df.layer == L]
        rows.append(dict(variant=name, layer=L, **boot(g)))
BO = pd.DataFrame(rows)
BO.to_csv(OUT + 'bootstrap_meeting_day.csv', index=False)
print(BO.round(3).to_string())

# 上位3レースの寄与
rows = []
for name, df in V.items():
    d = df.p.sum() - df.base_p.sum()
    top = df.assign(dp=df.p - df.base_p).sort_values('dp', ascending=False).head(3)
    rows.append(dict(variant=name, net_pay_diff=float(d), top3_gain_sum=float(top.dp.sum()),
                     top3_races=';'.join(f"{r.rid}:{int(r.dp)}" for r in top.itertuples()),
                     share_top3=round(float(top.dp.sum() / d), 3) if d > 0 else None))
pd.DataFrame(rows).to_csv(OUT + 'top3_contribution.csv', index=False)
print(pd.DataFrame(rows).to_string())
