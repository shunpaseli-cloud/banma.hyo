#!/usr/bin/env python3
"""ばんえい十勝公式PDF（出走表 run1/run2・成績表 res1/res2）を日付で引く共通部品。
解析は本番リポジトリの scripts/fetch_pdf_races.py / fetch_pdf_results.py の関数をそのまま使う（読み込みのみ）。
過去日の結果は ops/cache/pdf/ に一度だけ保存して再利用（上書きしない）。"""
import sys, re, io, json, hashlib, pathlib, urllib.request, unicodedata
from datetime import datetime, timezone, timedelta
JST = timezone(timedelta(hours=9))
OPS = pathlib.Path('/home/workdir/banma-hyo/ops')
SCRIPTS = OPS / 'work/main_ro/frontend/scripts'
sys.path.insert(0, str(SCRIPTS))
import fetch_pdf_races as FR      # noqa: E402
import fetch_pdf_results as FS    # noqa: E402
BASE = 'https://banei-keiba.or.jp/'
CACHE = OPS / 'cache/pdf'; CACHE.mkdir(parents=True, exist_ok=True)
now = lambda: datetime.now(JST).isoformat(timespec='seconds')

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 banma-hyo'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(), dict(r.headers)

def pdf_table():
    """公式PDF一覧 → {YYYY-MM-DD: {'run': path|None, 'res': path|None}}"""
    html = fetch(BASE + 'race_starting_pdf.php')[0].decode('utf-8', 'ignore')
    out = {}
    for tr in re.findall(r'<tr>(.*?)</tr>', html, flags=re.S):
        m = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', tr)
        if not m: continue
        d = f'{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}'
        run = re.search(r'data/shpdf/([\d/]+)/run1\.pdf', tr); res = re.search(r'data/shpdf/([\d/]+)/res1\.pdf', tr)
        out[d] = {'run': run[1] if run else None, 'res': res[1] if res else None}
    return out

def racecard(date, table=None, use_cache=False):
    """公式出走表PDF → 本番 races_from_pdf.json と同じ形のレース配列（fetch_pdf_races.main と同じ後処理）。"""
    dn = date.replace('-', '')
    cp = CACHE / f'racecard_{dn}.json'
    if use_cache and cp.exists(): return json.loads(cp.read_text())
    table = table or pdf_table()
    path = (table.get(date) or {}).get('run')
    if not path: return None
    races, pdf_date, ev = [], None, []
    for n in (1, 2):
        u = f'{BASE}data/shpdf/{path}/run{n}.pdf'
        data, hd = fetch(u)
        ev.append({'url': u, 'retrieved_at': now(), 'last_modified': hd.get('Last-Modified'), 'sha256': hashlib.sha256(data).hexdigest()})
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            t = FR.N(pdf.pages[0].extract_text() or '')
        if m := re.search(r'令和(\d+)年(\d+)月(\d+)日', t):
            pdf_date = f'{2018 + int(m.group(1))}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
        races += FR.parse_pdf(data, pdf_date)
    if pdf_date != date: raise SystemExit(f'racecard date mismatch: want {date} got {pdf_date}')
    best = {}
    for r in races:
        if len(r['entries']) > len(best.get(r['race_no'], {'entries': []})['entries']): best[r['race_no']] = r
    races = sorted(best.values(), key=lambda r: r['race_no'])
    for r in races:
        n = len(r['entries'])
        for e in r['entries']:
            u, d = e['umaban'], max(0, n - 8)
            e['gate'] = u if u <= 8 - d else 8 - d + (u - (8 - d) + 1) // 2
    out = []
    for r in races:
        if not r['entries']: continue
        rid = f"{dn}-R{r['race_no']:02d}"
        es = [dict(e, race_id=rid, horse_id=f"{rid}-{e['umaban']:02d}", recent_form=0.3) for e in r['entries']]
        out.append({'race_id': rid, 'race_date': date, 'race_no': r['race_no'], 'name': f"帯広{r['race_no']}R {r['name']}".strip(), 'track_moisture': None, 'entries': es})
    doc = {'date': date, 'source': ev, 'races': out}
    if use_cache and not cp.exists(): cp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    return doc

def results(date, table=None):
    """公式成績表PDF → {rid: rows}（fetch_pdf_results と同じ行形式・タイム指数付き）。過去日なのでキャッシュ。"""
    dn = date.replace('-', '')
    cp = CACHE / f'results_{dn}.json'
    if cp.exists(): return json.loads(cp.read_text())
    table = table or pdf_table()
    path = (table.get(date) or {}).get('res')
    if not path: return None
    allr, ev = {}, []
    for n in (1, 2):
        u = f'{BASE}data/shpdf/{path}/res{n}.pdf'
        data, hd = fetch(u)
        ev.append({'url': u, 'retrieved_at': now(), 'last_modified': hd.get('Last-Modified'), 'sha256': hashlib.sha256(data).hexdigest()})
        d, races = FS.parse_pdf(data)
        if d and d != dn: raise SystemExit(f'results date mismatch {d} vs {dn}')
        for no, rows in races.items():
            if rows:
                ts = [r['time_sec'] for r in rows if 'time_sec' in r]
                if len(ts) >= 3:
                    mu = sum(ts) / len(ts); sd = (sum((t - mu) ** 2 for t in ts) / len(ts)) ** .5 or 1
                    for r in rows:
                        if 'time_sec' in r: r['time_index'] = round(50 + 10 * (mu - r['time_sec']) / sd, 1)
                allr[f'{dn}-R{no:02d}'] = sorted(rows, key=lambda r: r['finish'])
    doc = {'date': date, 'source': ev, 'races': allr}
    cp.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    return doc


def nar_sex_age(date, race_no):
    """NAR出馬表（DebaTable）から 馬番→(馬名, 性, 齢) だけを取り出す。PDF解析で性齢が欠ける/崩れる行の補正用。
    ページにはオッズ・人気・馬体重も載るが、ここでは性齢以外を一切取り出さず、HTMLも保存しない。"""
    import html as H
    y, m, d = date.split('-')
    u = f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate={y}%2f{m}%2f{d}&k_raceNo={race_no}&k_babaCode=3'
    h = fetch(u)[0].decode('utf-8', 'ignore')
    s = re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<script.*?</script>', '', h, flags=re.S))))
    out = {}
    starts = list(re.finditer(r'(?<![\d.:-])([1-8]) (\d{1,2}) (\S+) (\S+) （', s))
    for i, mt in enumerate(starts):
        seg = s[mt.end(): starts[i + 1].start() if i + 1 < len(starts) else len(s)]
        sa = re.search(r'(?<!\S)(牡|牝|セン?)(\d{1,2}) ', seg)
        if sa: out[int(mt[2])] = (mt[3], sa[1][0], int(sa[2]))
    seq = re.findall(r'(?<!\S)(牡|牝|セン?)(\d{1,2}) \S+毛 ', s) or re.findall(r'(?<!\S)(牡|牝|セン?)(\d{1,2}) ', s)
    return {'by_block': out, 'seq': [(a[0], int(b)) for a, b in seq]}

if __name__ == '__main__':
    t = pdf_table()
    print(json.dumps({k: v for k, v in sorted(t.items())[-12:]}, ensure_ascii=False))
    for d in sys.argv[1:]:
        rc = racecard(d, t, use_cache=True); rs = results(d, t)
        print(d, 'card', len(rc['races']) if rc else None, sum(len(r['entries']) for r in rc['races']) if rc else None,
              'results', len(rs['races']) if rs else None, sum(len(v) for v in rs['races'].values()) if rs else None)
