#!/usr/bin/env python3
"""前日の公式結果（NAR公式 RaceMarkTable の競走成績ページ）を、公式月次ZIPと同じ tables 形式（racelist/horselist/payback）のJSONにする。
1月分の月次ZIPがまだ出ないあいだ、毎朝の静的H（run_h_daily.py）と ≥4歳平場（age4flat_daily.py --official-json）に前日までの結果を渡すため。
- 入力: 夜の精算（settle.py → fetch_banei_results.py）が保存した /tmp/banma_raw_<日付>/R??_*.html（各レースで最新のもの）。
  無い・未確定のレースは --fetch のときだけ公式ページを取り直す（curl）。
- 生年月日は競走成績ページに無いので、canonical / 出走表の馬名から引く（見つからなければ空欄）。
- 出力: ops/h_daily/official_daily/obihiro_daily_<YYYYMMDD>.json。確定レース数が既存より多いときだけ、版を分けて新規保存（上書きしない）。
usage: build_official_daily.py --date YYYY-MM-DD [--raw-dir DIR] [--fetch] [--out-dir DIR]
"""
import argparse, glob, json, os, re, subprocess, sys, datetime, unicodedata, pathlib, collections
from bs4 import BeautifulSoup
JST = datetime.timezone(datetime.timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo'); HD = ROOT / 'ops/h_daily'
EXT = ROOT / 'validations/h_pipeline_extend_20270101/canonical_races_ext.json'
N = lambda s: unicodedata.normalize('NFKC', s or '').replace(' ', '').replace('\u3000', '')
STAT = {'中止': '競走中止', '取消': '出走取消', '除外': '競走除外', '失格': '失格', '取止': '競走取止め'}
def now(): return datetime.datetime.now(JST)
def tconv(t):
    m = re.fullmatch(r'(?:(\d+):)?(\d{1,2})\.(\d)', t.strip())
    return f"{int(m[1] or 0) if m[1] else ''}{int(m[2]):02d}{m[3]}" if m else ''
def parse_page(html, D, rno):
    s = BeautifulSoup(html, 'html.parser'); tx = re.sub(r'\s+', ' ', s.get_text(' ')); ts = s.find_all('table')
    y, mo, d = D.split('-')
    if '競走成績' not in tx or f"{int(y)}年{int(mo)}月{int(d)}日" not in tx: return None
    pay = {}; cur = None
    for tb in ts[1:3]:
        for tr in tb.find_all('tr'):
            c = [x.get_text(' ', strip=True) for x in tr.find_all(['td', 'th'])]
            if len(c) == 4: cur = c[0]; c = c[1:]
            if len(c) == 3 and cur: pay.setdefault(cur, []).append((c[0], int(re.sub(r'[^0-9]', '', c[1]) or 0)))
    if '三連単' not in pay: return None
    mm = re.search(r'競走成績 (.+?) ダート.*?天候：\s*(\S+) 馬場：\s*([\d.]+)', tx)
    if not mm: return None
    DN = D.replace('-', '')
    race = {'競馬場': '帯広ば', '競走年月日': DN, 'レース番号': str(rno), 'レース名': mm[1].strip(), '天候': mm[2], '馬場': mm[3]}
    horses = []
    for tr in ts[0].find_all('tr')[1:]:
        c = [x.get_text(' ', strip=True) for x in tr.find_all('td')]
        if len(c) < 12: continue
        fin = c[0].strip(); st = ''
        if not fin.isdigit():
            st = next((v for k, v in STAT.items() if k in fin), fin); fin = ''
        sx, ag = (c[5].split() + ['', ''])[:2]
        bw = re.match(r'\s*(\d+)\s*\(([-+]?\d+)\)', c[9]); 
        horses.append({'競馬場': '帯広ば', '競走年月日': DN, 'レース番号': str(rno), '枠番': c[1], '馬番': c[2], '馬名': c[3], '性': sx, '齢': ag,
                       '生年月日': '', '負担重量': c[6], '騎手名': c[7].split()[0] if c[7] else '', '調教師': c[8],
                       '馬体重': bw[1] if bw else '', '馬体重増減': bw[2] if bw else '', '着順': fin, 'タイム': tconv(c[10]), '着差': st or c[11], '人気': ''})
    pb = []
    for comb, yen in pay['三連単']:
        k = comb.split('-')
        if len(k) == 3: pb.append({'競馬場': '帯広ば', '競走年月日': DN, 'レース番号': str(rno), '３連単組番馬番1': k[0], '３連単組番馬番2': k[1], '３連単組番馬番3': k[2], '３連単払戻金（円）': str(yen)})
    return race, horses, pb
def latest_pages(raw_dir):
    P = {}
    for f in sorted(glob.glob(os.path.join(raw_dir, 'R??_*.html'))):
        P[int(os.path.basename(f)[1:3])] = f     # 名前順＝時刻順で最後が最新
    return P
def fetch_page(D, rno, raw_dir):
    y, m, d = D.split('-'); u = f"https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={y}%2f{m}%2f{d}&k_babaCode=3&k_raceNo={rno}"
    os.makedirs(raw_dir, exist_ok=True); f = os.path.join(raw_dir, f'R{rno:02d}_{now():%Y-%m-%dT%H%M%S}.html')
    r = subprocess.run(['curl', '-sS', '--fail', '-A', 'Mozilla/5.0', '-o', f, u], capture_output=True, text=True, timeout=60)
    return f if r.returncode == 0 else None
def birth_lookup(extra_cards=()):
    B = {}
    try:
        for r in json.load(open(EXT)):
            for e in r['entries']:
                if e.get('birth_date'): B[N(e['name'])] = str(e['birth_date'])
    except Exception: pass
    for p in sorted(glob.glob(str(HD / 'official_daily/obihiro_daily_*.json'))):
        for e in json.load(open(p))['tables']['horselist']:
            if e.get('生年月日'): B.setdefault(N(e['馬名']), e['生年月日'])
    return B
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--raw-dir'); ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--out-dir', default=str(HD / 'official_daily')); ap.add_argument('--max-race', type=int, default=12)
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    raw = a.raw_dir or f'/tmp/banma_raw_{D}'; pages = latest_pages(raw) if os.path.isdir(raw) else {}
    B = birth_lookup(); RL, HL, PB = [], [], []; src = {}; missing = []
    for rno in range(1, a.max_race + 1):
        got = None
        if rno in pages:
            got = parse_page(open(pages[rno], encoding='utf-8', errors='ignore').read(), D, rno); src[rno] = pages[rno]
        if got is None and a.fetch:
            f = fetch_page(D, rno, raw)
            if f: got = parse_page(open(f, encoding='utf-8', errors='ignore').read(), D, rno); src[rno] = f
        if got is None: missing.append(rno); continue
        r, hs, pb = got
        for h in hs: h['生年月日'] = B.get(N(h['馬名']), '')
        RL.append(r); HL += hs; PB += pb
    out_dir = pathlib.Path(a.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    meta = dict(kind='official_daily_tables', date=D, built_at=now().isoformat(timespec='seconds'), source='NAR公式 RaceMarkTable（競走成績ページ）', raw_dir=raw,
                races=len(RL), missing_races=missing, horses_without_birth=sum(1 for h in HL if not h['生年月日']),
                note='公式月次ZIPの代わり。生年月日は過去の公式結果の馬名から補完。オッズ・人気は入れていない（予想の特徴量には使わない）。')
    prev = sorted(out_dir.glob(f'obihiro_daily_{DN}*.json'))
    best = max([json.load(open(p))['meta']['races'] for p in prev] or [-1])
    if not RL: print(json.dumps(dict(status='no_results', **meta), ensure_ascii=False)); return 4
    if len(RL) <= best: print(json.dumps(dict(status='exists_not_better', files=[str(p) for p in prev], **meta), ensure_ascii=False)); return 0
    p = out_dir / (f'obihiro_daily_{DN}.json' if not prev else f'obihiro_daily_{DN}_v{len(prev)+1}.json')
    with open(p, 'x', encoding='utf-8') as f: json.dump(dict(meta=meta, tables=dict(racelist=RL, horselist=HL, payback=PB)), f, ensure_ascii=False, indent=1)
    print(json.dumps(dict(status='written', file=str(p), **meta), ensure_ascii=False)); return 0
def best_file(D, out_dir=HD / 'official_daily'):
    """その日の版のうち確定レースが最も多いファイル"""
    ps = sorted(pathlib.Path(out_dir).glob(f"obihiro_daily_{D.replace('-', '')}*.json"))
    return max(ps, key=lambda p: json.load(open(p))['meta']['races']) if ps else None
if __name__ == '__main__': sys.exit(main())
