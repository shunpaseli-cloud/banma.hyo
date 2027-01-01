#!/usr/bin/env python3
"""夜の3系統比較（本番・影 shadow_current_prod・再建 P4_layer_rule）。
既存ファイルは削除・上書きしない。再建側へ共有する内容は allowlist で限定する。
usage: three_way_settle.py --date YYYY-MM-DD [--root DIR] [--results FILE] [--dry-run --out DIR --share-out DIR]
"""
import sys, os, csv, json, io, re, argparse, pathlib, fcntl, hashlib, shlex, shutil
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
P = pathlib.Path
JST = timezone(timedelta(hours=9))
ROOT = P('/home/workdir/banma-hyo')
LIVE = ROOT / 'shadow_records'
REBUILD = P(os.environ.get('BANMA_REBUILD_SHARE', '/home/workdir/banma-v2-rebuild/share_for_lambda'))
REBUILD_HOME = P('/home/workdir/banma-v2-rebuild')
SHARE = REBUILD_HOME / 'share_from_lambda'
START = '2027-01-02'
SYSTEMS = ['prod', 'shadow', 'rebuild']
NAMES = {'prod': '本番', 'shadow': '影（旧本番）', 'rebuild': '再建'}
LAYERS = ['全体', '≤3歳', '≥4歳平場', '重賞']

def now(): return datetime.now(JST)
def norm(d):
    s = str(d).replace('-', '')
    if not re.fullmatch(r'\d{8}', s): raise ValueError(f'日付が不正: {d}')
    return datetime.strptime(s, '%Y%m%d').strftime('%Y-%m-%d')
def jp(d): return f'{d[:4]}年{int(d[5:7])}月{int(d[8:10])}日'
def within(p, base):
    p, base = P(p).resolve(), P(base).resolve()
    return p == base or base in p.parents
def sha(p): return hashlib.sha256(P(p).read_bytes()).hexdigest()
def rcsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def bstr(b): return '' if b is None else '-'.join(str(x) for x in sorted(b))
def pct(a, b): return round(100 * a / b, 2) if b else None

class Run:
    def __init__(self, root, rebuild, dry):
        self.root, self.rebuild, self.dry = P(root), P(rebuild), dry
        self.warnings, self.errors, self.inputs = [], [], {}

    def track(self, p):
        self.inputs[str(p)] = sha(p)

    def read(self, p, dn, key='race_id'):
        p = P(p)
        if not p.is_file(): return None
        try:
            self.track(p)
            out = {}
            for r in rcsv(p):
                rid = r.get(key) or ''
                if not re.fullmatch(re.escape(dn) + r'-R\d{2}', rid):
                    raise ValueError(f'対象日以外または不正なレースID: {rid}')
                if rid in out: raise ValueError(f'レースID重複: {rid}')
                out[rid] = r
            return out
        except Exception as e:
            self.errors.append(f'{p}: {e}')
            return None

    def box(self, s, label, required=False):
        if s is None or str(s).strip() == '':
            if required: self.errors.append(f'{label}: BOXが空')
            return None
        try:
            xs = [int(x) for x in str(s).replace(',', '-').split('-') if x.strip()]
            if len(xs) != 3 or len(set(xs)) != 3 or any(x <= 0 for x in xs): raise ValueError()
            return frozenset(xs)
        except (ValueError, TypeError):
            self.errors.append(f'{label}: 3頭BOXとして読めない: {s}')
            return None

def judge(o, box):
    hp = [y for c, y in o['_pays'] if c == box]
    hit = int(bool(hp)); k = len(box & o['_top3'])
    return {'hit': hit, 'pay': sum(hp), 'zero': int(not hit and not o['_deadheat'] and k == 0), 'n_in_top3': k}

def parse_official(res, D):
    dn = D.replace('-', '')
    meta = (res.get('meta') or {}).get('date')
    if meta and norm(meta) != D: raise ValueError(f'公式結果の日付が違う: {meta} / {D}')
    out = {}
    for r in res.get('races', []):
        if not r: continue
        if r.get('date') and norm(r['date']) != D: raise ValueError(f'公式結果に別の日のレース: {r.get("date")}')
        rid = f"{dn}-R{int(r['race_no']):02d}"
        out[rid] = None
        if r.get('status') != '確定' or not r.get('三連単'): continue
        finish = [{'finish': int(h['着順']), 'umaban': int(h['馬番']), 'horse': str(h.get('馬名') or '')}
                  for h in sorted(r.get('top3') or [], key=lambda h: int(h['着順']))]
        pays, payouts = [], []
        valid = True
        for bet in ('三連単', '三連複'):
            for p in r.get(bet) or []:
                combo = str(p.get('組合せ') or '')
                try:
                    hs = [int(x) for x in combo.split('-')]
                    yen = int(p['払戻円'])
                    if len(hs) != 3: raise ValueError()
                except (ValueError, TypeError, KeyError):
                    if bet == '三連単': valid = False
                    continue
                payouts.append({'bet': bet, 'combo': combo, 'yen': yen})
                if bet == '三連単': pays.append((frozenset(hs), yen))
        if not valid or not pays: continue
        top3 = frozenset(h['umaban'] for h in finish).union(*[c for c, _ in pays])
        out[rid] = {'finish': finish, 'payouts': payouts, '_pays': pays, '_top3': top3,
                    '_deadheat': len(pays) > 1}
    return out

