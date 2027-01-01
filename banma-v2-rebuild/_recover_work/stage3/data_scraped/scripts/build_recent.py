"""Build Dec 28-30 2026 body-weight file and validation against data_ro/results_20261228_20261230.csv."""
import sys, csv, json, re
sys.path.insert(0, '/home/workdir/banma-v2-rebuild/data_scraped/scripts')
from parse_results import parse_pdf
BASE = '/home/workdir/banma-v2-rebuild/data_scraped'
files = [('raw/000000_18_0000001801_res2.pdf', '2026-12-28', 'https://banei-keiba.or.jp/data/shpdf/000000/18/0000001801/res2.pdf'),
         ('raw/pdf/2026-12-29/res2.pdf', '2026-12-29', 'https://banei-keiba.or.jp/data/shpdf/000000/18/0000001802/res2.pdf'),
         ('raw/pdf/2026-12-30/res2.pdf', '2026-12-30', 'https://banei-keiba.or.jp/data/shpdf/000000/18/0000001803/res2.pdf')]
ref = {}
for r in csv.DictReader(open('/home/workdir/banma-v2-rebuild/data_ro/results_20261228_20261230.csv', encoding='utf-8-sig')):
    ref[(r['rid'], str(int(r['umaban'])))] = r

def tsec(t):
    if not t:
        return ''
    parts = t.split('.')
    if len(parts) == 3:
        return round(int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 10, 1)
    if len(parts) == 2:
        return round(int(parts[0]) + int(parts[1]) / 10, 1)
    return ''

allh, allr, issues = [], [], []
for fn, d, url in files:
    h, r, iss = parse_pdf(f'{BASE}/{fn}', d)
    for x in h:
        x['source_url'] = url
    for x in r:
        x['source_url'] = url
    allh += h; allr += r; issues += iss

# notes (事故) -> status
import subprocess
notes = {}
for fn, d, url in files:
    txt = subprocess.run(['pdftotext', '-layout', f'{BASE}/{fn}', '-'], capture_output=True, text=True).stdout
    notes[d] = [l.strip() for l in txt.splitlines() if '事故' in l or '取消' in l or '除外' in l or '中止' in l or '失格' in l]

out = []
stats = dict(rows_parsed=len(allh), ref_rows=len(ref), key_match=0, horse_match=0, finish_match=0, time_match=0, races=len(allr),
             trifecta_combo_match=0, trifecta_pay_match=0, moisture_match=0, diffs=[])
for x in sorted(allh, key=lambda x: (x['rid'], int(x['umaban']) if x['umaban'].isdigit() else 99)):
    k = (x['rid'], x['umaban'])
    q = ref.get(k)
    status = 'finished' if x['finish_raw'] else ''
    if q:
        stats['key_match'] += 1
        if q['horse'] == x['horse']: stats['horse_match'] += 1
        else: stats['diffs'].append(['horse', k, x['horse'], q['horse']])
        f = q['finish'].split('.')[0]
        if x['finish_raw'] == f: stats['finish_match'] += 1
        else: stats['diffs'].append(['finish', k, x['finish_raw'], q['finish'], q['status']])
        ts = tsec(x['time_raw'])
        if (q['time_sec'] == '' and ts == '') or (q['time_sec'] != '' and ts != '' and abs(float(q['time_sec']) - ts) < 0.05):
            stats['time_match'] += 1
        else:
            stats['diffs'].append(['time', k, x['time_raw'], q['time_sec'], q['status']])
        status = q['status']
    bw = x['body_weight']
    out.append(dict(rid=x['rid'], date=x['date'], race_no=x['race_no'], umaban=x['umaban'], horse_id=f"{x['rid']}-{int(x['umaban']):02d}",
                    horse=x['horse'], gate=x['gate'], sex=x['sex'], age=x['age'], body_weight_today=bw if bw not in ('', '0') else '',
                    body_weight_raw=bw, sled_weight=x['sled_weight'], weight_reduction_mark=x['sled_mark'],
                    finish=x['finish_raw'], status_ref=status, time_raw=x['time_raw'], time_sec=tsec(x['time_raw']),
                    source_url=x['source_url']))
for x in allr:
    ks = [v for (rid, u), v in ref.items() if rid == x['rid']]
    if not ks: continue
    q = ks[0]
    if x['trifecta_combos'] == q['trifecta_combo']: stats['trifecta_combo_match'] += 1
    else: stats['diffs'].append(['combo', x['rid'], x['trifecta_combos'], q['trifecta_combo']])
    if x['trifecta_yen_per_100'] == q['trifecta_yen_per_100']: stats['trifecta_pay_match'] += 1
    else: stats['diffs'].append(['pay', x['rid'], x['trifecta_yen_per_100'], q['trifecta_yen_per_100']])
    if x['moisture_pct_postrace'] == q['official_moisture_pct_postrace']: stats['moisture_match'] += 1
missing = sorted(set(ref) - {(x['rid'], x['umaban']) for x in allh})
stats['missing_keys'] = missing
cols = list(out[0].keys())
with open(f'{BASE}/body_weight_20261228_20261230.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)
rcols = ['rid','date','race_no','post_time','weather','moisture_pct_postrace','n_listed','trifecta_combos','trifecta_yen_per_100','source_url']
with open(f'{BASE}/results_races_20261228_20261230.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=rcols, extrasaction='ignore'); w.writeheader(); w.writerows(sorted(allr, key=lambda x: x['rid']))
stats['notes'] = notes
stats['issues'] = issues
json.dump(stats, open(f'{BASE}/validation_recent.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in stats.items() if k != 'notes'}, ensure_ascii=False, indent=1))
for d, v in notes.items():
    print(d, v)
print('rows', len(out), 'bw blank', sum(1 for o in out if not o['body_weight_today']))
