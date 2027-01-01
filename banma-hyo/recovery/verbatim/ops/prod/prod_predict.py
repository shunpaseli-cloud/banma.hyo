#!/usr/bin/env python3
"""ばん馬表 本番予想（H_prev_all3 相当＝本番 calculateRows）の発走前保存＋B1シャドー＋4頭目シャドー。
- 本番コード: shunpaseli-cloud/banma.hyo main を ops/work/main_ro に読み取り専用でクローンしたもの（保護モデル3ファイルは読むだけ）。
- 実行ごとに作業コピー ops/work/prodrun/<日付>_<時刻>/frontend を作り、履歴（成績PDF・Y層履歴・騎手履歴）だけ
  「対象日より前の開催日」まで足してから本番 calculateRows を呼ぶ。本番リポジトリや既存ファイルは変更しない。
- 馬体重は本番 learnScore.js の規則どおり前走の公式馬体重（欠損は学習平均補完）。当日馬体重・オッズ・人気は使わない。
- 保存は書き込み一回きり（既存の保存先があれば何もしない）。live では発走時刻より後のレースは保存しない。
usage:
  prod_predict.py --date YYYY-MM-DD [--mode live|dryrun] [--cutoff ISO] [--out-root DIR] [--no-refresh] [--no-shadows] [--copy-data-ro]
"""
import sys, os, re, json, csv, shutil, hashlib, argparse, subprocess, pathlib, unicodedata, math, urllib.request
from datetime import datetime, timezone, timedelta
JST = timezone(timedelta(hours=9))
OPS = pathlib.Path('/home/workdir/banma-hyo/ops')
ROOT = pathlib.Path('/home/workdir/banma-hyo')
MAIN = OPS / 'work/main_ro'
MLOG = pathlib.Path(os.environ.get('BANMA_MOISTURE_LOG', '/workspace/banma-moisture-state/moisture_prediction_log.json'))
DATA_RO = pathlib.Path('/home/workdir/banma-v2-rebuild/data_ro')
NODE_MODULES = OPS / 'work/node_env/node_modules'  # main の package-lock.json から npm ci した専用環境
STARTS_PKL = ROOT / 'validations/horse_moisture_band_20261228/_starts.pkl'
B1 = {'cols': ['b1_fin', 'b1_top3', 'b1_n'], 'beta': [0.01185, 0.00852, -0.00162],
      'std': {'b1_fin': (0.5106469944202686, 0.1526663067934264), 'b1_top3': (0.33529929575022704, 0.21157481785600887), 'b1_n': (6.011576068632226, 5.711555328571788)},
      'k': 3.0, 'source': 'validations/continuous_moisture_feature_20261228/_run_info.json selection.B1_band4_features (train 2023〜2025)'}
WEATHER_URL = ('https://api.open-meteo.com/v1/forecast?latitude=42.92&longitude=143.20'
               '&daily=precipitation_sum,relative_humidity_2m_mean,et0_fao_evapotranspiration&past_days=3&forecast_days=3&timezone=Asia%2FTokyo')
sys.path.insert(0, str(OPS / 'prod'))
import pdf_sources as PS  # noqa

now = lambda: datetime.now(JST)
iso = lambda d: d.isoformat(timespec='seconds')
P = lambda s: datetime.fromisoformat(s)
def sha_file(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def wjson(p, o): pathlib.Path(p).write_text(json.dumps(o, ensure_ascii=False, indent=1))
def wcsv(p, rows):
    if not rows: pathlib.Path(p).write_text(''); return
    keys = list(rows[0].keys())
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

# ---------------- 層・クラス
LAD = {'A1': 1, 'A2': 2, 'B1': 3, 'B2': 4, 'B3': 5, 'B4': 6, 'C1': 7, 'C2': 8}
def parse_class(name):  # cardScoreAge4.js parseClass の移植
    n = unicodedata.normalize('NFKC', str(name or ''))
    n = re.sub(r'[\s\u3000]', '', n); n = re.sub(r'[\u2212\u2010-\u2015\uFF0D]', '-', n)
    ms = list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n))
    if ms: m = ms[-1]; return ['Y', 'ABCD'.index(m[2]) + 1 + (int(m[3]) / 20 if m[3] else 0)]
    ms = list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n))
    if ms: m = ms[-1]; return ['G', LAD[m[1]] + (int(m[2]) / 20 if m[2] else 0)]
    if 'オープン' in n: return ['G', 0]
    if '選抜' in n: return ['Y', 0.5] if '2歳選抜' in n else ['G', 0]
    if n.endswith('2歳新馬'): return ['Y', 5]
    return [None, None]

