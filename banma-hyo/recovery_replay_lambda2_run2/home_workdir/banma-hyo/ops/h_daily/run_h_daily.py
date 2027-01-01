#!/usr/bin/env python3
"""毎朝の静的H（H_prev_all3、再学習なし・11月7日凍結モデル・特徴量だけ延長）を、その日の出走表と前日までの公式結果だけで作る。
- 履歴: validations/h_pipeline_extend_20270101/canonical_races_ext.json（〜2026年12月30日）＋ 公式月次ZIP（keiba.go.jp、2027年1月以降の前日まで）
- 当日: 出走表CSV（racecard_grokbot の entries_<YYYYMMDD>.csv 形式。オッズ・人気・馬体重は含まない）。無ければ本番保存の horses.csv/races.csv
- 水分: 朝 S1（本番の水分ログ v2.stage1。3日開催の2日目以降は前日実測を入力に含む）→ 無ければ本番保存 races.csv の moisture_model_pct → 無ければ前開催日最終の公式
- ≤3歳: 11月7日凍結の日次リッジ（通常 11月6日・雨 11月7日・高水分 8月1日）、馬体重3列は前走公式値、連勝ペナルティ、低勝率騎手 0.05·SD、メムロボブサップ固定
- ≥4歳平場: 静的H版が未着の間は本番コード（本番アプリ）の順位で代用（h_source=prod_code_substitute）。重賞は H を出さない（再建P4）。
出力（書き込み一回きり）: ops/h_daily/out/<YYYYMMDD>/h_horse_scores.csv, h_races.csv, manifest.json
usage: run_h_daily.py --date YYYY-MM-DD [--card entries.csv] [--prod-dir DIR] [--out-root DIR]
"""
import argparse, csv, json, os, re, sys, subprocess, unicodedata, collections, datetime, hashlib, pathlib, zipfile, io, time, shutil
import numpy as np, pandas as pd
JST = datetime.timezone(datetime.timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo'); OPS = ROOT / 'ops'; HD = OPS / 'h_daily'
EXT = ROOT / 'validations/h_pipeline_extend_20270101'
V = ROOT / 'validations'
LOWJ = {'中山直樹', '松本秀克', '村上章', '中山直', '松本秀'}
MLOG = pathlib.Path('/workspace/banma-moisture-state/moisture_prediction_log.json')
def now(): return datetime.datetime.now(JST)
def log(*a): print(f'[{now():%H:%M:%S}]', *a, file=sys.stderr, flush=True)
num = lambda s: float(re.sub(r'^[☆★△▲◇]\s*', '', unicodedata.normalize('NFKC', str(s)))) if re.fullmatch(r'[☆★△▲◇]?\s*\d+(?:\.\d+)?', unicodedata.normalize('NFKC', str(s))) else None
N = lambda s: unicodedata.normalize('NFKC', s or '')

def fetch_month(y, m, cache):
    """公式月次ZIP（fetch_official_monthly.py と同じURL）。月内の結果は毎日増えるので取得日ごとに保存。"""
    tag = f'{y}_{m:02d}'; p = cache / f'races_{tag}_{now():%Y%m%d}.download'
    if not p.exists():
        url = f'https://www.keiba.go.jp/KeibaWeb/DataDownload/RaceDataDownload?type=monthly&k_year={y}&k_month={m}'
        tmp = p.with_suffix('.tmp')
        r = subprocess.run(['curl', '-sS', '--fail', '-o', str(tmp), url], capture_output=True, text=True, timeout=120)
        if r.returncode != 0: raise RuntimeError(f'月次ZIP取得失敗 {tag}: {r.stderr.strip()}')
        tmp.replace(p)
    z = zipfile.ZipFile(io.BytesIO(p.read_bytes())); T = {}
    for name in z.namelist():
        if name.endswith('.csv'):
            rows = list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
            T[name.split('_')[-1][:-4]] = [r for r in rows if r.get('競馬場') == '帯広ば']
    return T, p

def races_from_tables(tabs, d_from, d_to):
    """normalize.py / build_canonical.py と同じ規則（完了レースのみ）"""
    key = lambda r: r['競走年月日'] + f"-R{int(r['レース番号']):02d}"
    R = {}; H = collections.defaultdict(dict); P = collections.defaultdict(list)
    for T in tabs:
        for r in T.get('racelist', []): R[key(r)] = r
        for e in T.get('horselist', []): H[key(e)][int(e['馬番'])] = e
        for p in T.get('payback', []): P[key(p)].append(p)
    out = []
    for rid, r in sorted(R.items()):
        date = rid[:4] + '-' + rid[4:6] + '-' + rid[6:8]
        if not (d_from <= date <= d_to): continue
        entries = []; st = collections.Counter(); unknown = []
        for n, e in sorted(H[rid].items()):
            f = int(e['着順']) if e['着順'].isdigit() else None; s = 'finished' if f is not None else e['着差'].strip(); st[s] += 1
            if s in ['出走取消', '競走除外', '競走取止め']: continue
            if s not in ['finished', '競走中止', '失格']: unknown.append(s); continue
            entries.append(dict(horse_id=rid + f'-{n:02d}', name=e['馬名'], birth_date=e['生年月日'], umaban=n, gate=num(e['枠番']), sex={'セン': 'セ'}.get(e['性'], e['性']), age=num(e['齢']),
                                sled_weight=num(e['負担重量']), body_weight=num(e['馬体重']), jockey=e['騎手名'], finish=f, status=s))
        pays = {}
        for p in P[rid]:
            c = [num(p[f'３連単組番馬番{i}']) for i in [1, 2, 3]]; a_ = num(p['３連単払戻金（円）'])
            if all(v is not None for v in c) and a_ is not None: pays[tuple(map(int, c))] = a_
        m = num(r['馬場']); wins = sum(e['finish'] == 1 for e in entries); tops = sum(e['finish'] is not None and e['finish'] <= 3 for e in entries)
        if unknown or wins == 0 or tops < 3 or m is None: continue
        out.append(dict(race_id=rid, date=date, year=int(rid[:4]), race_no=int(r['レース番号']), name=r['レース名'], moisture=m,
                        trifecta_payouts=[dict(combo=list(c), yen=int(a_)) for c, a_ in pays.items()], entries=entries))
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--card'); ap.add_argument('--prod-dir'); ap.add_argument('--out-root')
    ap.add_argument('--keep-work', action='store_true')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    out_root = pathlib.Path(a.out_root) if a.out_root else HD / 'out'
    out_dir = out_root / DN
    if out_dir.exists(): print(json.dumps(dict(status='exists', dir=str(out_dir)), ensure_ascii=False)); return 0
    work = HD / 'work' / f'{DN}_{now():%H%M%S}'; work.mkdir(parents=True)
    # ---------- 履歴 ----------
    hist = json.load(open(EXT / 'canonical_races_ext.json'))
    last_hist = max(r['date'] for r in hist)
    prevday = (datetime.date.fromisoformat(D) - datetime.timedelta(days=1)).isoformat()
    added = []; zips = []
    if prevday > last_hist:
        y, m = int(last_hist[:4]), int(last_hist[5:7]); months = []
        while (y, m) <= (int(prevday[:4]), int(prevday[5:7])):
            months.append((y, m)); m += 1
            if m == 13: y, m = y + 1, 1
        tabs = []
        for y, m in months:
            if (y, m) == (int(last_hist[:4]), int(last_hist[5:7])): continue  # 12月分は延長済み
            T, p = fetch_month(y, m, HD / 'official_cache'); tabs.append(T); zips.append(str(p))
        added = races_from_tables(tabs, (datetime.date.fromisoformat(last_hist) + datetime.timedelta(days=1)).isoformat(), prevday)
    log('history', len(hist), 'added', len(added), 'through', max([r['date'] for r in added] or [last_hist]))
    # ---------- 当日の出走表 ----------
    birth = {}
    for r in hist + added:
        for e in r['entries']: birth[N(e['name'])] = e['birth_date']
    card_src = None; today = collections.OrderedDict()
    card = pathlib.Path(a.card) if a.card else None
    if card is None:
        c = EXT / 'racecard_grokbot' / f'test_{DN}' / f'entries_{DN}.csv'
        if c.is_file(): card = c
    prod_dir = pathlib.Path(a.prod_dir) if a.prod_dir else None
    if card and card.is_file():
        card_src = str(card)
        for row in csv.DictReader(open(card, encoding='utf-8-sig')):
            rid = row['rid']
            today.setdefault(rid, dict(race_id=rid, date=D, year=int(D[:4]), race_no=int(row['race_no']), name=row['race_name'], moisture=None, trifecta_payouts=[], entries=[]))
            if row.get('change_info') and re.search('取消|除外', row['change_info']): continue
            today[rid]['entries'].append(dict(horse_id=row['horse_id'], name=row['name'], birth_date=birth.get(N(row['name'])), umaban=int(row['umaban']), gate=num(row['gate']),
                                              sex={'セン': 'セ'}.get(row['sex'], row['sex']), age=num(row['age']), sled_weight=num(row['sled_weight']), body_weight=None,
                                              jockey=row['jockey'], finish=None, status='finished'))
    elif prod_dir and (prod_dir / 'horses.csv').is_file():
        card_src = str(prod_dir / 'horses.csv')
        rs = {r['race_id']: r for r in csv.DictReader(open(prod_dir / 'races.csv', encoding='utf-8-sig'))}
        for row in csv.DictReader(open(prod_dir / 'horses.csv', encoding='utf-8-sig')):
            rid = row['race_id']; r = rs[rid]
            today.setdefault(rid, dict(race_id=rid, date=D, year=int(D[:4]), race_no=int(r['race_no']), name=r['race_name'], moisture=None, trifecta_payouts=[], entries=[]))
            today[rid]['entries'].append(dict(horse_id=f"{rid}-{int(row['umaban']):02d}", name=row['name'], birth_date=birth.get(N(row['name'])), umaban=int(row['umaban']), gate=None,
                                              sex=row['sex'], age=num(row['age']), sled_weight=num(row['sled_weight']), body_weight=None, jockey=row['jockey'], finish=None, status='finished'))
    else:
        raise SystemExit(json.dumps(dict(status='no_card', date=D), ensure_ascii=False))
    for r in today.values(): r['entries'].sort(key=lambda e: e['umaban'])
    no_birth = sum(1 for r in today.values() for e in r['entries'] if e['birth_date'] is None)
    # ---------- 朝の水分 ----------
    table = json.load(open(EXT / 'morning_moisture_by_race.json'))
    L = json.load(open(MLOG))['races'] if MLOG.is_file() else {}
    def s1(rid):
        v = ((L.get(rid) or {}).get('v2') or {}).get('stage1') or {}
        return v.get('value') if isinstance(v, dict) else None
    allr = sorted(hist + added, key=lambda r: r['race_id'])
    lastoff = {}
    for r in allr: lastoff[r['date']] = r['moisture']
    days_sorted = sorted(lastoff)
    def lagday(d):
        prev = [x for x in days_sorted if x < d]; return lastoff[prev[-1]] if prev else None
    for r in added:
        v = s1(r['race_id']); table[r['race_id']] = float(v) if v is not None else float(lagday(r['date']))
    prod_m = {}
    if prod_dir and (prod_dir / 'races.csv').is_file():
        for r in csv.DictReader(open(prod_dir / 'races.csv', encoding='utf-8-sig')):
            try: prod_m[r['race_id']] = float(r['moisture_model_pct'])
            except (TypeError, ValueError): pass
    msrc = {}
    for rid in today:
        v = s1(rid)
        if v is not None: table[rid] = float(v); msrc[rid] = 'log_v2_stage1'
        elif rid in prod_m: table[rid] = prod_m[rid]; msrc[rid] = 'prod_races_moisture_model_pct'
        else: table[rid] = float(lagday(D)); msrc[rid] = 'prev_meeting_last_official'
    canon = sorted(hist + added + list(today.values()), key=lambda r: r['race_id'])
    json.dump(canon, open(work / 'canonical_races_ext.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(table, open(work / 'morning_table.json', 'w'))
    # ---------- 特徴量（本番 learnCore.js、水分=朝） ----------
    env = dict(os.environ, CANON=str(work / 'canonical_races_ext.json'), MMODE='table', MTABLE=str(work / 'morning_table.json'), OUTF=str(work / 'horse_rows_ext_morn.json'))
    r = subprocess.run(['node', str(HD / 'lib/dump_features.mjs')], env=env, capture_output=True, text=True, timeout=600)
    if r.returncode != 0: raise RuntimeError('dump_features 失敗: ' + r.stderr[-800:])
    r = subprocess.run([sys.executable, str(HD / 'lib/build_arrays.py')], env=dict(os.environ, HWORK=str(work), SUF='_morn'), capture_output=True, text=True, timeout=900)
    if r.returncode != 0: raise RuntimeError('build_arrays 失敗: ' + r.stderr[-800:])
    arr_chk = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ''
    _a = np.load(work / 'horse_arrays_ext_morn.npz'); A = {k: _a[k] for k in _a.files}; I = pd.read_csv(work / 'horse_index_ext_morn.csv')
    X0 = np.hstack([A['X29'], A['Xex']]); rid = I.rid.values; date = I.date.values.astype(str)
    # 前走の公式馬体重（過去の開催日のみ）
    bw = {}; key_of = {}
    for rr in canon:
        for e in rr['entries']:
            key_of[(rr['race_id'], e['umaban'])] = N(e['name']) + '|' + str(e['birth_date']); bw[(rr['race_id'], e['umaban'])] = e['body_weight']
    tsel = np.where(date == D)[0]
    hist_bw = collections.defaultdict(list)
    for rr in canon:
        if rr['date'] >= D: continue
        for e in rr['entries']:
            if e['body_weight'] and e['body_weight'] > 0: hist_bw[key_of[(rr['race_id'], e['umaban'])]].append((rr['date'], rr['race_id'], e['body_weight']))
    XH = X0[tsel].copy(); prev = np.full(len(tsel), np.nan); prev_src = [''] * len(tsel)
    for j, i in enumerate(tsel):
        h = sorted(hist_bw.get(key_of[(rid[i], int(I.u.values[i]))], []))
        if h: prev[j] = h[-1][2]; prev_src[j] = h[-1][1]
    XH[:, 2] = prev; XH[:, 13] = XH[:, 0] * prev; XH[:, 15] = prev * XH[:, 1]
    # ---------- 凍結モデル ----------
    fz = json.load(open(EXT / 'check_summary_y.json'))['frozen']
    _z = np.load(V / 'feature29_importance_20261227/_wf_models.npz', allow_pickle=True); P2 = {k: _z[k] for k in ['mu', 'sd', 'b', 'kind']}
    def apply(mid, x):
        hi = P2['kind'][mid] == 'hi'; w = 72 if hi else 36; xx = np.concatenate([x, x]) if hi else x
        mu = P2['mu'][mid, :w]; sd = np.maximum(P2['sd'][mid, :w], 1e-9); b = P2['b'][mid]
        return float(b[0] + (b[1:w + 1] * ((np.where(np.isnan(xx), mu, xx) - mu) / sd)).sum())
    rows = []
    for j, i in enumerate(tsel):
        rr = today[rid[i]]; u = int(I.u.values[i]); e = next(x for x in rr['entries'] if x['umaban'] == u)
        is_grade = int(A['X29'][i, 28] == 1); sub = I.subtype.values[i]
        layer = '重賞' if is_grade else ('≤3歳' if I.layer.values[i] == 'Y' else '≥4歳平場')
        m = table[rid[i]]; kind = 'hi' if m >= 3.0 else ('r' if m >= 1.8 else 'n')
        raw = apply(fz[kind]['model_id'], XH[j]) if layer == '≤3歳' else np.nan
        rows.append(dict(race_id=rid[i], race_no=rr['race_no'], race_name=rr['name'], layer=layer, subtype=sub, umaban=u, name=e['name'], jockey=e['jockey'],
                         mem=int(A['mem'][i]), hs=float(A['X29'][i, 24]) if np.isfinite(A['X29'][i, 24]) else 0.0, moisture_morning=m, moisture_source=msrc[rid[i]],
                         model=kind if layer == '≤3歳' else '', prev_bw=prev[j], prev_bw_race=prev_src[j], raw=raw))
    df = pd.DataFrame(rows)
    df['pen'] = np.where(df.mem == 1, 0.0, 0.05 * np.minimum(df.hs, 3.0))
    df['s0'] = np.maximum(df.raw, 0.001) - df.pen
    df['lowj'] = df.jockey.isin(LOWJ) & (df.mem == 0)
    sdv = df.groupby('race_id').s0.transform(lambda s: float(np.std(s)))
    df['score'] = np.where(df.layer == '≤3歳', df.s0 - np.where(df.lowj, 0.05 * sdv, 0.0), np.nan)
    df['h_rank'] = np.nan; df['in_box'] = 0
    races = []
    for r_, g in df.groupby('race_id', sort=True):
        lay = g.layer.iloc[0]; box = []
        if lay == '≤3歳':
            o = g.sort_values(['score', 'umaban'], ascending=[False, True])
            order = list(o.umaban[o.mem == 1]) + list(o.umaban[o.mem != 1])
            for k, u in enumerate(order): df.loc[(df.race_id == r_) & (df.umaban == u), 'h_rank'] = k + 1
            box = order[:3]; df.loc[(df.race_id == r_) & df.umaban.isin(box), 'in_box'] = 1
            src = 'h_static_y_frozen_20261107'
        elif lay == '≥4歳平場': src = 'prod_code_substitute'
        else: src = 'graded_rebuild_p4'
        races.append(dict(race_id=r_, race_no=int(g.race_no.iloc[0]), race_name=g.race_name.iloc[0], layer=lay, field=len(g), moisture_morning=g.moisture_morning.iloc[0],
                          moisture_source=g.moisture_source.iloc[0], h_source=src, h_box='-'.join(map(str, sorted(box))), h_order='-'.join(map(str, box))))
    tmp = out_root / f'.{DN}.tmp_{now():%H%M%S}'; tmp.mkdir(parents=True)
    df.drop(columns=['pen', 's0']).to_csv(tmp / 'h_horse_scores.csv', index=False)
    pd.DataFrame(races).to_csv(tmp / 'h_races.csv', index=False)
    man = dict(kind='h_static_daily', date=D, generated_at=now().isoformat(timespec='seconds'), card_source=card_src, history_through=max([r['date'] for r in added] or [last_hist]),
               history_added_races=len(added), monthly_zips=zips, frozen_models=fz, horses_without_birth_date=no_birth, arrays_check=arr_chk,
               policy='発走前データのみ（出走表・前日までの公式結果・朝の水分）。当日馬体重・オッズ・人気は使わない。再学習なし。',
               layers={k: int(v) for k, v in pd.DataFrame(races).layer.value_counts().items()})
    json.dump(man, open(tmp / 'manifest.json', 'w'), ensure_ascii=False, indent=1)
    os.rename(tmp, out_dir)
    if not a.keep_work: shutil.rmtree(work)  # 作業用の中間（毎回作り直せるもの）
    print(json.dumps(dict(status='ok', dir=str(out_dir), races=len(races), no_birth=no_birth), ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
