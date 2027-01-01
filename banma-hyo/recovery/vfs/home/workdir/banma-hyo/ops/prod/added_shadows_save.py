#!/usr/bin/env python3
"""追加の影2種を、保存済み本番予想から書き込み一回きりで保存する。本番予想・公開先は変更しない。
usage: added_shadows_save.py --date YYYY-MM-DD [--mode live|dryrun] [--prod-dir DIR] [--out-root DIR] [--only graded|rain]
"""
import sys, os, re, json, csv, math, hashlib, argparse, subprocess, pathlib, tempfile, fcntl, urllib.request, traceback, importlib.util, statistics
from datetime import datetime, timezone, timedelta

sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo')
OPS = ROOT / 'ops'
RAINDIR = ROOT / 'validations/rain_slow_4box_fixed_20270101_lambda2'
GRADEDDIR = ROOT / 'validations/graded_fix_20270101_grokbot'
MLOG = pathlib.Path(os.environ.get('BANMA_MOISTURE_LOG', '/workspace/banma-moisture-state/moisture_prediction_log.json'))
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
ZTHR = 0.2
sys.path.insert(0, str(OPS / 'prod'))

def now(): return datetime.now(JST)
def iso(d=None): return (d or now()).isoformat(timespec='seconds')
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def rcsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def wjson(p, o):
    with open(p, 'x', encoding='utf-8') as f: json.dump(o, f, ensure_ascii=False, indent=1)
def wcsv(p, rows, cols=None):
    with open(p, 'x', encoding='utf-8', newline='') as f:
        if not rows and not cols: return
        w = csv.DictWriter(f, fieldnames=cols or list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError): return None
def box(s): return frozenset(int(x) for x in str(s or '').split('-') if x.strip())
def bstr(xs): return '-'.join(str(x) for x in sorted(xs))
def start(D, r): return datetime.fromisoformat(f"{D}T{r['post_time']}:00+09:00")
def band(m):
    m = num(m)
    if m is None: return '不明'
    return '乾<1.8%' if m < 1.8 else ('雨1.8〜<3.0%' if m < 3.0 else '重≥3.0%')
def load_module(name, path):
    sys.path.insert(0, str(pathlib.Path(path).parent))
    sp = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m
def norm(s): return re.sub(r'\s+', '', str(s or ''))

class Ctx: pass

def graded_rows(c):
    out = []
    for r in c.races:
        rid = r['race_id']; lay = r['layer']
        if lay not in LAYERS: raise ValueError(f'{rid}: unknown layer {lay}')
        hs = c.horses.get(rid, [])
        ordered = sorted(hs, key=lambda h: (num(h.get('pred_rank')) if num(h.get('pred_rank')) is not None else 999, int(h['umaban'])))
        scores = [num(h.get('score')) for h in ordered]
        complete = bool(hs) and all(s is not None for s in scores)
        sd = statistics.stdev(scores) if complete and len(scores) >= 2 else None
        third = fourth = None; raw = z = None
        if len(ordered) >= 4:
            third, fourth = ordered[2], ordered[3]
            if complete:
                raw = float(third['score']) - float(fourth['score'])
                z = raw / sd if sd and sd > 0 else 0.0
        if lay != '重賞':
            buy = True; reason = '重賞以外：本番と同じ'
        else:
            if not complete: raise ValueError(f'{rid}: 重賞の本番スコアが欠損')
            if len(ordered) < 4:
                buy = True; reason = '4頭未満：検証と同じく買う'
            else:
                buy = not (z < ZTHR)
                reason = 'z差が0.2以上' if buy else 'z差が0.2未満'
        pb = box(r['box'])
        if len(pb) != 3 and buy: raise ValueError(f'{rid}: 本番BOXが3頭ではない')
        out.append({
            'date': c.D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'], 'race_name': r['race_name'],
            'layer': lay, 'moisture_pre_start': r.get('moisture_model_pct', ''), 'moisture_band': band(r.get('moisture_model_pct')),
            'decision': '買う' if buy else '見送り', 'buy': int(buy), 'reason': reason,
            'rank3_umaban': third['umaban'] if third else '', 'rank4_umaban': fourth['umaban'] if fourth else '',
            'rank3_score': third['score'] if third else '', 'rank4_score': fourth['score'] if fourth else '',
            'score_gap_raw': '' if raw is None else repr(raw), 'score_sd': '' if sd is None else repr(sd),
            'score_gap_z': '' if z is None else repr(z),
            'threshold_z': ZTHR if lay == '重賞' else '',
            'threshold_raw_converted': repr(ZTHR * sd) if lay == '重賞' and sd is not None else '',
            'prod_box': r['box'], 'box': r['box'] if buy else '', 'points': 6 if buy else 0, 'stake_yen': 600 if buy else 0,
            'layer_note': '本番は重賞。レース名は「まであと」を含むカウントダウン名で、検証データの層分けでは平場だった名称' if lay == '重賞' and 'まであと' in r['race_name'] else ''
        })
    return out

