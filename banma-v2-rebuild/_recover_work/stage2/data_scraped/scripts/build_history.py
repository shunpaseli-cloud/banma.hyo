"""Build 2019-2021 race-history CSVs from official result PDFs (res2).
Suspicious rows are kept and marked in parse_flag."""
import csv, json, os, re, sys
from collections import Counter, defaultdict
sys.path.insert(0, '/home/workdir/banma-v2-rebuild/data_scraped/scripts')
from parse_results import parse_pdf

BASE = '/home/workdir/banma-v2-rebuild/data_scraped'
IDX = json.load(open(f'{BASE}/raw/index/pdf_index.json'))

def source_url(date):
    for i in IDX:
        if i['date'] == date:
            for l in i['links']:
                if l.endswith('res2.pdf'):
                    return 'https://banei-keiba.or.jp/' + l
    return ''

def tsec(t):
    if not t:
        return ''
    t = t.strip()
    if re.fullmatch(r'\d{1,2}\.\d{2}\.\d', t):
        m, s, d = t.split('.')
        return round(int(m) * 60 + int(s) + int(d) / 10, 1)
    if re.fullmatch(r'\d{1,2}\.\d', t):
        s, d = t.split('.')
        return round(int(s) + int(d) / 10, 1)
    if re.fullmatch(r'\d{2}', t):
        return float(t)
    return None

def plausible_name(name):
    if not name:
        return False
    if re.search(r'[0-9０-９/／]', name):
        return False
    if any(k in name for k in ('円', '票', '帯', '天候', '合計')):
        return False
    return True

days = []
missing_pdf = []
for i in IDX:
    d = i['date']
    if '2019-01-01' <= d <= '2021-12-31' and any(l.endswith('res2.pdf') for l in i['links']):
        path = f'{BASE}/raw/pdf/{d}/res2.pdf'
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            days.append(d)
        else:
            missing_pdf.append(d)
days.sort()

horses_out, races_out = [], []
issues_all = []
for d in days:
    path = f'{BASE}/raw/pdf/{d}/res2.pdf'
    url = source_url(d)
    try:
        hs, rs, iss = parse_pdf(path, d)
    except Exception as e:
        issues_all.append(f'{d}: parse error {e!r}')
        continue
    issues_all += iss
    by = defaultdict(list)
    for x in hs:
        by[x['race_no']].append(x)
    race_map = {x['race_no']: x for x in rs}
    for rn in sorted(set(by) | set(race_map)):
        xs = by.get(rn, [])
        race = race_map.get(rn, {})
        rid = f"{d.replace('-', '')}-R{rn:02d}"
        cancelled = race.get('race_status') == 'cancelled'
        ums = [x['umaban'] for x in xs]
        um_ok = all(u.isdigit() for u in ums) and len(set(ums)) == len(ums)
        if um_ok and ums:
            nums = sorted(int(u) for u in ums)
            um_ok = nums == list(range(1, len(nums) + 1))
        n_listed = len(xs)
        n_started = sum(1 for x in xs if not (x['body_weight'] in ('', '0') and not x['finish_raw']))
        race_flags = []
        if cancelled:
            race_flags.append('cancelled')
        if not xs:
            race_flags.append('no_horses')
        if xs and not um_ok:
            race_flags.append('umaban_gap_or_dup')
        if not cancelled and not race.get('trifecta_combos'):
            if n_started < 4:
                race_flags.append('trifecta_not_sold')
            else:
                race_flags.append('no_trifecta')
        if any(not plausible_name(x['horse']) for x in xs):
            race_flags.append('bad_name')
        horse_flags_any = False
        for x in sorted(xs, key=lambda z: int(z['umaban']) if z['umaban'].isdigit() else 99):
            flags = []
            if cancelled:
                flags.append('cancelled_race')
            if not plausible_name(x['horse']):
                flags.append('bad_name')
            if not x['umaban'].isdigit():
                flags.append('bad_umaban')
            bw = x['body_weight']
            if bw not in ('', '0') and not (600 <= int(bw) <= 1400 if bw.isdigit() else False):
                flags.append('bad_body_weight')
            sled = x['sled_weight']
            if sled and (not sled.isdigit() or not (400 <= int(sled) <= 1100)):
                flags.append('bad_sled_weight')
            ts = tsec(x['time_raw'])
            if x['time_raw'] and ts is None:
                flags.append('bad_time')
            if x['finish_raw'] and not x['finish_raw'].isdigit():
                flags.append('bad_finish')
            if flags and flags != ['cancelled_race']:
                horse_flags_any = True
            status = 'finished' if x['finish_raw'].isdigit() else ''
            if cancelled:
                status = 'cancelled_race'
            elif not x['finish_raw']:
                if bw in ('', '0'):
                    status = 'no_finish_no_weight'
                else:
                    status = 'no_finish'
            horses_out.append(dict(
                rid=rid, date=d, race_no=rn,
                umaban=x['umaban'],
                horse_id=f"{rid}-{int(x['umaban']):02d}" if x['umaban'].isdigit() else '',
                horse=x['horse'], gate=x['gate'], sex=x['sex'], age=x['age'],
                finish=x['finish_raw'], status=status,
                field_size_listed=n_listed, field_size_started=n_started,
                body_weight=bw if bw not in ('', '0') else '',
                body_weight_raw=bw,
                sled_weight=sled, weight_reduction_mark=x['sled_mark'],
                time_raw=x['time_raw'], time_sec='' if ts is None else ts,
                race_status='cancelled' if cancelled else 'held',
                moisture_pct_postrace=race.get('moisture_pct_postrace', ''),
                parse_flag=';'.join(flags),
                source_url=url,
            ))
        race_ok = (not race_flags or set(race_flags) <= {'cancelled', 'trifecta_not_sold'}) and not horse_flags_any and bool(xs)
        if horse_flags_any and 'horse_flag' not in race_flags:
            race_flags.append('horse_flag')
        races_out.append(dict(
            rid=rid, date=d, race_no=rn,
            race_status='cancelled' if cancelled else 'held',
            post_time=race.get('post_time', ''),
            weather=race.get('weather', ''),
            moisture_pct_postrace=race.get('moisture_pct_postrace', ''),
            n_listed=n_listed, n_started=n_started,
            trifecta_combos=race.get('trifecta_combos', ''),
            trifecta_yen_per_100=race.get('trifecta_yen_per_100', ''),
            parse_flag=';'.join(race_flags),
            parse_ok=int(race_ok),
            source_url=url,
        ))

