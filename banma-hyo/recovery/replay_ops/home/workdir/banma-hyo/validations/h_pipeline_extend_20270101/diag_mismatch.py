import pandas as pd, numpy as np, json, unicodedata
V='/home/workdir/banma-hyo/validations'
R=pd.read_csv(f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv',encoding='utf-8-sig',usecols=['race_id','umaban','jockey','mem','source'])
C=json.load(open('canonical_races_ext.json'))
J={(r['race_id'],e['umaban']):e['jockey'] for r in C for e in r['entries'] if r['date']<='2026-11-07'}
R['jc']=[J.get((a,int(b))) for a,b in zip(R.race_id,R.umaban)]
R=R[R.jc.notna()]
d=R[R.jockey.fillna('')!=R.jc]
print('jockey name differ rows',len(d)); print(d.head(15).to_string())
LOWJ={'中山直樹','松本秀克','村上章'}
print('lowj differ', int(((R.jockey.isin(LOWJ))!=(R.jc.isin(LOWJ))).sum()))
print(sorted(set(R.jc[R.jc.str.contains('中山|松本|村上')]))[:20])
AB={'中山直','松本秀','村上章'}
print('abbr->full mismatch', int(((R.jc.isin(AB))!=(R.jockey.isin(LOWJ))).sum()), R[R.jc.isin(AB)].jockey.value_counts().to_dict())
