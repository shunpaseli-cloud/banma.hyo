"""Download official result PDFs (res2; res1 kept only if already present) and priority files.
Order: Dec 29/30 2026 results first, then res2 for 2019-2021. Cached files are skipped."""
import sys, json
sys.path.insert(0, '/home/workdir/banma-v2-rebuild/data_scraped/scripts')
from fetch_lib import fetch, RAW
idx = json.load(open(RAW/'index'/'pdf_index.json'))
pri, rest = [], []
for i in idx:
    d = i['date']
    for l in i['links']:
        name = l.split('/')[-1]
        if d in ('2026-12-29', '2026-12-30') and name.startswith('res'):
            pri.append((d, l))
        elif '2019-01-01' <= d <= '2021-12-31' and name == 'res2.pdf':
            rest.append((d, l))
jobs = pri + rest
print('jobs', len(jobs), flush=True)
errs = []
for n, (d, l) in enumerate(jobs, 1):
    url = 'https://banei-keiba.or.jp/' + l
    dest = RAW/'pdf'/d/(l.split('/')[-1])
    body, st, rec = fetch(url, dest)
    if st == 'error':
        errs.append((d, l, rec))
    if n % 25 == 0:
        print(n, d, st, 'errs', len(errs), flush=True)
print('DONE errs', len(errs), errs[:10], flush=True)
