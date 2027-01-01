
import pandas as pd, ast, json, os
import numpy as np
from collections import Counter, defaultdict

SRC = '/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/'
PAY = '/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228/baseline_race_outcomes.csv'
OUT = '/home/workdir/banma-hyo/validations/finish_position_breakdown_20270101/'
os.makedirs(OUT, exist_ok=False)

d = pd.read_pickle(SRC + 'horse_dataset.pkl')
r = pd.read_csv(SRC + 'race_dataset.csv')
b = pd.read_csv(PAY)
r['pays_l'] = r.pays.map(ast.literal_eval)
r['box_s'] = r.box.map(lambda s: frozenset(int(x) for x in s.split('-')))
r['t3'] = r.top3set.map(lambda s: frozenset(ast.literal_eval(s)))

# ---------- baseline reproduction ----------
base = dict(races=len(r), hits=int(r.hit.sum()), hit_rate=r.hit.mean(), pay=int(r.pay.sum()),
            roi=r.pay.sum() / (600 * len(r)),
            base_races=len(b), base_hits=int(b.hit.sum()), base_pay=int(b.pay.sum()),
            base_roi=b.pay.sum() / (600 * len(b)))
m = r.merge(b, on='rid', suffixes=('', '_b'))
base['merged'] = len(m)
base['box_equal'] = int((m.box == m.box_b).sum())
base['hit_equal'] = int((m.hit == m.hit_b).sum())
base['pay_equal'] = int((m.pay == m.pay_b).sum())
base['hit_from_pays'] = int(r.apply(lambda x: any(frozenset(c) == x.box_s for c, p in x.pays_l), axis=1).sum())
base['date_min'] = r.date.min(); base['date_max'] = r.date.max()

# ---------- per horse ----------
d = d.copy()
d['f1'] = (d.finish == 1).astype(int)
d['f2'] = (d.finish == 2).astype(int)
d['f3'] = (d.finish == 3).astype(int)
d['placed_calc'] = (d.finish <= 3).astype(int)
assert (d.placed_calc == d.placed).all()
box_by_rid = r.set_index('rid').box_s
d['inb'] = [int(u in box_by_rid[rid]) for rid, u in zip(d.rid, d.umaban)]
assert (d.inb == d.in_box).all()

# race meta
meta = r[['rid', 'date', 'year', 'layer', 'moisture', 'band_official', 'hit', 'pay', 'deadheat']].copy()
meta['band'] = meta.band_official.replace({'水分不明': '不明'})
meta['miss'] = 1 - meta.hit

# ---------- race-level finish structure ----------
horses = {rid: g for rid, g in d.groupby('rid')}
rows = []
for _, x in meta.iterrows():
    g = horses[x.rid]
    fin = dict(zip(g.umaban, g.finish))
    rank = dict(zip(g.umaban, g.model_rank))
    box = box_by_rid[x.rid]
    combos = [frozenset(c) for c, p in x_pays] if (x_pays := r_pays.get(x.rid, None)) else None
rows = []
r_pays = dict(zip(r.rid, r.pays_l))
for _, x in meta.iterrows():
    g = horses[x.rid]
    fin = dict(zip(g.umaban, g.finish))
    rank = dict(zip(g.umaban, g.model_rank))
    box = box_by_rid[x.rid]
    combos = [frozenset(c) for c, p in r_pays[x.rid]]
    placed = set(g[g.finish <= 3].umaban)
    # closest winning combo
    best = None
    for c in combos:
        miss_h = c - box
        key = (len(miss_h),)
        if best is None or key < best[0]:
            best = (key, c, miss_h)
    # ties: check if position labels differ among tied closest combos
    tied = [(c, c - box) for c in combos if len(c - box) == best[0][0]]
    lab = lambda hs: tuple(sorted(int(fin[h]) for h in hs))
    tie_diff = len(set(lab(mh) for c, mh in tied)) > 1
    c, miss_h = best[1], best[2]
    n_missing = len(miss_h)
    pos = [int(fin[h]) for h in miss_h]
    if x.hit == 1:
        cause = '的中'
    elif n_missing == 1:
        cause = {1: '1着馬だけ外した', 2: '2着馬だけ外した', 3: '3着馬だけ外した'}[pos[0]]
    elif n_missing == 2:
        cause = '2頭外した'
    else:
        cause = '3頭とも外した'
    # top-2 horses for 馬単: positions 1 and 2
    n1 = int((g.finish == 1).sum())
    if n1 >= 2:
        top2 = set(g[g.finish == 1].umaban)
        dh2 = 'deadheat_1st'
    else:
        top2 = set(g[g.finish <= 2].umaban)
        dh2 = ''
    win = set(g[g.finish == 1].umaban)
    uma_hit = int(top2 <= box)
    tan_box_hit = int(len(win & box) > 0)
    r1 = g[g.model_rank == 1].umaban.iloc[0]
    tan_rank1_hit = int(r1 in win)
    # 三連複: BOX equals a winning combo (same condition as 三連単BOX)
    trio_hit = int(any(cc == box for cc in combos))
    rows.append(dict(rid=x.rid, closest_combo='-'.join(map(str, sorted(c))), n_missing=n_missing,
                     missed_horses='-'.join(map(str, sorted(miss_h))),
                     missed_positions='-'.join(map(str, sorted(pos))),
                     missed_ranks='-'.join(str(int(rank[h])) for h in sorted(miss_h, key=lambda h: rank[h])),
                     cause=cause, tie_diff=tie_diff, n_placed=len(placed),
                     placed_outside_box=len(placed - box),
                     top2='-'.join(map(str, sorted(top2))), top2_note=dh2,
                     umatan_box_hit=uma_hit, tansho_box_hit=tan_box_hit, tansho_rank1_hit=tan_rank1_hit,
                     sanrenpuku_box_hit=trio_hit,
                     box_in_model_top3=int(box == frozenset(g[g.model_rank <= 3].umaban))))
rl = pd.DataFrame(rows)
meta = meta.merge(rl, on='rid')
print('tie_diff races', int(meta.tie_diff.sum()))
print(meta[meta.tie_diff][['rid', 'box', 'cause']])
print('sanrenpuku==hit', int((meta.sanrenpuku_box_hit == meta.hit).sum()))
print('box != model top3', meta[meta.box_in_model_top3 == 0].rid.tolist())

meta.to_csv('/workspace/finish_pos_gb5/race_level_work.csv', index=False)
d.to_pickle('/workspace/finish_pos_gb5/horses_work.pkl')
json.dump(base, open('/workspace/finish_pos_gb5/baseline.json', 'w'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(base, ensure_ascii=False, indent=1, default=str))
print(meta.cause.value_counts())
print(pd.crosstab(meta.n_missing, meta.hit))