def layer_of(row, race):
    if (row.get('selection_meta') or {}).get('is_grade'): return '重賞'
    ages = [e.get('age') for e in race['entries'] if e.get('age')]
    return '≤3歳' if ages and min(ages) <= 3 else '≥4歳平場'

# ---------------- 作業コピーと履歴の追記（対象日より前の開催日だけ）
def make_workcopy(tag):
    w = OPS / 'work/prodrun' / tag / 'frontend'
    w.mkdir(parents=True, exist_ok=False)
    for name in ['src', 'index.html', 'package.json', 'vite.config.js']:
        s = MAIN / 'frontend' / name
        (shutil.copytree if s.is_dir() else shutil.copy2)(s, w / name)
    os.symlink(NODE_MODULES, w / 'node_modules')
    shutil.copy2(OPS / 'prod/calc_rows.mjs', w / 'calc_rows.mjs')  # vite を作業コピーの node_modules から解決させる
    return w

def refresh_histories(w, D, table, log):
    data = w / 'src/data'
    R = json.loads((data / 'results_from_pdf.json').read_text())
    Y = json.loads((data / 'y_signals_history.json').read_text())
    J = json.loads((data / 'jockey_history.json').read_text())
    have_dates = {k[:8] for k in R['races']}
    r_through = max(have_dates); y_through = Y['through'].replace('-', ''); j_through = J['through'].replace('-', '')
    lo = min(r_through, y_through, j_through)
    dates = sorted(d for d, v in table.items() if v.get('res') and lo < d.replace('-', '') < D.replace('-', ''))
    added = {'results': [], 'y_signals': [], 'jockey': [], 'dates': dates}
    hidx = {h: i for i, h in enumerate(J['horses'])}; jidx = {j: i for i, j in enumerate(J['jockeys'])}
    for d in dates:
        dn = d.replace('-', '')
        res = PS.results(d, table); card = PS.racecard(d, table, use_cache=True)
        if not res or not card: log.append(f'history {d}: missing pdf (res={bool(res)} card={bool(card)})'); continue
        cards = {r['race_id']: r for r in card['races']}
        for rid, rows in sorted(res['races'].items()):
            if rid not in R['races'] and dn > r_through:
                R['races'][rid] = rows; added['results'].append(rid)
            c = cards.get(rid)
            fin = {r['name']: r['finish'] for r in rows}
            n = len(rows)
            if dn > y_through and rid not in Y['races']:
                Y['races'][rid] = parse_class(c['name'] if c else '')
                for r in rows: Y['starts'].setdefault(r['name'], []).append([rid, int(r['finish']), n])
                added['y_signals'].append(rid)
            if dn > j_through and rid not in J['races'] and c:
                out = []
                for e in c['entries']:
                    if e['name'] not in fin: continue  # 成績表に無い＝取消・除外（競走中止は PDF 上区別できないため数えない）
                    if e['name'] not in hidx: hidx[e['name']] = len(J['horses']); J['horses'].append(e['name'])
                    jk = e.get('jockey') or ''
                    if jk and jk not in jidx: jidx[jk] = len(J['jockeys']); J['jockeys'].append(jk)
                    out.append([hidx[e['name']], jidx.get(jk, -1), int(fin[e['name']])])
                J['races'][rid] = [n, out]; added['jockey'].append(rid)
    if added['y_signals']: Y['through'] = max(r[:8] for r in Y['races']); Y['through'] = f"{Y['through'][:4]}-{Y['through'][4:6]}-{Y['through'][6:]}"
    if added['jockey']: J['through'] = max(k[:8] for k in J['races'])
    (data / 'results_from_pdf.json').write_text(json.dumps(R, ensure_ascii=False))
    (data / 'y_signals_history.json').write_text(json.dumps(Y, ensure_ascii=False, separators=(',', ':')))
    (data / 'jockey_history.json').write_text(json.dumps(J, ensure_ascii=False, separators=(',', ':')))
    return added

