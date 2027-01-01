#!/usr/bin/env python3
"""canonical_races.json（〜11月7日、読み取りのみ）＋公式月次JSON（11・12月、age4flat_lambda2/official/）＋1月2日出走表 → canonical_races_ext_y.json（このフォルダに新規）。
公式JSONの変換は build_canonical.py（消失）と同じ規則: 取消・除外・取止めは除外、完走/競走中止/失格のみ、セン→セ、moisture=馬場。出走表行は finish/body_weight/moisture なし。"""
import json, re, unicodedata, collections, sys
import pandas as pd
A4 = '/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2'; OUT = '/workspace/banma-hyo/validations/h_pipeline_extend_20270101/h_base_jan02/y_rebuild'
num = lambda s: float(re.sub(r'^[☆★△▲◇]\s*', '', unicodedata.normalize('NFKC', str(s)))) if re.fullmatch(r'[☆★△▲◇]?\s*\d+(?:\.\d+)?', unicodedata.normalize('NFKC', str(s))) else None
C = json.load(open('/workspace/banma_confidence_backtest_2023_2026/canonical_races.json')); have = {r['race_id'] for r in C}
new = []
for path in [f'{A4}/official/obihiro_2026_11.json', f'{A4}/official/obihiro_2026_12.json']:
    d = json.load(open(path)); R = {}; H = collections.defaultdict(dict); P = collections.defaultdict(list)
    key = lambda r: r['競走年月日'] + f"-R{int(r['レース番号']):02d}"
    for r in d['tables']['racelist']: R[key(r)] = r
    for e in d['tables']['horselist']: H[key(e)][int(e['馬番'])] = e
    for p in d['tables']['payback']: P[key(p)].append(p)
    for rid, r in sorted(R.items()):
        if rid in have: continue
        date = rid[:4] + '-' + rid[4:6] + '-' + rid[6:8]; ents = []
        for n, e in sorted(H[rid].items()):
            f = int(e['着順']) if str(e['着順']).isdigit() else None; st = 'finished' if f is not None else str(e['着差']).strip()
            if st not in ('finished', '競走中止', '失格'): continue
            ents.append(dict(horse_id=rid + f'-{n:02d}', name=e['馬名'], birth_date=e['生年月日'], umaban=n, gate=num(e['枠番']), sex={'セン': 'セ'}.get(e['性'], e['性']), age=num(e['齢']),
                             sled_weight=num(e['負担重量']), body_weight=num(e['馬体重']), jockey=e['騎手名'], finish=f, status=st))
        if not ents or all(x['finish'] is None for x in ents): continue
        pays = []
        for p in P[rid]:
            c = [num(p[f'３連単組番馬番{i}']) for i in (1, 2, 3)]; a = num(p['３連単払戻金（円）'])
            if all(v is not None for v in c) and a is not None: pays.append(dict(combo=[int(x) for x in c], yen=a))
        new.append(dict(race_id=rid, date=date, year=int(rid[:4]), race_no=int(r['レース番号']), name=r.get('レース名') or r.get('競走名') or '', moisture=num(r['馬場']), entries=ents, trifecta_payouts=pays, src='official_json'))
        have.add(rid)
E = pd.read_csv(f'{A4}/racecard/20270102/entries_20270102.csv')
card = []
for rid, g in E.groupby('rid'):
    ents = [dict(horse_id=rid + f'-{int(e.umaban):02d}', name=e['name'], birth_date=None, umaban=int(e.umaban), gate=float(e.gate), sex=e.sex, age=float(e.age), sled_weight=float(e.sled_weight),
                 body_weight=None, jockey=e.jockey, finish=None, status='card') for _, e in g.iterrows()]
    card.append(dict(race_id=rid, date='2027-01-02', year=2027, race_no=int(g.race_no.iloc[0]), name=g.race_name.iloc[0], moisture=None, entries=ents, trifecta_payouts=[], src='racecard', layer_card=g.layer.iloc[0]))
# 出走表の馬の生年月日は履歴の馬名から一意に補う
bb = collections.defaultdict(set)
for r in C + new:
    for e in r['entries']: bb[unicodedata.normalize('NFKC', str(e['name'])).replace(' ', '').replace('\u3000', '')].add(str(e['birth_date']))
miss = 0
for r in card:
    for e in r['entries']:
        s = bb.get(unicodedata.normalize('NFKC', str(e['name'])).replace(' ', '').replace('\u3000', ''), set())
        e['birth_date'] = next(iter(s)) if len(s) == 1 else None; miss += len(s) != 1
ALL = sorted(C + new + card, key=lambda r: r['race_id'])
json.dump(ALL, open(f'{OUT}/canonical_races_ext_y.json', 'w'), ensure_ascii=False)
print('base', len(C), 'new', len(new), min(r['date'] for r in new), max(r['date'] for r in new), 'card', len(card), 'birth unmatched', miss)