NAR_CACHE = OPS / 'cache/added_shadows_nar'
def nar_times(rid, date, c):
    cp = NAR_CACHE / f'{rid.replace("-", "_")}.json'
    if cp.exists(): return json.loads(cp.read_text())
    from bs4 import BeautifulSoup
    no = int(rid[-2:])
    url = f'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={date.replace("-", "%2f")}&k_babaCode=3&k_raceNo={no}'
    html = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read().decode('utf-8', 'ignore')
    s = BeautifulSoup(html, 'html.parser'); tx = s.get_text(' ')
    y, m, d = map(int, date.split('-'))
    if f'{y}年{m}月{d}日' not in tx or '競走成績' not in tx: raise RuntimeError(f'{rid}: NAR確定成績を確認できない')
    tables = s.find_all('table')
    trs = tables[0].find_all('tr')
    header = [norm(x.get_text(' ', strip=True)) for x in trs[0].find_all(['td', 'th'])]
    iu, inn, it, iff = header.index('馬番'), header.index('馬名'), header.index('タイム'), header.index('着順')
    rows = []
    for tr in trs[1:]:
        cols = [x.get_text(' ', strip=True) for x in tr.find_all('td')]
        if len(cols) <= max(iu, inn, it, iff) or not cols[iu].isdigit(): continue
        t = None
        mt = re.fullmatch(r'(\d+):(\d+(?:\.\d+)?)', cols[it])
        if mt: t = int(mt[1]) * 60 + float(mt[2])
        rows.append({'umaban': int(cols[iu]), 'name': cols[inn], 'finish': cols[iff], 'time_sec': t})
    doc = {'rid': rid, 'source_url': url, 'retrieved_at': iso(), 'rows': rows}
    NAR_CACHE.mkdir(parents=True, exist_ok=True)
    wjson(cp, doc)
    return doc

def find_saved_layers(date, c):
    dn = date.replace('-', '')
    candidates = [c.out / 'prod' / dn, ROOT / 'shadow_records/prod' / dn,
                  ROOT / f'shadow_records/prod_backfill_20261228_30/days/{dn}/prod']
    for p in candidates:
        if (p / 'races.csv').exists():
            return {r['race_id']: r for r in rcsv(p / 'races.csv')}, str(p / 'races.csv')
    return {}, None

