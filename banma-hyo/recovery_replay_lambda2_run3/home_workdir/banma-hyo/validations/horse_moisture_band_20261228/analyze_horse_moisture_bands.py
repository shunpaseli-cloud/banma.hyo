
# =====================================================================
# 8. 補助: train だけで選んだ適性偏り馬トップ10の 2026年test 成績
# =====================================================================
S = pd.read_csv(os.path.join(HERE, 'horse_moisture_band_stats.csv'))
E = S[S.active_2026 & (S.train_starts_total >= 15) & (S.train_starts_low >= 5) & (S.train_starts_high >= 5)].copy()
E['train_side_score'] = (E.train_side_win_diff_shrunk + E.train_side_top3_diff_shrunk) / 2
cols = ['horse', 'train_starts_total', 'train_starts_low', 'train_wins_low', 'train_top3_low', 'train_starts_high', 'train_wins_high', 'train_top3_high',
        'train_side_score', 'test_starts_low', 'test_wins_low', 'test_top3_low', 'test_starts_high', 'test_wins_high', 'test_top3_high']
Ht = E.sort_values('train_side_score', ascending=False).head(10)[cols].copy(); Ht.insert(0, 'ranking', 'train_high_moisture_specialist'); Ht.insert(1, 'rank', range(1, len(Ht) + 1))
Lt = E.sort_values('train_side_score').head(10)[cols].copy(); Lt.insert(0, 'ranking', 'train_low_moisture_specialist'); Lt.insert(1, 'rank', range(1, len(Lt) + 1))
qhi, qlo = E.train_side_score.quantile(0.9), E.train_side_score.quantile(0.1)
groups = [('train_high_top10', Ht), ('train_low_top10', Lt),
          ('train_high_top10pct', E[E.train_side_score >= qhi]), ('train_low_bottom10pct', E[E.train_side_score <= qlo])]
pool = []
for gname, m in groups:
    rec = dict(group=gname, horses=len(m))
    for sd in ('low', 'high'):
        rec[f'test_starts_{sd}'] = int(m[f'test_starts_{sd}'].fillna(0).sum())
        rec[f'test_wins_{sd}'] = int(m[f'test_wins_{sd}'].fillna(0).sum())
        rec[f'test_top3_{sd}'] = int(m[f'test_top3_{sd}'].fillna(0).sum())
        rec[f'test_win_rate_{sd}'] = rec[f'test_wins_{sd}'] / rec[f'test_starts_{sd}'] if rec[f'test_starts_{sd}'] else np.nan
        rec[f'test_top3_rate_{sd}'] = rec[f'test_top3_{sd}'] / rec[f'test_starts_{sd}'] if rec[f'test_starts_{sd}'] else np.nan
    pool.append(rec)
pd.concat([Ht, Lt], ignore_index=True).to_csv(os.path.join(HERE, '_train_defined_specialists.csv'), index=False, encoding='utf-8-sig', float_format='%.4f')
POOL = pd.DataFrame(pool)
POOL.to_csv(os.path.join(HERE, '_train_defined_specialists_test2026_pooled.csv'), index=False, encoding='utf-8-sig', float_format='%.4f')
info['train_defined_eligible_active'] = int(len(E))
json.dump(info, open(os.path.join(HERE, '_run_info.json'), 'w'), ensure_ascii=False, indent=1, default=str)
print(POOL.round(4).to_string())
