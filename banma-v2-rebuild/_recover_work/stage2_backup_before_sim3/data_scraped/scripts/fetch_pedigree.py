"""Download official horse profile pages and extract sire, dam, dam's sire.
Resumes from cached pages. Interval >= 1.5s."""
import csv, json, re, sys, time
from pathlib import Path
sys.path.insert(0, '/home/workdir/banma-v2-rebuild/data_scraped/scripts')
from fetch_lib import fetch, RAW

BASE = Path('/home/workdir/banma-v2-rebuild/data_scraped')
LIST = RAW / 'pages' / 'db_hourse.html'
OUTDIR = RAW / 'pedigree'
OUTDIR.mkdir(parents=True, exist_ok=True)

html = LIST.read_text(encoding='utf-8', errors='replace')
horses = []
seen = set()
for m in re.finditer(r'db_hourse_detail\.php\?id=(\d+)"[\s\S]{0,400}?<h1>([^<]+)</h1>', html):
    hid, name = m.group(1), m.group(2).strip()
    if hid in seen:
        continue
    seen.add(hid)
    horses.append((hid, name))
print('horses', len(horses), flush=True)

def field(text, label, stops):
    i = text.find(label)
    if i < 0:
        return ''
    rest = text[i + len(label):]
    cut = len(rest)
    for s in stops:
        j = rest.find(s)
        if 0 <= j < cut:
            cut = j
    return rest[:cut].strip()

rows = []
errs = []
for n, (hid, list_name) in enumerate(horses, 1):
    url = f'https://banei-keiba.or.jp/db_hourse_detail.php?id={hid}'
    dest = OUTDIR / f'{hid}.html'
    body, st, rec = fetch(url, dest, min_interval=1.6)
    if st == 'error' or not dest.exists():
        errs.append((hid, st))
        rows.append(dict(official_id=hid, horse=list_name, sire='', dam='', dams_sire='', sex='', birth='', color='', source_url=url, fetch_status=st))
        continue
    raw = dest.read_text(encoding='utf-8', errors='replace')
    t = re.sub(r'<script[\s\S]*?</script>', ' ', raw)
    t = re.sub(r'<style[\s\S]*?</style>', ' ', t)
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t))
    # restrict to profile block
    sire = field(text, ' 父 ', [' 母 '])
    dam = field(text, ' 母 ', [' 母父 '])
    dams_sire = field(text, ' 母父 ', [' 毛色 '])
    color = field(text, ' 毛色 ', [' 性別 '])
    sex = field(text, ' 性別 ', [' 馬齢 ', ' 生年 '])
    birth = field(text, ' 生年 ', [' 生産者 '])
    rows.append(dict(official_id=hid, horse=list_name, sire=sire, dam=dam, dams_sire=dams_sire,
                     sex=sex, birth=birth, color=color, source_url=url, fetch_status=st))
    if n % 50 == 0:
        print(n, hid, list_name, sire, dam, dams_sire, 'errs', len(errs), flush=True)

cols = ['official_id', 'horse', 'sire', 'dam', 'dams_sire', 'sex', 'birth', 'color', 'source_url', 'fetch_status']
with open(BASE / 'pedigree.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
print('DONE', len(rows), 'errs', len(errs), flush=True)