def build_extra(c):
    import pandas as pd
    import pdf_sources as PS
    sr = load_module('rain_slow_shadow_rule', RAINDIR / 'shadow_rule.py')
    H = pd.read_pickle(sr.ENR)
    base_last = str(H.loc[H.date < c.D, 'date'].max())
    # 既定走歴は2026年12月21日まで。対象日以前の走歴範囲は変わらない前提を確認する。
    base_last = str(H.date.max())
    L = c.log
    warnings = []
    table = None
    try: table = PS.pdf_table()
    except Exception as e: warnings.append(f'公式PDF一覧を取得できず、キャッシュと保存済み記録を使用: {type(e).__name__}: {e}')
    dates = set()
    if table:
        dates |= {d for d, v in table.items() if v.get('res') or v.get('run')}
    dates |= {r['date'] for r in L['races'].values() if r.get('date')}
    previous = {}
    # 以前の影保存に残した追加成績も、古い日の公式一覧から消えた場合の再利用元にする。
    for root in [c.out, ROOT / 'shadow_records']:
        for p in sorted((root / 'prod').glob('[0-9]*')):
            n = p.name
            if re.fullmatch(r'\d{8}', n) and (p / 'races.csv').exists():
                dates.add(f'{n[:4]}-{n[4:6]}-{n[6:]}')
        for p in sorted((root / 'rain_slow_4box').glob('[0-9]*')):
            ep = p / 'extra_results.csv'
            if ep.exists() and ep.stat().st_size:
                for row in rcsv(ep):
                    previous.setdefault(row['date'], {'path': str(ep), 'rows': []})
                    # 同じ日付は最初に見つけた一ファイルだけを使う
                grouped = {}
                for row in rcsv(ep): grouped.setdefault(row['date'], []).append(row)
                for d, rows in grouped.items(): previous[d] = {'path': str(ep), 'rows': rows}; dates.add(d)
        for p in sorted((root / 'prod').glob('[0-9]*')):
            dates.update(r['race_id'][:8][:4] + '-' + r['race_id'][4:6] + '-' + r['race_id'][6:8] for r in (rcsv(p / 'races.csv') if (p / 'races.csv').exists() else []))
    dates = sorted(d for d in dates if base_last < d < c.D)
    actual = {}
    for rid, r in L['races'].items():
        if r.get('date') and base_last < r['date'] < c.D and r.get('actual_moisture') is not None:
            actual[rid] = float(r['actual_moisture'])
    grades = json.loads((OPS / 'work/main_ro/frontend/src/data/grade_races.json').read_text())
    rows, sources = [], []
    for d in dates:
        dn = d.replace('-', '')
        cp = PS.CACHE / f'results_{dn}.json'
        res = None
        if cp.exists(): res = json.loads(cp.read_text())
        elif table and (table.get(d) or {}).get('res'): res = PS.results(d, table)
        if not res or not res.get('races'):
            if d in previous:
                rows.extend(previous[d]['rows']); sources.append({'date': d, 'reused': previous[d]['path']})
                continue
            raise RuntimeError(f'{d}: 対象日より前の開催成績が取得できないため、古い走歴では保存しない')
        saved, saved_path = find_saved_layers(d, c)
        nar_saved = {}
        for root in [c.out, ROOT / 'shadow_records', ROOT / 'shadow_records/_dryrun']:
            for p in sorted((root / 'settle' / dn).glob('official_results_*.json')):
                for q in json.loads(p.read_text()).get('races', []):
                    if q and q.get('status') == '確定': nar_saved[f"{dn}-R{int(q['race_no']):02d}"] = q
        filled = []; count0 = len(rows)
        for rid, rr in sorted(res['races'].items()):
            if rid[:8] != dn: raise ValueError(f'result date mismatch {rid} {d}')
            if rid in saved:
                lay = saved[rid]['layer']
            else:
                name = (nar_saved.get(rid) or {}).get('競走名') or ''
                ages = [num(q.get('age')) for q in rr if num(q.get('age')) is not None]
                graded = '重賞' in name or bool(re.search(r'BG[123]', name, re.I)) or any(k in name for k in grades['name_keywords'])
                lay = '重賞' if graded else ('≤3歳' if ages and min(ages) <= 3 else '≥4歳平場')
                if not name: warnings.append(f'{rid}: 保存済み本番層とNARレース名がないため年齢で分類')
            moist = actual.get(rid)
            if moist is None: moist = num((nar_saved.get(rid) or {}).get('馬場水分%'))
            if moist is None: warnings.append(f'{rid}: 過去レースの公式水分なし（固定ルール内で学習平均を補完）')
           补 = {}
            if any(num(q.get('time_sec')) is None for q in rr):
                nd = nar_times(rid, d, c)
                补 = {int(q['umaban']): q for q in nd['rows']}
            for q in rr:
                u = int(q['umaban']); t = num(q.get('time_sec'))
                if t is None and u in 补:
                    nq = 补[u]
                    if norm(nq['name']) != norm(q['name']): raise RuntimeError(f'{rid}: NARとPDFの馬名不一致 {u}')
                    if nq['time_sec'] is not None and str(nq['finish']).isdigit():
                        t = nq['time_sec']; filled.append({'rid': rid, 'umaban': u, 'source': 'NAR'})
                status = 'finished' if isinstance(q.get('finish'), int) and q['finish'] > 0 else 'other'
                rows.append({'rid': rid, 'date': d, 'layer': lay, 'umaban': u, 'name': q['name'], 'horse_key': '',
                             'time_sec': '' if t is None else t, 'sled': q.get('sled_weight', ''),
                             'moisture': '' if moist is None else moist, 'status': status})
        sources.append({'date': d, 'results': str(cp), 'results_sha256': sha(cp) if cp.exists() else None,
                        'rows': len(rows) - count0, 'layers': saved_path or 'NAR race name and ages', 'nar_time_fills': filled})
    keys = [(r['rid'], int(r['umaban'])) for r in rows]
    if len(keys) != len(set(keys)): raise RuntimeError('追加成績に重複')
    return rows, {'base_history_through': base_last, 'dates': dates, 'sources': sources, 'warnings': warnings}

