import pandas as pd, numpy as np, json
B='/home/workdir/banma-hyo/validations/'
U=json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
print(len(U), U[0].keys(), U[0]['horses'][0].keys(), min(r['date'] for r in U), max(r['date'] for r in U))
nm={r['rid']:(r.get('name'),r.get('age_cond'),r.get('craw')) for r in U}
br=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv')
g=br[br.layer=='重賞']
for rid in g.rid.tolist(): print(rid, nm.get(rid))
for kw in ['地吹雪','ヤングチャンピオン','ダービー','帯広記念','選抜','オープン','特別']:
  hits=[(r['rid'],r.get('name')) for r in U if kw in str(r.get('name')) and r['date']>='2024-06-01']
  print(kw, [(h[0], br.set_index('rid').layer.get(h[0])) for h in hits][:8])
S=pd.read_pickle(B+'jockey_and_sled_affinity_20261228/_starts_features.pkl')
print([j for j in S.jockey.unique() if j.startswith('尾')])