def official(run, D, explicit=None):
    dn = D.replace('-', '')
    if explicit:
        files = [P(explicit)]
    else:
        files = sorted((run.root / 'settle' / dn).glob('official_results_*.json'),
                       key=lambda p: (p.stat().st_mtime_ns, p.name))
    off = {}
    for p in files:
        try:
            run.track(p)
            data = parse_official(json.loads(P(p).read_text(encoding='utf-8-sig')), D)
            for rid, o in data.items():
                # 後の取得が未確定でも、それ以前に確認できた確定結果は残す。
                if o is not None or rid not in off: off[rid] = o
        except Exception as e:
            run.errors.append(f'{p}: {e}')
    return off

def load_day(run, D, explicit=None):
    dn = D.replace('-', '')
    pd = run.root / 'prod' / dn
    C = run.read(pd / 'consensus_rain_boxes.csv', dn)
    G = run.read(pd / 'graded_p4_boxes.csv', dn)
    R = run.read(pd / 'races.csv', dn)
    S = run.read(run.root / 'shadow_current_prod' / dn / 'races.csv', dn)
    B = run.read(run.rebuild / f'daily_{dn}' / 'box.csv', dn, 'rid')
    off = official(run, D, explicit)
    c, g, r, s, b = [x or {} for x in (C, G, R, S, B)]
    rows = []
    for rid in sorted(set(c) | set(g) | set(r) | set(s) | set(b) | set(off)):
        def graded_base():
            if rid in g and g[rid].get('box'): return run.box(g[rid]['box'], f'{rid} graded'), 'graded_p4_boxes.csv'
            if rid in r: return run.box(r[rid].get('box'), f'{rid} prod'), 'prod/races.csv'
            return None, ''
        boxes, sources = {}, {}
        if rid in c:
            boxes['prod'] = run.box(c[rid].get('box'), f'{rid} consensus', True)
            sources['prod'] = 'consensus_rain_boxes.csv'
        else:
            boxes['prod'], sources['prod'] = graded_base()
            if C is not None and boxes['prod'] is not None:
                run.warnings.append(f'{rid}: 合議記録に無いため、その日の本番出力を使用')

        if rid in s:
            boxes['shadow'] = run.box(s[rid].get('box'), f'{rid} shadow', True)
            sources['shadow'] = 'shadow_current_prod'
            if rid in c and c[rid].get('cur_box'):
                other = run.box(c[rid]['cur_box'], f'{rid} cur_box')
                if other != boxes['shadow']:
                    run.warnings.append(f'{rid}: shadow_current_prod と cur_box が不一致（shadow_current_prod を使用）')
        elif rid in c:
            boxes['shadow'] = run.box(c[rid].get('cur_box'), f'{rid} cur_box', True)
            sources['shadow'] = 'consensus_rain_boxes.csv:cur_box'
            run.warnings.append(f'{rid}: 影の保存がないため cur_box を使用')
        elif run.dry and C is None:
            boxes['shadow'], src = graded_base()
            sources['shadow'] = f'試験用: {src}' if src else ''
        else:
            boxes['shadow'], sources['shadow'] = None, ''

        if rid in b:
            col = 'box_P4_layer_rule' if 'box_P4_layer_rule' in b[rid] else 'box'
            boxes['rebuild'] = run.box(b[rid].get(col), f'{rid} rebuild')
            sources['rebuild'] = f'box.csv:{col}'
        else:
            boxes['rebuild'], sources['rebuild'] = None, ''

        bl = b.get(rid, {}).get('layer', '')
        if rid in c and c[rid].get('layer'):
            layer = c[rid]['layer']
        elif rid in r:
            layer = r[rid].get('layer', '')
            if layer == '重賞' and bl and bl != '重賞' and not str(g.get(rid, {}).get('box_source', '')).startswith('rebuild_p4_graded'):
                layer = bl
        else:
            layer = s.get(rid, {}).get('layer') or bl or '不明'
        o = off.get(rid)
        row = {'date': D, 'race_id': rid, 'race_no': int(rid[-2:]), 'layer': layer or '不明',
               'status': '確定' if o else '未確定',
               'finish': ' / '.join(f"{h['finish']}着 {h['umaban']}番" for h in o['finish']) if o else '',
               'trifecta': ' / '.join(f"{p['combo']}（{p['yen']}円）" for p in o['payouts'] if p['bet'] == '三連単') if o else '',
               '_off': o, '_rebuild_layer': bl or '不明'}
        for k in SYSTEMS:
            bx = boxes[k]
            row[k + '_box'] = bstr(bx)
            row[k + '_source'] = sources[k]
            j = judge(o, bx) if o is not None and bx is not None else None
            for m in ('hit', 'pay', 'zero', 'n_in_top3'):
                row[f'{k}_{m}'] = j[m] if j is not None else ''
            row[k + '_roi_pct'] = pct(j['pay'], 600) if j is not None else ''
        rows.append(row)
    return {'date': D, 'rows': rows, 'official': off}

