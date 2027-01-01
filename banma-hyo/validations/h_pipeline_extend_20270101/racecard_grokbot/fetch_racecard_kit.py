#!/usr/bin/env python3
"""ばんえい競馬（帯広 babaCode=3）の当日出走表を、NAR公式の出馬表ページ（DebaTable）から発走前に取得し、
共有キット /workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv と同じ26列・同じ列順の行に変換する。

取得先（本番と同じ NAR ページ）:
  - 開催確認: https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceList?k_raceDate=YYYY%2fMM%2fDD&k_babaCode=3
    （本番 ops/lib/nar_schedule.py と同じURL。判定条件も同じ）
  - 出馬表:   https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate=YYYY%2fMM%2fDD&k_raceNo=N&k_babaCode=3
    （本番 ops/prod/pdf_sources.py の nar_sex_age と同じURL）

禁止事項への対応: 出馬表ページのオッズ・人気・馬体重（odds_weight セル）と変更情報は一切読み取らず、保存もしない。
取得したHTMLは保存しない。

出力（--out がファイルなら races CSV、ディレクトリなら <dir>/races_<YYYYMMDD>.csv）:
  - kit 形式の races CSV（UTF-8、LF、BOMなし）
  - 同じ場所に entries_<YYYYMMDD>.csv（馬ごと: 枠・馬番・馬名・性・齢・騎手（NAR表記の短縮名）・斤量・変更情報）と meta_<YYYYMMDD>.json（取得記録・空欄の理由）
  - 既存ファイルは上書きしない（あれば終了コード6）

終了コード: 0=成功, 2=取得失敗, 3=その日の帯広開催なし／出走表未公開, 4=解析失敗（日付不一致・頭数不一致など）, 6=出力先が既にある
"""
import argparse, csv, hashlib, html as H, io, json, pathlib, re, sys, time, unicodedata, urllib.request
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
KIT_RACES = pathlib.Path('/workspace/banma_band_winner_profiles/prevday_v2/kit/races.csv')
KIT_COLUMNS = ['rid', 'date', 'layer', 'field', 'own_harness_OWN', 'lag', 'race_no', 'top3', 'pays', 'ri', 'band_official',
               'period', 'prod_box', 'prod_hit', 'prod_pay', 'fc_prevday_P0_mm', 'fc_prevday_P1_mm',
               'prev_meeting_last_moisture', 'fc_pit_flag', 'official_moisture_pct', 'official_moisture_source',
               'lag_moisture_pct', 'pred_prevday_moisture', 'band_prev', 'band_off', 'prev_meeting_last_L']
FILLED = ['rid', 'date', 'layer', 'field', 'race_no']
BLANK_REASONS = {
    'own_harness_OWN': '当該レースの公式実測水分。発走前の出馬表には無く、レース後に確定するため空欄',
    'lag': '同じ日の直前レースの公式水分（1Rは前開催日の最終値）。レース後に確定するため空欄',
    'top3': '確定着順（レース後）のため空欄',
    'pays': '三連単払戻（レース後）のため空欄',
    'ri': 'kit 内の通し番号（2023-01-02 からの連番）。出走表からは決まらないため空欄',
    'band_official': '公式実測水分による帯。レース後に確定するため空欄',
    'period': 'kit の検証区分（sel=2023-24 / con=2025-01-01〜2026-11-07）。新しい日付には当てはまらないため空欄',
    'prod_box': '本番予想BOX。出走表には無いため空欄',
    'prod_hit': '本番BOXの的中（レース後）のため空欄',
    'prod_pay': '本番BOXの払戻（レース後）のため空欄',
    'fc_prevday_P0_mm': '前日発行の当日雨量予報（気象データ）。出走表には無いため空欄',
    'fc_prevday_P1_mm': '前日発行の翌日雨量予報（気象データ）。出走表には無いため空欄',
    'prev_meeting_last_moisture': '前開催日の最終レースの公式水分。出走表には無いため空欄',
    'fc_pit_flag': '予報が point-in-time かどうかの印。出走表には無いため空欄',
    'official_moisture_pct': '公式実測水分。レース後に確定するため空欄',
    'official_moisture_source': '公式実測水分の出典。値が無いため空欄',
    'lag_moisture_pct': 'lag と同じ水分。空欄',
    'pred_prevday_moisture': '前日情報による水分予測値。出走表には無いため空欄',
    'band_prev': '前日情報による水分帯。水分予測が無いため空欄',
    'band_off': '公式実測水分による帯。レース後に確定するため空欄',
    'prev_meeting_last_L': '前開催日の最終レースの公式水分。出走表には無いため空欄',
}
GRADE_JSON = pathlib.Path('/workspace/banma-hyo-recover-main/frontend/src/data/grade_races.json')  # GitHub main クローン（旧 ops/work/main_ro の写しと同じ内容、sha256 ee580de6...）
UA = 'Mozilla/5.0 banma-hyo'


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg); self.code = code


def now():
    return datetime.now(JST).isoformat(timespec='seconds')


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
    except Exception as e:
        raise Fail(2, f'fetch failed {url}: {type(e).__name__}: {e}')
    return raw, raw.decode('utf-8', 'ignore')


