#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番再現スコアの馬単位テーブルを作る（読み取り専用入力）。
- 2023-01-02〜2026-11-07: kit frozen frame（≤3歳・重賞は kit base、≥4歳平場は SEL_PICK O_H50 base + class_up 補正）
- 2026-11-08〜2026-12-21: 保存予測（production_snapshot / posthoc）の BOX 決定スコア
"""
import json, sys, pickle, itertools
import numpy as np, pandas as pd
sys.path.insert(0, '/workspace/banma_band_winner_profiles/prevday_v2/kit')
import lib_frame as LF

OUT = '/home/workdir/banma-hyo/validations/jockey_penalty_prod_20261227'
KIT = '/workspace/banma_band_winner_profiles/prevday_v2/kit/'
LAY = {'Y': '≤3歳', 'O_normal': '≥4歳平場', 'O_graded': '重賞'}

K = LF.Frame()
R = pd.DataFrame(K.races)
F = pd.read_csv(KIT + 'features.csv.gz', usecols=['rid', 'umaban', 'name', 'layer', 'prod_score', 'mem'])
ob = np.load('/workspace/banma_seasonal_v3_20261214/outputs/o_base.npz')
bx = pickle.load(open('/workspace/banma_seasonal_why_20261214/outputs/o_boxes.pkl', 'rb'))
score = K.base.copy()
ONm_rows = np.isin(K.ri, np.where((R.layer == 'O_normal').values)[0])
delta = bx['PROD']['score'] - bx['PROD']['base']
score[ONm_rows] = ob['O_H50'][ONm_rows] + delta[ONm_rows]
assert np.allclose(score[ONm_rows], bx['O_H50']['score'][ONm_rows])

rides = pd.read_csv('/home/workdir/banma-hyo/validations/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
rk = rides.set_index(['race_id', 'umaban'])

rows = []
for i, r in R.iterrows():
    s, e = K.start[i], K.end[i]
    pays = []
    for part in str(r['pays']).split(';'):
        if part:
            combo, yen = part.split(':')
            pays.append((frozenset(int(x) for x in combo.split('-')), int(yen)))
    L = r['layer']
    method = 'age4_pl' if L == 'O_normal' else ('graded_top3' if L == 'O_graded' else 'top3')
    for k in range(s, e):
        u = int(K.u[k])
        info = rk.loc[(r['rid'], u)]
        rows.append(dict(race_id=r['rid'], date=r['date'], layer=LAY[L], method=method, umaban=u, horse=F.name[k],
                         jockey=info['jockey'], finish=info['finish'], score=float(score[k]), mem=int(K.mem[k]),
                         source='kit_replay_current_prod', pays=json.dumps([[sorted(c), y] for c, y in pays])))
kit_ids = set(R.rid)

saved = json.load(open(f'{OUT}/saved_box_scores_20261108_1221.json'))
ver = json.load(open('/home/workdir/banma-hyo/validations/pred_20261228_draft/prod_snapshot/frontend/src/data/verified_results.json'))['races']
race_layer = rides.groupby('race_id').layer.first().to_dict()
later = 0
for rec in saved:
    rid = rec['race_id']
    if rid in kit_ids or rec['date'] < '2026-11-08':
        continue
    later += 1
    bm = rec['box_method']
    method = {'age4_elo': 'age4_pl', 'card_score_age4': 'age4_pl', 'graded5_card_combined': 'graded_top3'}.get(bm, 'top3')
    sc = {int(k): v for k, v in rec['box_score'].items()}
    v = ver[rid]
    pays = [(sorted(p['combo']), int(p['yen'])) for p in v['payouts'].get('trifecta', [])]
    for e in rec['entries']:
        u = int(e['umaban'])
        if u not in sc:
            continue  # 取消・除外
        info = rk.loc[(rid, u)] if (rid, u) in rk.index else None
        rows.append(dict(race_id=rid, date=rec['date'], layer=race_layer[rid], method=method, umaban=u, horse=e['name'],
                         jockey=(info['jockey'] if info is not None else e['jockey']), finish=(info['finish'] if info is not None else np.nan),
                         score=float(sc[u]), mem=int(str(e['name']).replace(' ', '').replace('\u3000', '') == 'メムロボブサップ'),
                         source='saved_' + rec['kind'], pays=json.dumps(pays), saved_box=json.dumps(sorted(rec['saved_box']))))
df = pd.DataFrame(rows)
df.to_csv(f'{OUT}/replay_horse_scores.csv', index=False, encoding='utf-8-sig')
print('rows', len(df), 'races', df.race_id.nunique(), 'later races', later)
print(df.groupby(['source']).race_id.nunique())
print(df.groupby('layer').race_id.nunique())
print('date range', df.date.min(), df.date.max())