def agg(rows, k):
    xs = [r for r in rows if r[k + '_hit'] != '']
    n = len(xs); h = sum(int(r[k + '_hit']) for r in xs); pay = sum(int(r[k + '_pay']) for r in xs)
    return {'races': n, 'hits': h, 'hit_rate_pct': pct(h, n), 'stake_yen': 600 * n,
            'return_yen': pay, 'roi_pct': pct(pay, 600 * n), 'zero': sum(int(r[k + '_zero']) for r in xs)}

def summarize(scope, rows):
    out = []
    for comparison in ('all_available', 'common'):
        base = rows if comparison == 'all_available' else [r for r in rows if all(r[k + '_hit'] != '' for k in SYSTEMS)]
        for layer in LAYERS:
            xs = [r for r in base if layer == '全体' or r['layer'] == layer]
            for k in SYSTEMS:
                out.append({'scope': scope, 'comparison': comparison, 'layer': layer, 'system': k, **agg(xs, k)})
    return out

SUMCOLS = ['scope', 'comparison', 'layer', 'system', 'races', 'hits', 'hit_rate_pct', 'stake_yen', 'return_yen', 'roi_pct', 'zero']

def csvtext(cols, rows):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore', lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    return f.getvalue()

def race_cols():
    cols = ['date', 'race_id', 'race_no', 'layer', 'status', 'finish', 'trifecta']
    for k in SYSTEMS:
        cols += [f'{k}_{m}' for m in ('box', 'hit', 'pay', 'roi_pct', 'zero', 'n_in_top3', 'source')]
    return cols

def clean(rows): return [{k: v for k, v in r.items() if not k.startswith('_')} for r in rows]

def markdown(D, start, days, daily, cum, history, notes, age4=None, reference=None):
    def val(x, suffix=''): return '—' if x is None else f'{x}{suffix}'
    def table(title, rows):
        out = [f'## {title}', '']
        for comp in ('all_available', 'common'):
            if comp == 'common':
                xs = [x for x in rows if x['comparison'] == comp and x['layer'] == '全体']
                ys = [x for x in rows if x['comparison'] == 'all_available' and x['layer'] == '全体']
                if all(x['races'] == y['races'] for x, y in zip(xs, ys)): continue
                out += ['3系統すべてがそろった同じレースのみ：', '']
            out += ['| 層 | 系列 | R | 的中 | 的中率 | 回収率 | 0頭絡み |', '|---|---|---:|---:|---:|---:|---:|']
            for x in rows:
                if x['comparison'] != comp: continue
                out.append(f"| {x['layer']} | {NAMES[x['system']]} | {x['races']} | {x['hits']} | {val(x['hit_rate_pct'], '%')} | {val(x['roi_pct'], '%')} | {x['zero']} |")
            out.append('')
        return out
    md = [f'# 3系統比較 {jp(D)}', '', f'累積期間: {jp(start)}〜{jp(D)}。三連単3頭BOX、1R 600円。未確定・保存なしは集計外。再建は box.csv の P4_layer_rule。', '']
    md += age4_markdown(D, start, age4)
    md += ['## レースごと', '', '各欄: BOX ／ 的中・払戻・回収率・0頭絡み', '', '| R | 層 | 着順 | 本番 | 影（旧本番） | 再建 |', '|---|---|---|---|---|---|']
    for r in days[-1]['rows']:
        cells = []
        for k in SYSTEMS:
            bx = r[k + '_box']
            if not bx: cells.append('保存なし')
            elif r[k + '_hit'] == '': cells.append(f'{bx} ／ 未確定')
            else:
                hit = '的中' if r[k + '_hit'] else '不的中'
                cells.append(f"{bx} ／ {hit}・{r[k + '_pay']}円・{r[k + '_roi_pct']}%・0頭絡み{r[k + '_zero']}")
        md.append(f"| {r['race_no']}R | {r['layer']} | {r['finish'] or '未確定'} | " + ' | '.join(cells) + ' |')
    md.append('')
    md += table('当日', daily) + table('累積', cum)
    md += ['## 日別一覧', '', '各欄: 的中/R・回収率・0頭絡み', '', '| 日付 | 層 | 本番 | 影（旧本番） | 再建 |', '|---|---|---|---|---|']
    idx = {(x['scope'], x['comparison'], x['layer'], x['system']): x for x in history}
    for day in days:
        for layer in LAYERS:
            cells = []
            for k in SYSTEMS:
                x = idx[(day['date'], 'all_available', layer, k)]
                cells.append(f"{x['hits']}/{x['races']}・{val(x['roi_pct'], '%')}・{x['zero']}")
            md.append(f"| {jp(day['date'])} | {layer} | " + ' | '.join(cells) + ' |')
    md.append('')
    if notes: md += ['## 注意', ''] + [f'- {n}' for n in notes] + ['']
    if reference is not None: md += reference_markdown(reference)
    else: md += ['## 過去の参考成績（固定）', '', '保存済みの参考表を読み込めませんでした。', '']
    return '\n'.join(md)

