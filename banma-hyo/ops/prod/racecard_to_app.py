#!/usr/bin/env python3
"""出走表を app（calculateRows）の入力形式に合わせる（復旧版 2027-01-01）。
公式PDF（scripts/fetch_pdf_races.py --out の出力：正式馬名・騎手フルネーム・減量記号）を正とし、
NAR出馬表（fetch_racecard_kit.py の entries/meta：レース名・発走時刻・層）で名前・時刻・層を補う。
馬番ごとに馬名（NFKC）が一致しなければ止める。
使い方: racecard_to_app.py --pdf pdf.json --nar-dir <fetch_racecard_kit 出力> --date 2027-01-03 --out races_20270103.json
  --pdf を省略すると NAR だけで作る（騎手は短縮表記になるので明記）。"""
import argparse, csv, json, pathlib, unicodedata, sys
N = lambda s: unicodedata.normalize('NFKC', str(s or '')).strip()
SEX = {'牡': '牡', '牝': '牝', 'セ': 'セ', 'せん': 'セ', '騸': 'セ', 'セン': 'セ'}
ap = argparse.ArgumentParser(); ap.add_argument('--pdf'); ap.add_argument('--nar-dir', required=True)
ap.add_argument('--date', required=True); ap.add_argument('--out', required=True); a = ap.parse_args()
d8 = a.date.replace('-', ''); nd = pathlib.Path(a.nar_dir)
meta = json.loads((nd / f'meta_{d8}.json').read_text())
ent = list(csv.DictReader(open(nd / f'entries_{d8}.csv', encoding='utf-8')))
nar = {}
for e in ent: nar.setdefault(int(e['race_no']), []).append(e)
notes = []
if a.pdf:
    races = json.loads(pathlib.Path(a.pdf).read_text())
    if races[0]['race_date'] != a.date: sys.exit(f'PDFの日付が違う: {races[0]["race_date"]}')
else:
    races = []
    for rno, es in sorted(nar.items()):
        rid = f'{d8}-R{rno:02d}'
        races.append({'race_id': rid, 'race_date': a.date, 'race_no': rno, 'name': '', 'track_moisture': None, 'entries': [
            {'gate': int(e['gate']), 'umaban': int(e['umaban']), 'name': e['name'], 'sled_weight': int(e['sled_weight']), 'jockey': e['jockey'],
             'weight_reduction': None, 'sex': SEX.get(N(e['sex']), N(e['sex'])), 'age': int(e['age']), 'race_id': rid,
             'horse_id': f'{rid}-{int(e["umaban"]):02d}', 'recent_form': 0.3} for e in es]})
    notes.append('PDFなし: 騎手はNAR短縮表記・減量記号なし')
out = []
for r in races:
    rno = r['race_no']; es = {int(e['umaban']): e for e in nar.get(rno, [])}
    if len(es) != len(r['entries']): sys.exit(f'{rno}R 頭数不一致 PDF {len(r["entries"])} / NAR {len(es)}')
    for x in r['entries']:
        e = es.get(x['umaban'])
        if not e or N(e['name']) != N(x['name']): sys.exit(f'{rno}R {x["umaban"]}番 馬名不一致 PDF {x["name"]} / NAR {e and e["name"]}')
        if int(e['sled_weight']) != x['sled_weight']: notes.append(f'{rno}R {x["umaban"]}番 斤量 PDF {x["sled_weight"]} / NAR {e["sled_weight"]}')
        if x.get('sex') is None: x['sex'] = SEX.get(N(e['sex']), N(e['sex']))
        if x.get('age') is None: x['age'] = int(e['age'])
    any_e = next(iter(es.values()))
    r = dict(r); r['name'] = f'帯広{rno}R {meta["race_names"][str(rno)]}'; r['post_time'] = any_e['post_time']
    r['umanity_race_id'] = None; r['layer'] = meta['layers'][r['race_id']]
    out.append(r)
pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n')
print(json.dumps({'out': a.out, 'races': len(out), 'horses': sum(len(r['entries']) for r in out), 'notes': notes}, ensure_ascii=False))