hcols = list(horses_out[0].keys()) if horses_out else []
rcols = list(races_out[0].keys()) if races_out else []
with open(f'{BASE}/history_2019_2021.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=hcols); w.writeheader(); w.writerows(horses_out)
with open(f'{BASE}/history_races_2019_2021.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=rcols); w.writeheader(); w.writerows(races_out)

def year_stats(year=None):
    hs = [h for h in horses_out if year is None or h['date'].startswith(year)]
    rs = [r for r in races_out if year is None or r['date'].startswith(year)]
    flagged_h = [h for h in hs if h['parse_flag'] and h['parse_flag'] != 'cancelled_race']
    ok_h = len(hs) - len(flagged_h)
    return dict(
        days=len({h['date'] for h in hs}),
        races=len(rs),
        races_ok=sum(r['parse_ok'] for r in rs),
        races_cancelled=sum(r['race_status'] == 'cancelled' for r in rs),
        horses=len(hs),
        horses_ok=ok_h,
        horses_flagged=len(flagged_h),
        horse_success_rate=round(ok_h / len(hs), 4) if hs else None,
        race_success_rate=round(sum(r['parse_ok'] for r in rs) / len(rs), 4) if rs else None,
        flag_counts=dict(Counter(f for h in hs for f in h['parse_flag'].split(';') if f)),
        race_flag_counts=dict(Counter(f for r in rs for f in r['parse_flag'].split(';') if f)),
    )

summary = dict(
    days_parsed=len(days),
    days_missing_pdf=missing_pdf,
    period=[days[0], days[-1]] if days else [],
    total=year_stats(),
    by_year={y: year_stats(y) for y in ('2019', '2020', '2021')},
    issues=issues_all[:50],
    issue_count=len(issues_all),
)
json.dump(summary, open(f'{BASE}/validation_history_2019_2021.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: summary[k] for k in ('days_parsed', 'period', 'total', 'by_year', 'issue_count')}, ensure_ascii=False, indent=1))
print('missing pdf', len(missing_pdf))
