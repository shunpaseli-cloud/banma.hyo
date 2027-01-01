#!/usr/bin/env python3
"""NAR公式 RaceList（帯広 babaCode=3）から、指定日の公式レース番号と発走時刻を取得して
moisture_log.py / moisture_v2.py と同じ形式の schedule JSON を書く。
- 日付と「帯広」がページ本文に無い、またはレースが0件なら races=[]（捏造しない）。
- 証拠として取得HTMLと取得時刻を残す。
usage: nar_schedule.py YYYY-MM-DD OUT.json [--html OUT.html]
exit: 0=開催あり, 3=未開催（races=[]）, 2=取得失敗
"""
import sys, re, json, html, hashlib, urllib.request
from datetime import datetime, timezone, timedelta
JST = timezone(timedelta(hours=9))
D = sys.argv[1]; OUT = sys.argv[2]
HTML = sys.argv[sys.argv.index('--html') + 1] if '--html' in sys.argv else None
y, m, d = D.split('-')
URL = f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceList?k_raceDate={y}%2f{m}%2f{d}&k_babaCode=3'
try:
    raw = urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0 banma-hyo-ops'}), timeout=25).read()
except Exception as e:
    print(json.dumps({'date': D, 'status': 'fetch_failed', 'error': f'{type(e).__name__}: {e}'}, ensure_ascii=False)); sys.exit(2)
fetched = datetime.now(JST).isoformat(timespec='seconds')
text = raw.decode('utf-8', 'ignore')
if HTML: open(HTML, 'w').write(text)
s = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<script.*?</script>', '', text, flags=re.S))))
races = []
ok_page = (f'{int(y)}年{int(m)}月{int(d)}日' in s) and ('帯広' in s)
if ok_page and 'レース一覧の情報がありません' not in s:
    seen = {}
    for no, t in re.findall(r'(?<!\d)(\d{1,2})R (\d{1,2}:\d{2})', s):
        no = int(no)
        if 1 <= no <= 12 and no not in seen:
            seen[no] = t if len(t) == 5 else '0' + t
    names = {int(a): b.strip() for a, b in re.findall(r'(?<!\d)(\d{1,2})R \d{1,2}:\d{2} (?:有 )?(.+?) 直200m', s)}
    races = [{'race_date': D, 'race_no': k, 'post_time': seen[k], 'race_name': names.get(k), 'source_url': URL} for k in sorted(seen)]
out = {'date': D, 'source_url': URL, 'retrieved_at': fetched, 'response_sha256': hashlib.sha256(raw).hexdigest(),
       'page_date_venue_ok': ok_page, 'races': races}
open(OUT, 'w').write(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps({'date': D, 'status': 'held' if races else 'no_races', 'n_races': len(races),
                  'first_post': races[0]['post_time'] if races else None, 'retrieved_at': fetched}, ensure_ascii=False))
sys.exit(0 if races else 3)