REFERENCE = LIVE / 'three_way' / 'reference_20270101.csv'
REFCOLS = ['period_start', 'period_end', 'layer', 'system', 'races', 'hits', 'hit_rate_pct',
           'stake_yen', 'return_yen', 'roi_pct', 'zero', 'source']
AGE4_LABEL = '≥4歳平場：再建P4（影・並走中）'

def create_reference():
    """固定の過去参考表を一度だけ作成する。夜の処理からは呼ばない。"""
    refuse_symlink(REFERENCE)
    if REFERENCE.exists():
        print(json.dumps({'status': 'reference_exists', 'file': str(REFERENCE)}, ensure_ascii=False)); return 0
    cs = 'validations/consensus_box_20270101/race_level_consensus.csv'
    ps = 'validations/prod_app_backtest_20270101/out/T1_main_layers.csv'
    raw = rcsv(ROOT / cs)
    if len({r['rid'] for r in raw}) != len(raw): raise ValueError('過去参考データのレースIDが重複')
    rows = []
    def num(v):
        x = float(v)
        if not x.is_integer(): raise ValueError(f'整数でない値: {v}')
        return int(x)
    periods = [('2024-01-01', '2026-12-21'), ('2026-05-04', '2026-12-21')]
    for a, b in periods:
        xs = [r for r in raw if a <= r['date'] <= b]
        unknown = {r['layer'] for r in xs} - set(LAYERS[1:])
        if unknown: raise ValueError(f'過去参考データの層が不明: {unknown}')
        for layer in LAYERS:
            ys = [r for r in xs if layer == '全体' or r['layer'] == layer]
            for k, name in [('base', '基準 H_prev_all3'), ('p4', '再建P4')]:
                n = len(ys)
                h = sum(num(r[k + '_h']) for r in ys)
                pay = sum(num(r[k + '_p']) for r in ys)
                z = sum(num(r[k + '_z']) for r in ys)
                rows.append(dict(zip(REFCOLS, [a, b, layer, name, n, h, pct(h, n), 600*n, pay, pct(pay, 600*n), z, cs])))
    prod = [r for r in rcsv(ROOT / ps) if r['system'] == 'PROD']
    if sorted(r['group'] for r in prod) != sorted(LAYERS): raise ValueError('本番アプリPRODの層が不足または重複')
    pm = {r['group']: r for r in prod}
    if num(pm['全体']['races']) != 1189: raise ValueError('本番アプリPRODが1,189Rではない')
    for layer in LAYERS:
        r = pm[layer]; n = num(r['races']); h = num(r['hits']); pay = num(r['payout'])
        if num(r['stake']) != 600*n: raise ValueError('本番アプリPRODの賭け金が600円/Rではない')
        rows.append(dict(zip(REFCOLS, ['2026-05-04', '2026-12-21', layer, '本番アプリ（PROD）',
                                      n, h, pct(h, n), 600*n, pay, pct(pay, 600*n), num(r['zero']), ps])))
    REFERENCE.parent.mkdir(parents=True, exist_ok=True)
    tmp = REFERENCE.parent / ('.reference_tmp_' + now().strftime('%Y%m%d_%H%M%S_%f'))
    with open(tmp, 'x', encoding='utf-8', newline='') as f: f.write(csvtext(REFCOLS, rows))
    os.link(tmp, REFERENCE)
    os.unlink(tmp)
    print(json.dumps({'status': 'reference_created', 'file': str(REFERENCE), 'rows': len(rows)}, ensure_ascii=False))
    return 0

