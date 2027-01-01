"""Build pedigree.csv from cached official horse profile pages.
Does not overwrite an existing pedigree.csv."""
import csv, json, re
from pathlib import Path
from html import unescape

BASE = Path('/home/workdir/banma-v2-rebuild/data_scraped')
LIST = BASE / 'raw' / 'pages' / 'db_hourse.html'
PAGES = BASE / 'raw' / 'pedigree'
OUT = BASE / 'pedigree.csv'

def clean(s):
    s = unescape(s or '')
    s = s.replace('\u3000', '').replace(' ', '').replace('\xa0', '')
    s = re.sub(r'\s+', '', s)
    return s.strip()

html = LIST.read_text(encoding='utf-8', errors='replace')
horses = []
seen = set()
for m in re.finditer(r'db_hourse_detail\.php\?id=(\d+)"[\s\S]{0,400}?<h1>([^<]+)</h1>', html):
    hid, name = m.group(1), clean(m.group(2))
    if hid in seen:
        continue
    seen.add(hid)
    horses.append((hid, name))

def cell_after(raw, label):
    m = re.search(r'<th[^>]*>\s*' + label + r'\s*</th>\s*<td[^>]*>([\s\S]*?)</td>', raw)
    if not m:
        return ''
    val = re.sub(r'<[^>]+>', '', m.group(1))
    return clean(val)

rows = []
missing_pages = []
for hid, name in horses:
    dest = PAGES / f'{hid}.html'
    url = f'https://banei-keiba.or.jp/db_hourse_detail.php?id={hid}'
    if not dest.exists() or dest.stat().st_size == 0:
        missing_pages.append(hid)
        rows.append(dict(official_id=hid, horse=name, sire='', dam='', dams_sire='', sex='', birth='', birth_ymd='', color='', source_url=url, fetch_status='missing'))
        continue
    raw = dest.read_text(encoding='utf-8', errors='replace')
    birth = cell_after(raw, '生年')
    birth_ymd = birth.replace('-', '') if re.fullmatch(r'\d{4}-\d{2}-\d{2}', birth) else ''
    rows.append(dict(
        official_id=hid,
        horse=name,
        sire=cell_after(raw, '父'),
        dam=cell_after(raw, '母'),
        dams_sire=cell_after(raw, '母父'),
        sex=cell_after(raw, '性別'),
        birth=birth,
        birth_ymd=birth_ymd,
        color=cell_after(raw, '毛色'),
        source_url=url,
        fetch_status='ok',
    ))

if OUT.exists():
    raise SystemExit(f'{OUT} already exists; not overwritten')
cols = ['official_id', 'horse', 'sire', 'dam', 'dams_sire', 'sex', 'birth', 'birth_ymd', 'color', 'horse_key', 'source_url', 'fetch_status']
for r in rows:
    r['horse_key'] = f"{r['horse']}|{r['birth_ymd']}" if r['birth_ymd'] else ''
with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
print(json.dumps(dict(list_horses=len(horses), rows=len(rows), missing_pages=len(missing_pages),
                      sire=sum(1 for r in rows if r['sire']), dam=sum(1 for r in rows if r['dam']),
                      dams_sire=sum(1 for r in rows if r['dams_sire']),
                      birth=sum(1 for r in rows if r['birth_ymd'])), ensure_ascii=False))