def moisture(c):
    cutoff = c.cutoff
    paths = [ROOT / 'results_20261228_21/repo/frontend/src/data/band_prevday.json',
             OPS / 'work/main_ro/frontend/src/data/band_prevday.json']
    for p in paths:
        if not p.exists(): continue
        v = json.loads(p.read_text()).get('days', {}).get(c.D)
        if v and v.get('yhat') is not None:
            computed = v.get('computed_at')
            if computed and datetime.fromisoformat(computed) > cutoff: continue
            return float(v['yhat']), {'source': str(p), 'entry': v}
    # 同じ日を再実行した場合や、試運転で計算済みの同じ定義の値を再利用
    bp = load_module('band_prevday_readonly', OPS / 'work/main_ro/frontend/scripts/band_prevday.py')
    ent = bp.compute(c.D, c.log, bp.fetch_p0(c.D))
    if ent.get('yhat') is None:
        # 固定ルールの検証データでは、前日予測がない場合に前開催最終の公式水分を使っている。
        # ただし直前開催の値が未確定なら、さらに古い値へは戻さず保存を止める。
        raise RuntimeError(f"{c.D}: 前日予測の水分を計算できない: {ent.get('L_status')}")
    return float(ent['yhat']), {'source': 'ops/work/main_ro/frontend/scripts/band_prevday.py compute（読み取りのみ）',
                                'moisture_log': str(MLOG), 'moisture_log_sha256': sha(MLOG), 'entry': ent}

def rain_rows(c, tmp):
    expected = (RAINDIR / 'frozen_rule.sha256').read_text().split()[0]
    if sha(RAINDIR / 'frozen_rule.json') != expected: raise RuntimeError('frozen_rule.json の sha256 が固定時と異なる')
    moist, mm = moisture(c)
    extra, history = build_extra(c)
    wjson(tmp / 'moisture.json', mm)
    scores = []
    for r in c.races:
        for h in c.horses.get(r['race_id'], []):
            scores.append({'race_id': r['race_id'], 'date': c.D, 'layer': r['layer'], 'umaban': h['umaban'], 'name': h['name'],
                           'score': h['score'], 'pred_rank': h['pred_rank'], 'in_box': h['in_box']})
    wcsv(tmp / 'scores.csv', scores)
    cmd = [sys.executable, str(RAINDIR / 'shadow_rule.py'), '--date', c.D, '--scores', str(tmp / 'scores.csv'),
           '--moisture', repr(moist), '--version', 'hist', '--out', str(tmp / 'rule_output.csv')]
    if (c.prod / 'inputs/races.json').exists():
        inp = json.loads((c.prod / 'inputs/races.json').read_text())
        card = inp if isinstance(inp, list) else inp['races']
        ids = {r['race_id'] for r in c.races}
        wjson(tmp / 'card.json', {'date': c.D, 'races': [r for r in card if r['race_id'] in ids]})
        cmd += ['--card', str(tmp / 'card.json')]
    cols = ['rid','date','layer','umaban','name','horse_key','time_sec','moisture','sled','status']
    if extra:
        wcsv(tmp / 'extra_results.csv', extra, cols)
        cmd += ['--extra-results', str(tmp / 'extra_results.csv')]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', TZ='Asia/Tokyo')
    p = subprocess.run(cmd, cwd=str(RAINDIR), env=env, capture_output=True, text=True, timeout=600)
    if p.returncode: raise RuntimeError(f'shadow_rule.py failed: {p.stderr[-2000:]} {p.stdout[-1000:]}')
    raw = {r['rid']: r for r in rcsv(tmp / 'rule_output.csv')}
    if set(raw) != {r['race_id'] for r in c.races}: raise RuntimeError('雨帯ルールの出力レースが本番保存と一致しない')
    out = []
    for r in c.races:
        q = raw[r['race_id']]
        if box(q['box']) != box(r['box']): raise RuntimeError(f"{r['race_id']}: 雨帯ルールのBOXが本番と不一致")
        add = int(float(q['add4'])) == 1
        au = int(float(q['add_umaban'])) if add else None
        bs = set(box(r['box']))
        if add:
            if au in bs: raise RuntimeError('追加馬が本番BOX内')
            bs.add(au)
        out.append({'date': c.D, 'race_id': r['race_id'], 'race_no': r['race_no'], 'post_time': r['post_time'], 'race_name': r['race_name'],
                    'layer': r['layer'], 'version': 'hist', 'moisture_pre_start': repr(moist), 'moisture_band': band(moist),
                    'in_band': q['in_band'], 'feature': q['feature'], 'slow': q['slow'], 'threshold': q['threshold'],
                    'decision': '4頭BOX' if add else '本番3頭BOX', 'add4': int(add), 'add_umaban': au if add else '',
                    'add_name': q['add_name'] if add else '', 'prod_box': r['box'], 'box': bstr(bs),
                    'points': 24 if add else 6, 'stake_yen': 2400 if add else 600})
    return out, {'version': 'hist', 'rule': json.loads((RAINDIR / 'frozen_rule.json').read_text())['versions']['hist'],
                 'frozen_rule_sha256': expected, 'shadow_rule_sha256': sha(RAINDIR / 'shadow_rule.py'),
                 'moisture': moist, 'history': history, 'command': cmd,
                 'caveat': '既定走歴の2026年12月21日はタイムが全件欠損。固定ルールの検証時と同じ既定走歴を維持している。過去日の公式水分は過去走のタイム補正にのみ使用。'}