# ---------------- 発走前の気象・v2水分
def weather_for(D, mode, cutoff, L, archive=False):
    if archive:  # 一致率確認専用（2026年11月7日より前は水分ログに発走前の予報が無い）。事後の気象なので本番保存には使わない
        d0 = (datetime.fromisoformat(D) - timedelta(days=4)).date().isoformat(); d1 = (datetime.fromisoformat(D) + timedelta(days=1)).date().isoformat()
        u = ('https://archive-api.open-meteo.com/v1/archive?latitude=42.92&longitude=143.20&start_date=' + d0 + '&end_date=' + d1 +
             '&daily=precipitation_sum,relative_humidity_2m_mean,et0_fao_evapotranspiration&timezone=Asia%2FTokyo')
        raw = urllib.request.urlopen(u, timeout=25).read()
        return json.loads(raw), {'source': u, 'retrieved_at': iso(now()), 'from': 'open-meteo archive (posthoc, check mode only)'}
    if mode == 'live':
        raw = urllib.request.urlopen(WEATHER_URL, timeout=25).read()
        return json.loads(raw), {'source': WEATHER_URL, 'retrieved_at': iso(now()), 'sha256': hashlib.sha256(raw).hexdigest()}
    # dryrun: 水分ログに発走前保存された予報証拠（その日の v1 保存に使ったもの）をそのまま使う
    best = None
    for rid, r in L['races'].items():
        if r.get('date') != D or not r.get('forecast_key'): continue
        ev = L['forecasts'].get(r['forecast_key'])
        if ev and P(ev['fetched_at']) < cutoff and (best is None or P(ev['fetched_at']) > P(best['fetched_at'])): best = ev
    note = 'moisture_prediction_log.json forecasts (pre-start, same-day v1 evidence)'
    if not best:
        # その日の朝の保存が無い日（例: 12月30日は上限切れで未保存）は、締切より前に取得済みの予報のうち対象日を含む最新のものを使う
        for ev in L['forecasts'].values():
            t = ((ev.get('response') or {}).get('daily') or {}).get('time') or []
            if D in t and ev.get('fetched_at') and P(ev['fetched_at']) < cutoff and (best is None or P(ev['fetched_at']) > P(best['fetched_at'])): best = ev
        note = 'moisture_prediction_log.json forecasts (latest pre-cutoff forecast covering the date; no same-day save existed)'
    if not best: raise SystemExit(f'no pre-start forecast evidence in moisture log for {D}')
    return best['response'], {'source': best.get('source_url'), 'retrieved_at': best['fetched_at'], 'from': note}

def v2_map(D, L, cutoff):
    out = {}
    for rid, r in L['races'].items():
        if r.get('date') != D or not r.get('v2'): continue
        v2 = r['v2']; lim = min(cutoff, P(r['scheduled_start_at']))
        s2, s1 = v2.get('stage2'), v2.get('stage1')
        if s2 and s2.get('saved_at') and s2.get('value') is not None and P(s2['saved_at']) < lim:
            out[rid] = {'value': float(s2['value']), 'stage': 'stage2', 'saved_at': s2['saved_at'], 'model_version': s2.get('model_version'), 'fallback': False}
        elif s1 and s1.get('saved_at') and s1.get('value') is not None and P(s1['saved_at']) < lim:
            fb = bool(s1.get('fallback'))
            out[rid] = {'value': float(s1['value']), 'stage': 'stage1_v1_fallback' if fb else 'stage1', 'saved_at': s1['saved_at'], 'model_version': s1.get('model_version'), 'fallback': fb}
    return out

# ---------------- B1（4バンド同帯の馬別過去成績）
def band4(m): return 0 if m < 1.5 else 1 if m < 1.8 else 2 if m < 3.0 else 3
def b1_history(D, L, table, log):
    import pandas as pd
    S = pd.read_pickle(STARTS_PKL)
    S = S[S.date < D]
    hist = {}
    for r in S.itertuples():
        if r.moisture == r.moisture:
            hist.setdefault(r.horse, []).append((r.date, float(r.moisture), float(r.fin_score), int(r.top3)))
    last = S.date.max() if len(S) else '0000'
    act = {}
    for rid, r in L['races'].items():
        if r.get('actual_moisture') is not None: act[rid] = float(r['actual_moisture'])
    extra = []
    for d, v in sorted(table.items()):
        if not (last < d < D) or not v.get('res'): continue
        res = PS.results(d, table)
        for rid, rows in res['races'].items():
            m = act.get(rid)
            if m is None: log.append(f'B1 history: {rid} no official moisture, skipped'); continue
            n = len(rows)
            for q in rows:
                f = int(q['finish'])
                hist.setdefault(q['name'], []).append((d, m, 1 - (f - 1) / max(n - 1, 1), int(f <= 3)))
            extra.append(rid)
    return hist, {'starts_pkl_through': last, 'added_races': extra}