def metric_line(label, x):
    def v(n, suffix=''): return '—' if n is None or n == '' else f'{n}{suffix}'
    return (f"| {label} | {x['races']} | {x['hits']} | {v(x['hit_rate_pct'], '%')} | "
            f"{v(x['roi_pct'], '%')} | {x['zero']} |")

def age4_summary(run, days):
    rows = []
    for day in days:
        dn = day['date'].replace('-', '')
        H = None
        for kind in ('shadow_H_prev_all3', 'H_prev_all3'):
            p = run.root / kind / dn / 'races.csv'
            if p.is_file():
                H = run.read(p, dn)
                break
        for r in day['rows']:
            if r['layer'] != '≥4歳平場': continue
            x = dict(r)
            if r.get('rebuild_source') != 'box.csv:box_P4_layer_rule':
                for m in ('hit', 'pay', 'zero', 'n_in_top3'): x['rebuild_' + m] = ''
            h = (H or {}).get(r['race_id'])
            hb = run.box(h.get('box'), f"{r['race_id']} H_prev_all3") if h else None
            j = judge(r['_off'], hb) if r['_off'] is not None and hb is not None else None
            for m in ('hit', 'pay', 'zero', 'n_in_top3'):
                x['base_' + m] = j[m] if j is not None else ''
            rows.append(x)
    out = []
    for comp in ('all_available', 'common'):
        if comp == 'common':
            keys = ['prod', 'base', 'rebuild'] if any(r['base_hit'] != '' for r in rows) else ['prod', 'rebuild']
            xs = [r for r in rows if all(r[k + '_hit'] != '' for k in keys)]
        else:
            xs = rows
        for k, name in [('prod', '本番'), ('base', '基準 H_prev_all3'), ('rebuild', AGE4_LABEL), ('shadow', '影（旧本番）')]:
            out.append({'comparison': comp, **{'system': k, 'label': name}, **agg(xs, k)})
    return out

AGE4COLS = ['comparison', 'system', 'label', 'races', 'hits', 'hit_rate_pct', 'stake_yen', 'return_yen', 'roi_pct', 'zero']

def age4_markdown(D, start, rows):
    md = [f'## {AGE4_LABEL}', '',
          f'≥4歳平場の再建P4は本番に入れていない影の記録です。BOXは daily_<日付>/box.csv の box_P4_layer_rule。累積期間: {jp(start)}〜{jp(D)}。', '']
    base_exists = any(x['system'] == 'base' and int(x['races']) > 0 for x in rows)
    comps = ['all_available']
    a = [x for x in rows if x['comparison'] == 'all_available' and x['system'] != 'shadow' and (base_exists or x['system'] != 'base')]
    c = [x for x in rows if x['comparison'] == 'common' and x['system'] != 'shadow' and (base_exists or x['system'] != 'base')]
    if any(x != y for x, y in [(p[k], q[k]) for p, q in zip(a, c) for k in ('races', 'hits', 'return_yen', 'zero')]):
        comps.append('common')
    for comp in comps:
        if comp == 'common':
            md += ['比較対象がそろった同じレースのみ：', '']
        md += ['| 系列 | R | 的中 | 的中率 | 回収率 | 0頭絡み |', '|---|---:|---:|---:|---:|---:|']
        for x in rows:
            if x['comparison'] != comp: continue
            if x['system'] == 'base' and not base_exists:
                md.append('| 基準 H_prev_all3 | — | 保存なし | — | — | — |')
            else:
                label = f"**{x['label']}**" if x['system'] == 'rebuild' else x['label']
                md.append(metric_line(label, x))
        md.append('')
    base_n = next(x['races'] for x in rows if x['comparison'] == 'all_available' and x['system'] == 'base')
    if not base_exists:
        md += ['基準 H_prev_all3 は、この期間の毎日の保存データがないため累積を計算していません。過去の成績は末尾の参考表を参照してください。別に、合議前の本番（影・旧本番）の累積を載せています。', '']
    else:
        md += [f'基準 H_prev_all3 は保存済みの日次BOXで集計（{base_n}R）。影（旧本番）は合議前の本番で、基準 H_prev_all3 とは別です。', '']
    return md