def commit(c, kind, rows, tmp, meta):
    t = now()
    skipped = []
    if c.mode == 'live':
        skipped = [r['race_id'] for r in rows if t >= start(c.D, r)]
        if skipped:
            # 発走後になったレースは保存しない。再利用入力にも残さない。
            rows = [r for r in rows if r['race_id'] not in skipped]
            for name in ['scores.csv', 'rule_output.csv']:
                p = tmp / name
                if p.exists():
                    rr = rcsv(p)
                    keep = [r for r in rr if r.get('race_id', r.get('rid')) not in skipped]
                    p.rename(tmp / (name + '.before_cutoff'))
                    (tmp / (name + '.before_cutoff')).rename(c.tmp_archive / f'{kind}_{name}.before_cutoff')
                    wcsv(p, keep)
    dest = c.out / kind / c.DN
    if not rows:
        return {'status': 'all_started_no_save', 'skipped_after_start': skipped}
    wcsv(tmp / 'races.csv', rows)
    man = {'kind': kind, 'mode': c.mode, 'date': c.D, 'saved_at': iso(t), 'based_on_prod': str(c.prod),
           'based_on_prod_saved_at': c.pm.get('saved_at'),
           'prod_sha256': {f: sha(c.prod / f) for f in ['races.csv', 'horses.csv']},
           'saved_races': len(rows), 'skipped_after_start': skipped, 'policy': '発走前の保存済み本番予想のみ使用。記録専用。書き込み一回きり。公開しない。', **meta}
    if c.mode == 'dryrun': man['dryrun_note'] = '試運転。正式な発走前保存ではない。'
    wjson(tmp / 'manifest.json', man)
    if dest.exists(): return {'status': 'already_saved', 'dir': str(dest)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.rename(tmp, dest)
    return {'status': 'saved', 'dir': str(dest), 'races': len(rows), 'skipped_after_start': skipped}

def run(c, kind):
    dest = c.out / kind / c.DN
    if dest.exists(): return {'status': 'already_saved', 'dir': str(dest)}
    sub = Ctx(); sub.__dict__.update(c.__dict__)
    t = now()
    sub.races = [r for r in c.races if c.mode != 'live' or t < start(c.D, r)]
    if not sub.races: return {'status': 'all_started_no_save', 'date': c.D}
    stamp = t.strftime('%Y%m%d_%H%M%S_%f')
    tmp = c.out / kind / f'.{c.DN}.tmp_{stamp}'
    tmp.mkdir(parents=True, exist_ok=False)
    c.tmp_archive = c.out / '_added_shadow_runs' / f'{c.DN}_{stamp}'
    try:
        if kind == 'graded_conf_filter':
            rows = graded_rows(sub)
            meta = {'rule': '重賞は本番スコアの3位と4位の差をレース内標本標準偏差（ddof=1）で割ったz差が0.2以上なら買う。0.2未満は見送り。重賞以外は本番と同じ。',
                    'score_definition': '保存済みprod/horses.csvのscore。3位・4位は同ファイルのpred_rank順。検証側はmodel_rank順。',
                    'layer_definition': '保存済みprod/races.csvのlayer。selection_meta.is_gradeなら重賞、それ以外は出走馬の最小年齢≤3歳なら≤3歳、その他は≥4歳平場。',
                    'scale': '検証の0.2は生スコア差ではなくz差。本番の生スコアへ0.2を直接適用せず、本番スコアをレースごとに同じ方法でz変換する。生スコア換算閾値=0.2×当該レース標準偏差。',
                    'source': str(GRADEDDIR / 'run_graded_fix.py'), 'threshold_z': ZTHR}
        else:
            rows, meta = rain_rows(sub, tmp)
        res = commit(c, kind, rows, tmp, meta)
    except Exception:
        if tmp.exists():
            c.tmp_archive.mkdir(parents=True, exist_ok=True)
            os.rename(tmp, c.tmp_archive / f'{kind}_failed')
        raise
    if tmp.exists():
        c.tmp_archive.mkdir(parents=True, exist_ok=True)
        os.rename(tmp, c.tmp_archive / f'{kind}_not_saved')
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--mode', choices=['live','dryrun'], default='live')
    ap.add_argument('--prod-dir'); ap.add_argument('--out-root'); ap.add_argument('--only', choices=['graded','rain'])
    a = ap.parse_args()
    D = datetime.strptime(a.date, '%Y-%m-%d').strftime('%Y-%m-%d'); DN = D.replace('-','')
    c = Ctx(); c.D = D; c.DN = DN; c.mode = a.mode
    c.out = pathlib.Path(a.out_root).resolve() if a.out_root else (ROOT / 'shadow_records' if a.mode == 'live' else ROOT / 'shadow_records/_dryrun').resolve()
    c.prod = pathlib.Path(a.prod_dir).resolve() if a.prod_dir else c.out / 'prod' / DN
    dry = (ROOT / 'shadow_records/_dryrun').resolve()
    if a.mode == 'dryrun' and dry not in [c.out, *c.out.parents]: raise SystemExit('dryrunの出力先はshadow_records/_dryrun配下に限る')
    if a.mode == 'live' and D != now().strftime('%Y-%m-%d') and not os.environ.get('BANMA_ALLOW_OTHER_DATE'):
        print(json.dumps({'status':'refused_other_date','date':D})); return 12
    if not (c.prod / 'races.csv').exists():
        print(json.dumps({'status':'no_prod_saved','date':D,'dir':str(c.prod)},ensure_ascii=False)); return 10
    c.pm = json.loads((c.prod / 'manifest.json').read_text())
    if c.pm.get('date') != D: raise SystemExit('本番保存の日付が一致しない')
    if a.mode == 'live' and c.pm.get('mode') != 'live': raise SystemExit('liveへ試運転の本番予想は使えない')
    c.cutoff = now() if a.mode == 'live' else datetime.fromisoformat(c.pm.get('information_cutoff') or c.pm['saved_at'])
    if a.mode == 'live' and not c.out.exists(): raise SystemExit('出力先が存在しない')
    c.races = rcsv(c.prod / 'races.csv'); c.horses = {}
    for h in rcsv(c.prod / 'horses.csv'): c.horses.setdefault(h['race_id'], []).append(h)
    for r in c.races:
        hb = {int(h['umaban']) for h in c.horses.get(r['race_id'], []) if str(h.get('in_box')) == '1'}
        if hb != set(box(r['box'])): raise SystemExit(f"{r['race_id']}: races.csvとhorses.csvのBOX不一致")
    c.log = json.loads(MLOG.read_text())
    kinds = ['graded_conf_filter','rain_slow_4box'] if not a.only else ['graded_conf_filter' if a.only == 'graded' else 'rain_slow_4box']
    (OPS / 'locks').mkdir(exist_ok=True)
    out = {'date':D,'mode':a.mode}; rc = 0
    with open(OPS / 'locks/added_shadows_save.lock','a') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        for k in kinds:
            try: out[k] = run(c,k)
            except Exception as e:
                traceback.print_exc(file=sys.stderr)
                out[k] = {'status':'failed','error':f'{type(e).__name__}: {e}'}; rc = 10
    print(json.dumps(out,ensure_ascii=False)); return rc

if __name__ == '__main__': sys.exit(main())
