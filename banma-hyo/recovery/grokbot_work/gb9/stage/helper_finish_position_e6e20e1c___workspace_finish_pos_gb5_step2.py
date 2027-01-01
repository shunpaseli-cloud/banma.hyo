
import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',40); pd.set_option('display.max_rows',400)
meta = pd.read_csv('/workspace/finish_pos_gb5/race_level_work.csv', dtype={'rid': str})
d = pd.read_pickle('/workspace/finish_pos_gb5/horses_work.pkl')
miss = meta[meta.hit == 0]
print(pd.crosstab(miss.cause, [miss.deadheat, miss.n_placed]))
print(pd.crosstab(miss.cause, miss.missed_positions))
# placed outside box vs n_missing
print(pd.crosstab(miss.n_missing, miss.placed_outside_box))
print(miss[miss.n_missing != miss.placed_outside_box][['rid','box','cause','closest_combo','missed_horses','n_placed','placed_outside_box','deadheat']])
for c in ['umatan_box_hit','tansho_box_hit','tansho_rank1_hit','sanrenpuku_box_hit']:
    print(c, meta[c].sum(), round(meta[c].mean()*100,2))
print(meta.top2_note.value_counts())
# deadheat 2nd races: top2 size
meta['top2n'] = meta.top2.astype(str).map(lambda s: len(s.split('-')))
print(meta.top2n.value_counts())
print(meta[meta.top2n!=2][['rid','top2','top2_note','deadheat','box']])
# check 3 deadheat races with n_missing
print(meta[meta.rid.isin(['20240720-R12','20241221-R08','20250215-R10'])][['rid','cause','closest_combo','missed_horses','missed_positions','missed_ranks']])
