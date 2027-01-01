#!/usr/bin/env python3
# 現行本番 H_prev_all3 の各馬スコア・BOXを読み取り専用で再現し、本フォルダに保存する
import sys, json, hashlib
sys.path.insert(0, '/home/workdir/banma-hyo/validations/continuous_moisture_feature_20261228')
import numpy as np, pandas as pd
import engine as EN
OUT = '/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228'
before = EN.prot_hashes()
eng = EN.Engine()
E = eng.evaluate(np.ones(29))
print('hits', int(E.hit.sum()), 'zero', int(E.zero.sum()), 'roi', E.pay.sum()/(len(E)*600)*100)
assert int(E.hit.sum()) == 456 and int(E.zero.sum()) == 691
rows = []
mod = {r['rid']: r for r in eng.R}
for rc in eng.races:
    rid = rc['rid']
    if rc['modeled']:
        s = eng.race_scores(mod[rid], np.ones(29))
    else:
        s = rc['s0'] - np.where(rc['lowj'], 0.05 * float(np.std(rc['s0'])), 0.0) if rc['layer'] == '≤3歳' else rc['s0']
    for q, u in enumerate(rc['u']):
        rows.append(dict(rid=rid, date=rc['date'], layer=rc['layer'], modeled=bool(rc['modeled']), umaban=int(u),
                         score=float(s[q]), finish=float(rc['finish'][q]) if rc['finish'][q] is not None else np.nan,
                         lowj=bool(rc['lowj'][q]), mem=bool(rc['mem'][q]) if 'mem' in rc else None))
H = pd.DataFrame(rows)
H.to_csv(f'{OUT}/_baseline_horse_scores.csv', index=False)
meta = []
for rc in eng.races:
    meta.append(dict(rid=rc['rid'], date=rc['date'], layer=rc['layer'], modeled=bool(rc['modeled']),
                     pays=json.dumps([[list(c), y] for c, y in rc['pays']]), top3set=json.dumps(sorted(int(x) for x in rc['top3set'])),
                     deadheat=bool(rc['deadheat']), keys=json.dumps(list(map(str, rc.keys())))))
M = pd.DataFrame(meta).merge(E.rename(columns={'hit':'hit','pay':'pay','zero':'zero','box':'box'}), on=['rid','date','layer'])
M.to_csv(f'{OUT}/_baseline_race.csv', index=False)
print(H.shape, M.shape, list(eng.races[0].keys()))
after = EN.prot_hashes()
print('protected unchanged', all(v['unchanged'] for v in before.values()) and all(v['unchanged'] for v in after.values()))