def text_of(h):
    s = re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S)
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s)))


def clean(x):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', x or ''))).strip()


def nk(s):
    return unicodedata.normalize('NFKC', str(s or ''))


def grade_keywords():
    return json.loads(GRADE_JSON.read_text())['name_keywords']


BG_RE = re.compile(r'\(BG[123]\)|BG[123]', re.I)


def is_graded(name, kws):
    """本番 gradedScoreAge4.js isGradedRace と同じ判定（grade フィールドは出馬表に無いので名前のみ）。"""
    n = nk(name)
    return bool(BG_RE.search(n)) or any(k and nk(k) in n for k in kws)


def check_schedule(date, delay):
    y, m, d = date.split('-')
    url = f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceList?k_raceDate={y}%2f{m}%2f{d}&k_babaCode=3'
    raw, h = fetch(url)
    s = text_of(h)
    ok_page = (f'{int(y)}年{int(m)}月{int(d)}日' in s) and ('帯広' in s)
    seen = {}
    if ok_page and 'レース一覧の情報がありません' not in s:
        for no, t in re.findall(r'(?<!\d)(\d{1,2})R (\d{1,2}:\d{2})', s):
            no = int(no)
            if 1 <= no <= 12 and no not in seen:
                seen[no] = t if len(t) == 5 else '0' + t
    time.sleep(delay)
    return {'url': url, 'retrieved_at': now(), 'sha256': hashlib.sha256(raw).hexdigest(),
            'page_date_venue_ok': ok_page, 'race_nos': sorted(seen), 'post_times': {str(k): seen[k] for k in sorted(seen)}}


