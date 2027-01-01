#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, pickle, hashlib, subprocess
import numpy as np, pandas as pd
OUT = '/home/workdir/banma-hyo/validations/miss_proposals_backtest_20261227'
V = '/home/workdir/banma-hyo/validations'
S1 = pickle.load(open(f'{OUT}/_stage1.pkl', 'rb')); S2 = pickle.load(open(f'{OUT}/_stage2.pkl', 'rb'))
G = pd.DataFrame(S1['grid_rows']); P5 = S2['P5']; C = S2['C']; GL = S2['GL']; BASE = S1['BASE']; PRE = S1['PRE']; best = S1['best']
G2 = G.copy(); G2.insert(0, 'section', 'grid')
P5b = P5.copy(); P5b.insert(0, 'section', 'proposal5')
C2 = C.copy(); C2.insert(0, 'section', 'frozen_and_combo')
allg = pd.concat([G2, P5b, C2], ignore_index=True)
allg.to_csv(f'{OUT}/grid_results.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
GL.to_csv(f'{OUT}/gained_lost_races.csv', index=False, encoding='utf-8-sig')
S2['ref'].to_csv(f'{OUT}/reference_nonfrozen_test_plus1.csv', index=False, encoding='utf-8-sig')

def row_of(df, variant, period, layer='3層合計', proposal=None):
    m = (df.variant == variant) & (df.period == period) & (df.layer == layer)
    if proposal: m &= df.proposal == proposal
    return df[m].iloc[0]

rows = []
for p in ['案1', '案2', '案3', '案4']:
    v = best[p]
    rec = dict(proposal=p, frozen_variant=v, selection='train的中数→0頭絡み削減→参考ROI')
    for pn, tag in [('train_2023_2025', 'train'), ('test_2026', 'test'), ('test_2026_11_12', 'novdec'), ('all', 'all')]:
        r = row_of(G, v, pn, proposal=p)
        rec[f'{tag}_hits'] = int(r.hits); rec[f'{tag}_base_hits'] = int(r.base_hits); rec[f'{tag}_diff'] = int(r.diff_hits)
        rec[f'{tag}_k0'] = int(r.n_0頭絡み); rec[f'{tag}_base_k0'] = int(r.base_n_0頭絡み)
        rec[f'{tag}_k1'] = int(r.n_1頭絡み); rec[f'{tag}_base_k1'] = int(r.base_n_1頭絡み)
        rec[f'{tag}_k2'] = int(r.n_2頭絡み); rec[f'{tag}_base_k2'] = int(r.base_n_2頭絡み)
        rec[f'{tag}_roi'] = round(r.roi_pct, 2); rec[f'{tag}_base_roi'] = round(r.base_roi_pct, 2)
        for L in ['≤3歳', '≥4歳平場', '重賞']:
            rl = row_of(G, v, pn, L, p)
            rec[f'{tag}_diff_{L}'] = int(rl.diff_hits)
    rec['test_gained'] = int(row_of(G, v, 'test_2026', proposal=p).gained); rec['test_lost'] = int(row_of(G, v, 'test_2026', proposal=p).lost)
    rec['meets_adoption_test_plus1'] = rec['test_diff'] >= 1
    rows.append(rec)
# proposal 5
b5 = S2['best5']
a = P5[(P5.proposal == '案5①全レース') & (P5.variant == b5)].set_index('period')
b = P5[(P5.proposal == '案5②保存推奨252R') & (P5.variant == b5) & (P5.action == '推奨から除外')].iloc[0]
rows.append(dict(proposal='案5', frozen_variant=b5, selection='train: 除外対象レースの的中率が最小（除外≥30R）',
                 train_hits=int(a.loc['train_2023_2025', 'all_hits']), test_hits=int(a.loc['test_2026', 'all_hits']),
                 note='買い目不変のため三連単BOX的中数は変化しない', meets_adoption_test_plus1=False,
                 p5_train_excluded=int(a.loc['train_2023_2025', 'excluded_races']), p5_train_excluded_hits=int(a.loc['train_2023_2025', 'excluded_hits']),
                 p5_test_excluded=int(a.loc['test_2026', 'excluded_races']), p5_test_excluded_hits=int(a.loc['test_2026', 'excluded_hits']),
                 p5_saved_rec_before=int(b.rec_before_n), p5_saved_rec_hits_before=int(b.rec_before_hits),
                 p5_saved_rec_after=int(b.rec_after_n), p5_saved_rec_hits_after=int(b.rec_after_hits)))
for v in C.variant.unique():
    if '+' not in v: continue
    rec = dict(proposal='組合せ', frozen_variant=v, selection='凍結条件同士の組合せ（train選定ではない・探索）')
    for pn, tag in [('train_2023_2025', 'train'), ('test_2026', 'test'), ('test_2026_11_12', 'novdec'), ('all', 'all')]:
        r = row_of(C, v, pn)
        rec[f'{tag}_hits'] = int(r.hits); rec[f'{tag}_base_hits'] = int(r.base_hits); rec[f'{tag}_diff'] = int(r.diff_hits)
        rec[f'{tag}_k0'] = int(r.n_0頭絡み); rec[f'{tag}_base_k0'] = int(r.base_n_0頭絡み)
        rec[f'{tag}_roi'] = round(r.roi_pct, 2); rec[f'{tag}_base_roi'] = round(r.base_roi_pct, 2)
        for L in ['≤3歳', '≥4歳平場', '重賞']:
            rec[f'{tag}_diff_{L}'] = int(row_of(C, v, pn, L).diff_hits)
    rec['test_gained'] = int(row_of(C, v, 'test_2026').gained); rec['test_lost'] = int(row_of(C, v, 'test_2026').lost)
    rec['meets_adoption_test_plus1'] = rec['test_diff'] >= 1
    rows.append(rec)
SUM = pd.DataFrame(rows)
SUM.to_csv(f'{OUT}/best_per_proposal_summary.csv', index=False, encoding='utf-8-sig')

# integrity
before = json.load(open(f'{OUT}/_integrity_before.json'))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
after = {p: sha(p) for p in before}
repo = f'{V}/jockey_penalty_prod_20261227/repo'
heads = {k: subprocess.run(['git', '-C', repo, 'rev-parse', k], capture_output=True, text=True).stdout.strip() for k in ['HEAD', 'origin/main', 'origin/gh-pages']}
integ = dict(before=before, after=after, unchanged=before == after, git=heads)
json.dump(integ, open(f'{OUT}/integrity.json', 'w'), ensure_ascii=False, indent=1)
print('unchanged', before == after, heads)
print(SUM[['proposal', 'frozen_variant', 'train_diff', 'test_diff', 'novdec_diff', 'all_diff', 'meets_adoption_test_plus1']].to_string())
