import sys, glob, json, importlib.util
spec = importlib.util.spec_from_file_location('f', '/workspace/gb8_racecard/fetch_racecard_kit.py'); f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
kws = f.grade_keywords()
import csv
prod = {}
for d in ['20261228','20261229','20261230']:
    for r in csv.DictReader(open(f'/home/workdir/banma-hyo/shadow_records/prod_backfill_20261228_30/days/{d}/prod/races.csv', encoding='utf-8')):
        prod[r['race_id']] = r
for r in csv.DictReader(open('/home/workdir/banma-hyo/shadow_records/prod_preview_20270102/prod/20270102/races.csv', encoding='utf-8')):
    prod[r['race_id']] = r
LJ = {'≤3歳':'Y','≥4歳平場':'O_normal','重賞':'O_graded'}
cards = {}
for d in ['20261228','20261229','20261230','20270102']:
    c = json.load(open(f'/home/workdir/banma-hyo/ops/cache/pdf/racecard_{d}.json'))
    for r in c['races']:
        cards[r['race_id']] = r
bad = 0
for p in sorted(glob.glob('/tmp/lambda_t172/nar/deba_*.html')):
    fn = p.split('/')[-1]; date = fn[5:15]; no = int(fn[17:19])
    h = open(p, encoding='utf-8').read()
    try:
        r = f.parse_deba(h, date, no)
    except Exception as e:
        print('PARSE FAIL', fn, e); bad += 1; continue
    rid = date.replace('-','') + f'-R{no:02d}'
    hs = r['horses']; ages=[x['age'] for x in hs]
    layer = 'O_graded' if f.is_graded(r['race_name'], kws) else ('Y' if min(ages) <= 3 else 'O_normal')
    pr = prod.get(rid); cd = cards.get(rid)
    msg = []
    if pr:
        if LJ[pr['layer']] != layer: msg.append(f"layer {layer} vs prod {pr['layer']}")
        if int(pr['field_size']) != len(hs): msg.append(f"field {len(hs)} vs prod {pr['field_size']}")
    if cd:
        cn = {e['umaban']: e for e in cd['entries']}
        if len(cn) != len(hs): msg.append(f"n {len(hs)} vs pdf {len(cn)}")
        for x in hs:
            e = cn.get(x['umaban'])
            if not e: msg.append(f"missing {x['umaban']}"); continue
            if e['name'] != x['name']: msg.append(f"name {x['umaban']} {x['name']} vs {e['name']}")
            if e.get('age') != x['age']: msg.append(f"age {x['umaban']} {x['age']} vs {e.get('age')}")
            if e.get('sex') and e['sex'] != x['sex'][0]: msg.append(f"sex {x['umaban']} {x['sex']} vs {e['sex']}")
            if e.get('sled_weight') != x['sled_weight']: msg.append(f"sled {x['umaban']} {x['sled_weight']} vs {e.get('sled_weight')}")
            if str(e.get('gate')) != x['gate']: msg.append(f"gate {x['umaban']} {x['gate']} vs {e.get('gate')}")
            if e.get('jockey') and e['jockey'].replace('☆','') != x['jockey'].replace('☆',''): msg.append(f"jockey {x['umaban']} {x['jockey']} vs {e['jockey']}")
    ch = [(x['umaban'], x['change_info']) for x in hs if x['change_info']]
    print(fn, r['race_name'], r['post_time'], len(hs), layer, 'OK' if not msg else msg, ch if ch else '')
    bad += bool(msg)
print('bad', bad)