def parse_deba(h, date, race_no):
    y, m, d = date.split('-')
    head = re.search(r'<h4>\s*(\d{4})年(\d{1,2})月(\d{1,2})日[^<]*?第(\d{1,2})競走\s*(?:(\d{1,2}:\d{2})発走)?', h)
    if not head:
        return None  # 出馬表が無い（未公開など）
    if (int(head[1]), int(head[2]), int(head[3]), int(head[4])) != (int(y), int(m), int(d), race_no):
        raise Fail(4, f'date/race mismatch on DebaTable R{race_no}: got {head.groups()}')
    tm = re.search(r'<section class="raceTitle">.*?<h3>(.*?)</h3>', h, flags=re.S)
    name = clean(tm[1]) if tm else ''
    if not name:
        raise Fail(4, f'race name not found R{race_no}')
    horses = []
    for b in re.split(r'<tr class="tBorder">', h)[1:]:
        num = re.search(r'class="horseNum">(.*?)</td>', b, flags=re.S)
        nm = re.search(r'class="horseName"[^>]*>(.*?)</a>', b, flags=re.S)
        sa = re.search(r'<td class="noBorder">\s*<span[^>]*>\s*(牡|牝|セン?)(\d{1,2})\s*</span>', b, flags=re.S)
        jk = re.search(r'class="jockeyName"[^>]*>(.*?)<span class="jockeyarea"', b, flags=re.S)
        if not (num and nm and sa):
            raise Fail(4, f'horse block parse failed R{race_no}: num={bool(num)} name={bool(nm)} sexage={bool(sa)}')
        # 斤量（ソリ重量）: 性齢の行の4番目のセル「 550　1-2-0-8 」の先頭。オッズ・馬体重のセル（odds_weight）は読まない。
        sled = None
        row2 = b[sa.end():]
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row2, flags=re.S)
        for c in cells[:4]:
            mm = re.match(r'\s*(☆|★|▲|△)?\s*(\d{3})\s', clean(c) + ' ')
            if mm:
                sled = int(mm[2]); break
        info = ' '.join(clean(x) for x in re.findall(r'<td class="info"[^>]*>(.*?)</td>', b, flags=re.S)).strip()
        horses.append({'umaban': int(clean(num[1])), 'name': clean(nm[1]),
                       'sex': sa[1], 'age': int(sa[2]), 'jockey': clean(jk[1]) if jk else '', 'sled_weight': sled,
                       'change_info': info})
    if not horses:
        raise Fail(4, f'no horses parsed R{race_no}')
    nums = [x['umaban'] for x in horses]
    if sorted(nums) != list(range(1, len(nums) + 1)):
        raise Fail(4, f'horse numbers not 1..n R{race_no}: {nums}')
    # 枠番は本番 pdf_sources.racecard と同じ式で馬番と頭数から求める（ページの枠セルは複数頭で結合されるため読まない）
    n = len(horses); dd = max(0, n - 8)
    for x in horses:
        u = x['umaban']
        x['gate'] = u if u <= 8 - dd else 8 - dd + (u - (8 - dd) + 1) // 2
    horses.sort(key=lambda x: x['umaban'])
    return {'race_no': race_no, 'race_name': name, 'post_time': head[5] or '', 'horses': horses}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', required=True, help='YYYY-MM-DD')
    ap.add_argument('--out', required=True, help='出力CSVのパス、または出力ディレクトリ')
    ap.add_argument('--delay', type=float, default=1.5, help='リクエスト間の待ち秒（既定 1.5）')
    ap.add_argument('--max-race', type=int, default=12)
    a = ap.parse_args()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.date):
        print('bad --date (YYYY-MM-DD)', file=sys.stderr); return 4
    dn = a.date.replace('-', '')
    out = pathlib.Path(a.out)
    if out.suffix.lower() == '.csv':
        races_path = out; odir = out.parent
    else:
        odir = out; races_path = odir / f'races_{dn}.csv'
    entries_path = odir / f'entries_{dn}.csv'
    meta_path = odir / f'meta_{dn}.json'
    for p in (races_path, entries_path, meta_path):
        if p.exists():
            print(json.dumps({'status': 'output_exists', 'path': str(p)}, ensure_ascii=False)); return 6
    try:
        with open(KIT_RACES, encoding='utf-8', newline='') as f:
            kit_header = next(csv.reader(f))
        if kit_header != KIT_COLUMNS:
            raise Fail(4, f'kit header changed: {kit_header}')
        kws = grade_keywords()
        sched = check_schedule(a.date, a.delay)
        if not sched['race_nos']:
            raise Fail(3, f'{a.date}: 帯広の開催なし、またはレース一覧が未公開')
        y, m, d = a.date.split('-')
        races, sources = [], []
        for no in range(1, a.max_race + 1):
            url = f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate={y}%2f{m}%2f{d}&k_raceNo={no}&k_babaCode=3'
            raw, h = fetch(url)
            sources.append({'url': url, 'retrieved_at': now(), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
            r = parse_deba(h, a.date, no)
            if r is None:
                if no in sched['race_nos']:
                    raise Fail(3, f'{a.date} R{no}: レース一覧にはあるが出馬表が未公開')
                break
            races.append(r)
            time.sleep(a.delay)
        got = [r['race_no'] for r in races]
        if got != sched['race_nos']:
            raise Fail(4, f'race list mismatch: RaceList={sched["race_nos"]} DebaTable={got}')
    except Fail as e:
        print(json.dumps({'status': 'failed', 'exit': e.code, 'date': a.date, 'error': str(e)}, ensure_ascii=False))
        return e.code

    rows, erows = [], []
    for r in races:
        rid = f'{dn}-R{r["race_no"]:02d}'
        hs = r['horses']
        ages = [x['age'] for x in hs if x['age']]
        graded = is_graded(r['race_name'], kws)
        layer = 'O_graded' if graded else ('Y' if ages and min(ages) <= 3 else 'O_normal')
        row = {c: '' for c in KIT_COLUMNS}
        row.update({'rid': rid, 'date': a.date, 'layer': layer, 'field': str(len(hs)), 'race_no': str(r['race_no'])})
        rows.append(row)
        for x in hs:
            erows.append({'rid': rid, 'date': a.date, 'race_no': r['race_no'], 'race_name': r['race_name'],
                          'post_time': r['post_time'] or sched['post_times'].get(str(r['race_no']), ''),
                          'layer': layer, **x, 'horse_id': f'{rid}-{x["umaban"]:02d}'})
    odir.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=KIT_COLUMNS, lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    with open(races_path, 'x', encoding='utf-8', newline='') as f:
        f.write(buf.getvalue())
    ecols = ['rid', 'date', 'race_no', 'race_name', 'post_time', 'layer', 'gate', 'umaban', 'name', 'sex', 'age', 'jockey',
             'sled_weight', 'change_info', 'horse_id']
    with open(entries_path, 'x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=ecols, lineterminator='\n'); w.writeheader(); w.writerows(erows)
    meta = {'date': a.date, 'created_at': now(), 'races_csv': str(races_path), 'entries_csv': str(entries_path),
            'n_races': len(rows), 'n_horses': len(erows),
            'horses_per_race': {r['race_no']: len(r['horses']) for r in races},
            'race_names': {r['race_no']: r['race_name'] for r in races},
            'layers': {row['rid']: row['layer'] for row in rows},
            'change_info': [{'horse_id': e['horse_id'], 'name': e['name'], 'change_info': e['change_info']} for e in erows if e['change_info']],
            'filled_columns': FILLED, 'blank_columns': BLANK_REASONS,
            'not_collected': 'オッズ・人気・馬体重（出馬表の odds_weight セル）は読み取らず保存していない。取得HTMLも保存していない。',
            'layer_rule': '本番と同じ: レース名が BG1/2/3 を含むか grade_races.json の name_keywords を含めば O_graded、それ以外は出走馬の最小齢<=3 なら Y、残りは O_normal',
            'field_rule': '出馬表に載っている馬の数（競走除外などの変更情報があっても、載っていれば数える）',
            'schedule': sched, 'sources': sources}
    with open(meta_path, 'x', encoding='utf-8') as f:
        f.write(json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps({'status': 'ok', 'date': a.date, 'n_races': len(rows), 'n_horses': len(erows),
                      'horses_per_race': meta['horses_per_race'], 'out': str(races_path)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