def b1_add(name, D, m_now, hist):
    past = [q for q in hist.get(name, []) if q[0] < D]
    if not past: return 0.0, {'b1_n': None}
    hy = sum(q[2] for q in past) / len(past); ht = sum(q[3] for q in past) / len(past)
    b = band4(m_now); sel = [q for q in past if band4(q[1]) == b]; nb = len(sel)
    f = {'b1_fin': (sum(q[2] for q in sel) + B1['k'] * hy) / (nb + B1['k']),
         'b1_top3': (sum(q[3] for q in sel) + B1['k'] * ht) / (nb + B1['k']), 'b1_n': float(nb)}
    add = sum(B1['beta'][j] * (f[c] - B1['std'][c][0]) / B1['std'][c][1] for j, c in enumerate(B1['cols']))
    return add, f

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--mode', choices=['live', 'dryrun'], default='live')
    ap.add_argument('--cutoff'); ap.add_argument('--out-root'); ap.add_argument('--no-refresh', action='store_true')
    ap.add_argument('--no-shadows', action='store_true'); ap.add_argument('--copy-data-ro', action='store_true'); ap.add_argument('--label', default='')
    ap.add_argument('--weather-archive', action='store_true', help='一致率確認専用: 事後の気象アーカイブを使う（dryrun のみ）')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    t0 = now(); log = []
    out_root = pathlib.Path(a.out_root) if a.out_root else (ROOT / 'shadow_records' if a.mode == 'live' else ROOT / 'shadow_records/_dryrun')
    prod_dir = out_root / 'prod' / DN
    if prod_dir.exists():
        print(json.dumps({'status': 'already_saved', 'date': D, 'dir': str(prod_dir)}, ensure_ascii=False)); return 0
    # 1) 公式の開催・発走時刻
    sched_tmp = OPS / f'work/tmp_sched_{DN}_{os.getpid()}.json'
    rc = subprocess.run([sys.executable, str(OPS / 'lib/nar_schedule.py'), D, str(sched_tmp)], capture_output=True, text=True).returncode
    if rc == 3: print(json.dumps({'status': 'no_races', 'date': D}, ensure_ascii=False)); sched_tmp.unlink(missing_ok=True); return 0
    if rc != 0: print(json.dumps({'status': 'schedule_fetch_failed', 'date': D})); return 10
    sched = json.loads(sched_tmp.read_text()); sched_tmp.unlink()
    post = {r['race_no']: r['post_time'] for r in sched['races']}
    nar_name = {r['race_no']: r.get('race_name') for r in sched['races']}
    first_start = P(f"{D}T{min(post.values())}:00+09:00")
    cutoff = now() if a.mode == 'live' else (P(a.cutoff) if a.cutoff else P(f'{D}T09:30:00+09:00'))
    if a.mode == 'live' and cutoff >= P(f"{D}T{max(post.values())}:00+09:00"):
        print(json.dumps({'status': 'all_started_no_save', 'date': D})); return 0
    # 2) 出走表（公式PDF）
    table = PS.pdf_table()
    card = PS.racecard(D, table, use_cache=(a.mode == 'dryrun'))
    if not card: print(json.dumps({'status': 'racecard_not_published', 'date': D})); return 10
    races = []
    for r in card['races']:
        r = dict(r); r['post_time'] = post.get(r['race_no']); r['track_moisture'] = None
        if nar_name.get(r['race_no']):  # 本番の出走表と同じく、NAR公式のレース名（クラス表記つき）を使う。PDF見出しはクラスが欠ける
            r['pdf_name'] = r['name']; r['name'] = f"帯広{r['race_no']}R {nar_name[r['race_no']]}"
        for e in r['entries']: e['body_weight'] = None; e['body_weight_diff'] = None  # 当日馬体重は入れない
        # 性齢の補正: PDF解析で欠ける/崩れる行がある（12月28日 8R・11R で確認）。NAR出馬表の性齢だけで上書き
        try:
            ns = PS.nar_sex_age(D, r['race_no'])
        except Exception as ex:
            ns = {'by_block': {}, 'seq': []}; log.append(f"sex/age NAR fetch failed R{r['race_no']}: {ex}")
        es = sorted(r['entries'], key=lambda e: e['umaban'])
        for i, e in enumerate(es):
            b = ns['by_block'].get(e['umaban'])
            val = (b[1], b[2]) if b and b[0] == e['name'] else (ns['seq'][i] if len(ns['seq']) == len(es) else None)
            if val and (e.get('sex'), e.get('age')) != val:
                log.append(f"sex/age fixed R{r['race_no']} #{e['umaban']} {e['name']}: {e.get('sex')}/{e.get('age')} -> {val[0]}/{val[1]}")
                e['sex'], e['age'] = val
            elif not val and (e.get('age') is None or e.get('age') > 30 or not e.get('sex')):
                log.append(f"sex/age unresolved R{r['race_no']} #{e['umaban']} {e['name']}")
        races.append(r)
    # 3) 作業コピーと履歴
    tag = f"{DN}_{a.mode}{('_' + a.label) if a.label else ''}_{t0.strftime('%H%M%S')}"
    w = make_workcopy(tag)
    added = {'dates': []} if a.no_refresh else refresh_histories(w, D, table, log)
    # 4) 気象・v2
    L = json.loads(MLOG.read_text())
    if a.weather_archive and a.mode != 'dryrun': raise SystemExit('--weather-archive is dryrun only')
    raw, wmeta = weather_for(D, a.mode, cutoff, L, archive=a.weather_archive)
    v2 = v2_map(D, L, cutoff)
    run = w.parent / 'io'; run.mkdir()
    wjson(run / 'races.json', races); wjson(run / 'weather.json', raw); wjson(run / 'v2map.json', v2)
    gen = iso(cutoff) if a.mode == 'dryrun' else '-'
    p = subprocess.run(['node', str(w / 'calc_rows.mjs'), str(w), str(run / 'races.json'), str(run / 'weather.json'), str(run / 'v2map.json'),
                        str(run / 'rows.json'), str(run / 'audit.json'), gen], capture_output=True, text=True, cwd=str(w))
    if p.returncode != 0:
        print(json.dumps({'status': 'calc_failed', 'stderr': p.stderr[-1500:]}, ensure_ascii=False)); return 10
    res = json.loads((run / 'rows.json').read_text()); generated = P(res['generated'])
    audit = json.loads((run / 'audit.json').read_text())
    bw = {(x['race_id'], int(x['umaban'])): x for x in audit}
    # 5) 保存内容
    saved_at = now() if a.mode == 'live' else generated
    race_rows, horse_rows, skipped = [], [], []
    cards = {r['race_id']: r for r in races}
    keep_rows = []
    for row in res['rows']:
        st = P(row['scheduled_start_at'])
        if a.mode == 'live' and not (generated < st and saved_at < st):
            skipped.append(row['race_id']); continue
        keep_rows.append(row)
        race = cards[row['race_id']]; sm = row.get('selection_meta') or {}
        box = [h['umaban'] for h in sm.get('top3', [])]
        ents = {e['horse_id']: e for e in race['entries']}
        lay = layer_of(row, race)
        m = row.get('moisture') or {}
        nprev = sum(1 for h in row['predictions'] if (bw.get((row['race_id'], int(ents.get(h['horse_id'], {}).get('umaban', 0)))) or {}).get('body_weight_source') == 'prev_official')
        race_rows.append({'race_id': row['race_id'], 'race_no': row['race_no'], 'post_time': race['post_time'], 'race_name': row['race_name'], 'layer': lay,
                          'field_size': len(row['predictions']), 'box': '-'.join(map(str, sorted(box))), 'box_rank_order': '-'.join(map(str, box)),
                          'recommended': row.get('recommended'), 'confidence': row.get('confidence'), 'status': row.get('prediction_status'),
                          'model_kind': ((row['predictions'][0].get('model') or {}).get('kind') if row['predictions'] else None),
                          'model_which': ((row['predictions'][0].get('model') or {}).get('which') if row['predictions'] else None),
                          'moisture_model_pct': m.get('model_selection_pct'), 'moisture_source': m.get('source'), 'v2_stage': (m.get('v2') or {}).get('stage'),
                          'bw_prev_official': nprev, 'bw_missing': len(row['predictions']) - nprev, 'is_grade': sm.get('is_grade'), 'memrobo_axis': sm.get('memrobo_axis')})
        for h in row['predictions']:
            e = ents.get(h['horse_id'], {}); u = int(e.get('umaban', h['horse_id'][-2:]))
            b = bw.get((row['race_id'], u)) or {}
            horse_rows.append({'race_id': row['race_id'], 'umaban': u, 'name': h['name'], 'age': e.get('age'), 'sex': e.get('sex'), 'sled_weight': e.get('sled_weight'),
                               'jockey': e.get('jockey'), 'weight_reduction': e.get('weight_reduction'), 'score': h.get('score'), 'pred_rank': h.get('pred_rank'),
                               'in_box': int(u in box), 'body_weight_used': b.get('used_bw'), 'body_weight_source': b.get('body_weight_source'), 'prev_bw_race_id': b.get('prev_body_weight_race_id')})
    if not race_rows:
        print(json.dumps({'status': 'all_started_no_save', 'date': D, 'skipped': skipped})); return 0
    tmp = prod_dir.parent / f'.{DN}.tmp{os.getpid()}'; tmp.mkdir(parents=True)
    wcsv(tmp / 'races.csv', race_rows); wcsv(tmp / 'horses.csv', horse_rows)
    wjson(tmp / 'rows.json', {'generated': res['generated'], 'rows': keep_rows})
    (tmp / 'inputs').mkdir()
    for f in ['races.json', 'weather.json', 'v2map.json', 'audit.json']: shutil.copy2(run / f, tmp / 'inputs' / f)
    main_rev = subprocess.run(['git', '-C', str(MAIN), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    prot = {n: sha_file(w / 'src/data' / n) for n in ['learned_model.json', 'learned_model_y_signals_p9.json', 'learned_model_rain.json']}
    manifest = {'kind': 'prod_prediction', 'mode': a.mode, 'date': D, 'saved_at': iso(saved_at), 'run_started_at': iso(t0), 'generated_at_engine': res['generated'],
                'information_cutoff': iso(cutoff), 'first_post': iso(first_start), 'saved_races': len(race_rows), 'skipped_after_start': skipped,
                'engine': {'repo': 'shunpaseli-cloud/banma.hyo', 'main_commit': main_rev, 'function': 'src/calculateSnapshot.js calculateRows', 'protected_sha256': prot},
                'inputs': {'racecard': card['source'], 'schedule': {'source': sched['source_url'], 'retrieved_at': sched['retrieved_at']}, 'weather': wmeta,
                           'moisture_v2': {'log': str(MLOG), 'log_sha256_at_read': sha_file(MLOG), 'entries': len(v2), 'rule': 'saved_at < min(cutoff, race start)'},
                           'history_refresh': {k: (len(v) if isinstance(v, list) and k != 'dates' else v) for k, v in added.items()}},
                'policy': 'pre-start info only; body_weight = previous official (learnScore.js), same-day weight/odds/popularity not used; write-once',
                'notes': log}
    if a.mode == 'dryrun': manifest['dryrun_note'] = 'past-day dry run: generated after the fact using only inputs available before the information cutoff; not a live pre-start save'
    wjson(tmp / 'manifest.json', manifest)
    os.rename(tmp, prod_dir)
    out = {'status': 'saved', 'date': D, 'mode': a.mode, 'dir': str(prod_dir), 'races': len(race_rows), 'skipped': skipped}
    # 6) シャドー（B1・4頭目）
    if not a.no_shadows:
        out['b1'] = save_b1(out_root, D, keep_rows, race_rows, horse_rows, L, table, manifest)
        out['add4'] = save_add4(out_root, D, race_rows, horse_rows, manifest)
    # 7) 並行ベース再建への読み取り用コピー
    if a.copy_data_ro:
        dst = DATA_RO / f'prod_scores_{DN}'
        if dst.exists(): out['data_ro'] = f'exists, not overwritten: {dst}'
        else: shutil.copytree(prod_dir, dst); out['data_ro'] = str(dst)
    print(json.dumps(out, ensure_ascii=False)); return 0

def write_once(d, files, manifest):
    if d.exists(): return {'status': 'already_saved', 'dir': str(d)}
    tmp = d.parent / f'.{d.name}.tmp{os.getpid()}'; tmp.mkdir(parents=True)
    for n, rows in files.items(): wcsv(tmp / n, rows)
    wjson(tmp / 'manifest.json', manifest); os.rename(tmp, d)
    return {'status': 'saved', 'dir': str(d)}

def save_b1(out_root, D, rows, race_rows, horse_rows, L, table, pm):
    log = []
    hist, hmeta = b1_history(D, L, table, log)
    races_out, horses_out = [], []
    byrace = {}
    for h in horse_rows: byrace.setdefault(h['race_id'], []).append(h)
    for rr in race_rows:
        hs = byrace[rr['race_id']]; m = rr['moisture_model_pct']
        applies = rr['layer'] == '≤3歳' and m is not None
        sc = []
        for h in hs:
            add, f = b1_add(h['name'], D, float(m), hist) if applies else (0.0, {})
            s = (h['score'] or 0) + add
            sc.append((s, h['umaban'])); horses_out.append({'race_id': rr['race_id'], 'umaban': h['umaban'], 'name': h['name'], 'prod_score': h['score'], 'b1_add': round(add, 6),
                                                              'b1_score': round(s, 6), 'b1_fin': f.get('b1_fin'), 'b1_top3': f.get('b1_top3'), 'b1_n': f.get('b1_n'), 'band_now': band4(float(m)) if m is not None else None})
        order = [u for _, u in sorted(sc, key=lambda x: (-x[0], x[1]))]
        box = order[:3]
        if rr.get('memrobo_axis'):  # 本番でメムロ軸固定ならその馬は残す
            axis = [int(x) for x in rr['box_rank_order'].split('-')][:1]
            box = axis + [u for u in order if u not in axis][:2]
        races_out.append({'race_id': rr['race_id'], 'layer': rr['layer'], 'moisture_pre_start': m, 'b1_applied': applies, 'prod_box': rr['box'],
                          'b1_box': '-'.join(map(str, sorted(box))), 'changed': '-'.join(map(str, sorted(box))) != rr['box']})
    man = {'kind': 'b1_shadow', 'date': D, 'saved_at': pm['saved_at'], 'mode': pm['mode'], 'based_on_prod_saved_at': pm['saved_at'],
           'rule': 'B1単独: ≤3歳のみ、本番スコア＋B1加点（4バンド同帯の平滑化着順スコア・3着内率・件数、β固定）で上位3頭。現在帯は発走前水分（本番が使った値）。それ以外の層は本番BOXのまま',
           'b1_params': B1, 'history': hmeta, 'notes': log, 'caveat': '研究側のスコア尺度（WFリッジraw）で推定したβを本番スコアにそのまま加えている'}
    return write_once(out_root / 'b1' / D.replace('-', ''), {'races.csv': races_out, 'horses.csv': horses_out}, man)

def save_add4(out_root, D, race_rows, horse_rows, pm):
    byrace = {}
    for h in horse_rows: byrace.setdefault(h['race_id'], []).append(h)
    out = []
    for rr in race_rows:
        m = rr['moisture_model_pct']; heavy = m is not None and float(m) >= 3.0; graded = rr['layer'] == '重賞'
        if not (heavy or graded): continue
        box = set(int(x) for x in rr['box'].split('-'))
        rest = sorted([h for h in byrace[rr['race_id']] if h['umaban'] not in box], key=lambda h: (-(h['score'] or -1e9), h['umaban']))
        if not rest: continue
        x = rest[0]
        out.append({'race_id': rr['race_id'], 'layer': rr['layer'], 'moisture_pre_start': m, 'trigger': '+'.join(t for t, f in (('heavy>=3.0', heavy), ('graded', graded)) if f),
                    'prod_box': rr['box'], 'add_umaban': x['umaban'], 'add_name': x['name'], 'add_pred_rank': x['pred_rank'], 'add_score': x['score'],
                    'box4': '-'.join(map(str, sorted(box | {x['umaban']}))), 'points': 24, 'stake_yen': 2400, 'extra_stake_yen': 1800})
    man = {'kind': 'add4_heavy_graded_shadow', 'date': D, 'saved_at': pm['saved_at'], 'mode': pm['mode'],
           'rule': '発走前水分（本番が使った値）>=3.0% または重賞のレースで、本番BOX外の本番スコア最上位を足した4頭BOX（三連単24点）。記録のみ、購入は変えない',
           'background': 'validations/fourth_horse_addon_20270101/report.md salvage候補1・2', 'n_races': len(out)}
    return write_once(out_root / 'add4_heavy_graded' / D.replace('-', ''), {'races.csv': out}, man)

if __name__ == '__main__':
    sys.exit(main())