def reference_markdown(rows):
    md = ['## 過去の参考成績（固定）', '',
          '毎晩同じ参考表です。2027年1月2日以降の日次・累積には含めません。回収率は1R 600円。', '']
    periods = []
    for r in rows:
        p = (r['period_start'], r['period_end'])
        if p not in periods: periods.append(p)
    for a, b in periods:
        md += [f'### {jp(a)}〜{jp(b)}', '', '| 層 | 系列 | R | 的中 | 的中率 | 回収率 | 0頭絡み |', '|---|---|---:|---:|---:|---:|---:|']
        for layer in LAYERS:
            for r in rows:
                if (r['period_start'], r['period_end']) == (a, b) and r['layer'] == layer:
                    md.append(f'| {layer} ' + metric_line(r['system'], r))
        md.append('')
    md += ['- 注記：基準は、その日の前のレースの公式水分を使った版です。朝の水分の版は、2024〜2026年で349的中・86.76%です。',
           '- 本番アプリ（PROD）は2026年5月4日〜12月21日の1,189Rです。同じ期間の基準・再建P4は1,195Rで、対象レース数が異なります。', '']
    return md

def refuse_symlink(p):
    p = P(p)
    # 既存パスの途中も含め、出力先のシンボリックリンクをたどらない。
    a = p.absolute()
    for q in [a, *a.parents]:
        if q.is_symlink(): raise RuntimeError(f'シンボリックリンクには書き込まない: {q}')

