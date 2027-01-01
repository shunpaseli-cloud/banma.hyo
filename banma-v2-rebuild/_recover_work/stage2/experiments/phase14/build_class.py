"""Phase14: レース条件（クラス）表を作る。races_unified.json（〜2026年11月7日頃）＋ 11月14日以降の出走表JSON ＋ 11月8日の予測スナップショット。"""
import json, glob, re, unicodedata
import pandas as pd
U = json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
rows = [dict(rid=x['rid'], date=x['date'], name=x['name'], cls=x['craw'], src='unified') for x in U]
have = {r['rid'] for r in rows}
for f in sorted(glob.glob('/tmp/banma_head_wt/frontend/public/racecards/racecard_2026-1[12]-*.json')):
    j = json.load(open(f))
    for r in j['races']:
        if r['race_id'] not in have:
            rows.append(dict(rid=r['race_id'], date=r['race_date'], name=r.get('race_name'), cls=r.get('class'), src='racecard'))
            have.add(r['race_id'])
s = json.load(open('/tmp/audit_build_check/prediction-history/pred-20261108T064040JST-7b54ee8ddc00/prediction-snapshot.json'))
def walk(o):
    if isinstance(o, dict):
        if 'race_name' in o and isinstance(o['race_name'], str) and o['race_name'].startswith('帯広'):
            yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)
seen = {}
for o in walk(s):
    nm = unicodedata.normalize('NFKC', o['race_name'])
    m = re.match(r'帯広(\d+)R', nm)
    if not m: continue
    rid = '20261108-R%02d' % int(m.group(1))
    seen[rid] = nm
for rid, nm in sorted(seen.items()):
    if rid not in have:
        rows.append(dict(rid=rid, date='2026-11-08', name=nm, cls=nm, src='snapshot_name'))
        have.add(rid)
C = pd.DataFrame(rows)
C.to_csv('race_class_raw.csv', index=False)
T = pd.read_pickle('../phase6/feat_base_noext.pkl')
R = T.groupby('rid').agg(date=('date', 'first'), layer=('layer', 'first')).reset_index()
m = R.merge(C, on='rid', how='left')
print('races', len(R), 'class missing', int(m.cls.isna().sum()))
print(m[m.cls.isna()][['rid', 'date_x', 'layer']].to_string())
print(m[m.src == 'snapshot_name'][['rid', 'name']].to_string())
print(m.groupby('src').size())