def write_bundle(dest, files):
    """新規ディレクトリとして一括保存。既存ディレクトリは置換えない。"""
    dest = P(dest)
    refuse_symlink(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists(): raise FileExistsError(dest)
    tmp = dest.parent / f'.tmp_{dest.name}_{os.getpid()}_{now().strftime("%H%M%S%f")}'
    tmp.mkdir()
    for name, content in files.items():
        with open(tmp / name, 'x', encoding='utf-8', newline='') as f: f.write(content)
    if dest.exists(): raise FileExistsError(dest)
    os.rename(tmp, dest)

def same(dest, files):
    dest = P(dest)
    if not dest.is_dir() or dest.is_symlink(): return False
    for name, content in files.items():
        p = dest / name
        if not p.is_file() or p.is_symlink() or p.read_bytes() != content.encode('utf-8'): return False
    return True

def latest_local(daydir):
    runs = sorted(p for p in P(daydir).glob('run_*') if p.is_dir() and not p.is_symlink()) if P(daydir).exists() else []
    return runs[-1] if runs else None

def share_files(day, cumulative_days, start):
    """再建側に渡す唯一の生成関数。本番・影のBOX、成績、層、警告、パスを参照しない。"""
    finish, payouts, races = [], [], []
    def rb_layer(r): return r['_rebuild_layer']
    for r in day['rows']:
        o = r['_off']
        if o is not None:
            for h in o['finish']:
                finish.append({'date': day['date'], 'race_id': r['race_id'], 'finish': h['finish'],
                               'umaban': h['umaban'], 'horse_name': h['horse']})
            if not o['finish']:
                # 着順欄がなく三連単だけある場合も、三連単の順を着順として推定しない。
                pass
            for p in o['payouts']:
                payouts.append({'date': day['date'], 'race_id': r['race_id'], 'bet_type': p['bet'],
                                'combination': p['combo'], 'payout_yen_per_100': p['yen']})
        if r['rebuild_box']:
            races.append({'date': day['date'], 'race_id': r['race_id'], 'layer': rb_layer(r),
                          'status': r['status'], 'rebuild_box': r['rebuild_box'],
                          'stake_yen': 600 if r['rebuild_hit'] != '' else '',
                          **{m: r['rebuild_' + m] for m in ('hit', 'pay', 'roi_pct', 'zero', 'n_in_top3')}})
    summary = []
    cum = [r for d in cumulative_days if d['date'] <= day['date'] for r in d['rows']]
    for scope, rows in (('daily', day['rows']), ('cumulative', cum)):
        for layer in LAYERS:
            xs = [r for r in rows if layer == '全体' or rb_layer(r) == layer]
            summary.append({'scope': scope, 'from_date': day['date'] if scope == 'daily' else start,
                            'to_date': day['date'], 'layer': layer, **agg(xs, 'rebuild')})
    return {
        'finish.csv': csvtext(['date', 'race_id', 'finish', 'umaban', 'horse_name'], finish),
        'payouts.csv': csvtext(['date', 'race_id', 'bet_type', 'combination', 'payout_yen_per_100'], payouts),
        'rebuild_races.csv': csvtext(['date', 'race_id', 'layer', 'status', 'rebuild_box', 'stake_yen', 'hit', 'pay', 'roi_pct', 'zero', 'n_in_top3'], races),
        'rebuild_summary.csv': csvtext(['scope', 'from_date', 'to_date', 'layer', 'races', 'hits', 'hit_rate_pct', 'stake_yen', 'return_yen', 'roi_pct', 'zero'], summary),
    }

def share_write(base, day, files):
    dn = day['date'].replace('-', '')
    dest = P(base) / f'daily_{dn}'
    refuse_symlink(dest)
    if not any(day['official'].values()): return {'date': day['date'], 'status': 'no_confirmed_results'}
    if not dest.exists():
        write_bundle(dest, files)
        return {'date': day['date'], 'status': 'created', 'dir': str(dest)}
    revisions = sorted(p for p in dest.glob('revision_*') if p.is_dir() and not p.is_symlink())
    latest = revisions[-1] if revisions else dest
    if same(latest, files): return {'date': day['date'], 'status': 'unchanged', 'dir': str(latest)}
    rev = dest / ('revision_' + now().strftime('%Y%m%d_%H%M%S_%f'))
    write_bundle(rev, files)
    return {'date': day['date'], 'status': 'revision_created', 'dir': str(rev)}

def date_dirs(paths):
    out = set()
    for parent, prefix in paths:
        parent = P(parent)
        if not parent.is_dir(): continue
        for p in parent.iterdir():
            if not p.is_dir() or not p.name.startswith(prefix): continue
            s = p.name[len(prefix):]
            if re.fullmatch(r'\d{8}', s):
                try: out.add(norm(s))
                except ValueError: pass
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date')
    ap.add_argument('--root', default=str(LIVE))
    ap.add_argument('--results')
    ap.add_argument('--rebuild-root', default=str(REBUILD))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out', help='試験用の比較表の出力先')
    ap.add_argument('--share-out', help='試験用の共有出力先')
    ap.add_argument('--start', help='試験用の累積開始日')
    ap.add_argument('--no-share', action='store_true')
    ap.add_argument('--wrapper', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--since', type=float, help=argparse.SUPPRESS)
    ap.add_argument('--create-reference', action='store_true', help='固定の過去参考表を初回のみ作成')
    a = ap.parse_args()
    if a.create_reference: return create_reference()
    if not a.date: ap.error('--date が必要')
    D = norm(a.date)
    if a.wrapper:
        extra = argparse.ArgumentParser(add_help=False)
        extra.add_argument('--root'); extra.add_argument('--results'); extra.add_argument('--date')
        e, _ = extra.parse_known_args(shlex.split(os.environ.get('BANMA_SETTLE_EXTRA', '')))
        if e.root: a.root = e.root
        if e.results: a.results = e.results
        if e.date: D = norm(e.date)
    root = P(a.root).absolute()
    dryroot = LIVE / '_dryrun'
    isolated = a.dry_run or root.resolve() != LIVE.resolve()
    dn = D.replace('-', '')
    if not a.dry_run and D < START:
        print(json.dumps({'status': 'three_way_before_start', 'date': D, 'start': START}, ensure_ascii=False)); return 0
    if not isolated and (a.out or a.share_out or a.start):
        ap.error('本番の出力先・共有先・開始日は変更できない')

    if a.dry_run:
        if not a.out or (not a.share_out and not a.no_share):
            ap.error('--dry-run には --out と --share-out（または --no-share）が必要')
        out = P(a.out).absolute()
        share = P(a.share_out).absolute() if a.share_out else None
    elif isolated:
        out = root / 'three_way'
        share = root / 'three_way_share_test'
    else:
        out, share = LIVE / 'three_way', SHARE

    if isolated:
        for p in (out, share):
            if p is None: continue
            if within(p, REBUILD_HOME) or within(p, LIVE / 'three_way') or p.resolve() == LIVE.resolve():
                ap.error(f'試験の出力先として使えない: {p}')
        if a.dry_run:
            for p in (out, share):
                if p is not None and (not within(p, dryroot) or p.resolve() == dryroot.resolve()):
                    ap.error(f'--dry-run の出力先は {dryroot} 配下に限る')
    if share is not None and (within(share, out) or within(out, share)):
        ap.error('比較表と共有先は別のフォルダにする')
    start = norm(a.start) if a.start else (D if a.dry_run else START)
    if start > D: ap.error('開始日が対象日より後')

    refuse_symlink(out)
    if share is not None and not a.no_share: refuse_symlink(share)
    out.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(out), os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        run = Run(root, a.rebuild_root, a.dry_run)
        dates = date_dirs([(root / 'prod', ''), (root / 'shadow_current_prod', ''), (root / 'settle', ''),
                           (P(a.rebuild_root), 'daily_')])
        dates = sorted({d for d in dates if start <= d <= D} | {D})
        # 明示結果は当日分。過去日は保存済み公式結果から再集計する。
        days = [load_day(run, d, a.results if d == D and a.results else None) for d in dates]
        days = [d for d in days if d['rows'] or d['date'] == D]
        allrows = [r for d in days for r in d['rows']]
        history = []
        for d in days: history += summarize(d['date'], d['rows'])
        daily = summarize(D, days[-1]['rows'])
        cum = summarize('cumulative', allrows)
        age4 = age4_summary(run, days)
        reference = None
        try:
            reference = rcsv(REFERENCE)
            run.track(REFERENCE)
            if not reference or any(k not in reference[0] for k in REFCOLS):
                raise ValueError('参考表の列が不正')
        except Exception as e:
            reference = None
            run.errors.append(f'過去の参考成績 {REFERENCE}: {e}')
        notes = list(run.warnings) + list(run.errors)
        for d in days:
            for k in SYSTEMS:
                missing = [str(r['race_no']) + 'R' for r in d['rows'] if not r[k + '_box']]
                if missing: notes.append(f"{jp(d['date'])} {NAMES[k]}のBOXなし: {', '.join(missing)}")
            pending = [str(r['race_no']) + 'R' for r in d['rows'] if r['status'] != '確定']
            if pending: notes.append(f"{jp(d['date'])} 未確定: {', '.join(pending)}")
            unknown = [r['race_id'] for r in d['rows'] if r['layer'] not in LAYERS[1:]]
            if unknown: notes.append(f"{jp(d['date'])} 層不明（全体のみ集計）: {', '.join(unknown)}")
        if a.dry_run: notes.insert(0, '試験実行。影の保存がない過去日は、その日の旧本番BOXを影の代用として計算。')
        files = {
            'races.csv': csvtext(race_cols(), clean(days[-1]['rows'])),
            'daily_summary.csv': csvtext(SUMCOLS, daily),
            'cumulative_summary.csv': csvtext(SUMCOLS, cum),
            'daily_history.csv': csvtext(SUMCOLS, history),
            'cumulative_races.csv': csvtext(race_cols(), clean(allrows)),
            'age4_cumulative.csv': csvtext(AGE4COLS, age4),
            'comparison.md': markdown(D, start, days, daily, cum, history, notes, age4, reference),
        }
        daydir = out / f'daily_{dn}'
        refuse_symlink(daydir)
        prev = latest_local(daydir)
        if prev and same(prev, files):
            dest, status = prev, 'unchanged'
        else:
            dest = daydir / ('run_' + now().strftime('%Y%m%d_%H%M%S_%f'))
            manifest = {'date': D, 'start': start, 'created_at': now().isoformat(timespec='seconds'),
                        'dry_run': bool(a.dry_run), 'root': str(root), 'inputs_sha256': run.inputs,
                        'warnings': run.warnings, 'errors': run.errors}
            write_bundle(dest, {**files, 'manifest.json': json.dumps(manifest, ensure_ascii=False, indent=1) + '\n'})
            status = 'created'

        shared = []
        if not a.no_share:
            # 過去日の未確定分が後から確定した場合も、再建側の共有に新版として追加する。
            for d in days:
                try:
                    sf = share_files(d, days, start)
                    existing = (share / ('daily_' + d['date'].replace('-', ''))).exists()
                    # 開始後の過去日で、まだ共有していない日も補う。
                    if d['date'] == D or existing or any(r['rebuild_box'] for r in d['rows']) or any(d['official'].values()):
                        shared.append(share_write(share, d, sf))
                except Exception as e:
                    run.errors.append(f"共有 {d['date']}: {e}")
        result = {'status': 'three_way_error' if run.errors else 'three_way_' + status, 'date': D,
                  'dir': str(dest), 'shared': [x for x in shared if x['date'] == D or x['status'] in ('created', 'revision_created')],
                  'errors': run.errors, 'warnings': len(run.warnings)}
        print(json.dumps(result, ensure_ascii=False))
        return 10 if run.errors else 0
    finally:
        os.close(fd)

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({'status': 'three_way_failed', 'error': str(exc)}, ensure_ascii=False))
        sys.exit(10)
