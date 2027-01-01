#!/usr/bin/env python3
"""ばん馬表 夜の精算（復旧版 2027-01-01 再実装。元の settle.py / consensus_rain_settle.py / three_way_settle.py は消失）。

1) NAR の公式結果（RaceMarkTable 各R）と払戻（RefundMoneyList）を取得（raw は保存して再利用、上書きしない）
2) 各系統の3頭BOX（三連単6点・600円）を精算。系統:
   prod_published   : 公開保存版の BOX（tickets[0]）
   prod_app         : 差し替え前の本番アプリ BOX（保存行の box_pipeline / consensus_rain / graded_replacement から復元）
   shadow_current_prod : --current-prod-snapshot を渡したときの、その版の BOX（確定形など新方式のロールバック判定の相手）
   その他           : shadow_records/boxes/<YYYYMMDD>/*.csv と --boxes label=path（race_id と box / final_box / umaban1..3）
3) 比較表（系統×層）、ロールバック判定（start_date 以降の累積で BOX が変わったレース10R以上、本番が相手に的中数・回収率の両方で下回れば rollback=true）
4) 再建側へ結果と払戻だけを返す（本番予想・スコアは渡さない）: /workspace/banma-v2-rebuild/share_from_lambda/daily_<YYYYMMDD>/results.csv
   --dry-run では書き込み先をすべて --out の下にする。
使い方: settle.py --date 2026-12-28 [--snapshot JSON] [--current-prod-snapshot JSON] [--boxes label=csv ...] [--raw-dir DIR] --out DIR [--dry-run]
"""
import argparse, csv, json, pathlib, sys, time, urllib.request, importlib.util, glob
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
OPS = pathlib.Path(__file__).resolve().parents[1]
ROOT = OPS.parent
spec = importlib.util.spec_from_file_location('ref', OPS / 'lib' / 'nar_results_ref.py'); ref = importlib.util.module_from_spec(spec); spec.loader.exec_module(ref)
MARK = 'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceMarkTable?k_raceDate={q}&k_babaCode=3&k_raceNo={r}'
REFUND = 'https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RefundMoneyList?k_raceDate={q}&k_babaCode=3'
UA = {'User-Agent': 'Mozilla/5.0 banma-hyo'}
ROLLBACK = {'start_date': '2027-01-02', 'min_changed_races': 10}

def latest(path):
    c = sorted(path.parent.glob(path.stem + '.*' + path.suffix)) if path.parent.exists() else []
    c = [x for x in c if x.name != path.name]
    return c[-1] if c else path

def fetch(url, path, delay, force=False):
    """raw は上書きしない。再取得は <name>.<時刻>.html に別名保存し、最新を使う。"""
    cur = latest(path)
    if cur.exists() and cur.stat().st_size > 1000 and not force: return 'cached', cur
    time.sleep(delay)
    b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()
    dst = path if not path.exists() else path.with_name(f"{path.stem}.{datetime.now(JST).strftime('%Y%m%dT%H%M%S')}{path.suffix}")
    dst.write_bytes(b); return 'fetched', dst

def load_results(date, raw, delay, no_refetch=False):
    raw.mkdir(parents=True, exist_ok=True); q = date.replace('-', '%2f'); st = {}
    st['refund'], rp = fetch(REFUND.format(q=q), raw / f'refund_{date}.html', delay)
    refund = ref.parse_refund(rp)
    if len([k for k, v in refund.items() if v.get('trifecta')]) < 12 and not no_refetch:
        st['refund'], rp = fetch(REFUND.format(q=q), raw / f'refund_{date}.html', delay, force=True); refund = ref.parse_refund(rp)
    res = {}
    for rno in range(1, 13):
        p = raw / f'{date}_r{rno:02d}.html'
        try:
            st[rno], p2 = fetch(MARK.format(q=q, r=rno), p, delay)
            m = ref.try_parse(ref.parse_mark, p2)
            if (not m or len([f for f in m['finishes'] if f.get('finish') in (1, 2, 3)]) < 3 or not m['payouts']['trifecta']) and not no_refetch:
                st[rno], p2 = fetch(MARK.format(q=q, r=rno), p, delay, force=True); m = ref.try_parse(ref.parse_mark, p2)
        except Exception as e: st[rno] = f'error {e}'; continue
        if not m: continue
        rid = f"{date.replace('-', '')}-R{rno:02d}"
        top = sorted([f for f in m['finishes'] if f.get('finish') in (1, 2, 3)], key=lambda f: f['finish'])
        rf = refund.get(rno) or {}
        tri = rf.get('trifecta') or (m['payouts']['trifecta'][0] if m['payouts']['trifecta'] else None)
        trio = rf.get('trio') or (m['payouts']['trio'][0] if m['payouts']['trio'] else None)
        issues = []
        if rf.get('trifecta') and m['payouts']['trifecta'] and not any(ref.same_payout(x, rf['trifecta']) for x in m['payouts']['trifecta']): issues.append('三連単 払戻ページと成績ページが不一致')
        res[rid] = {'race_id': rid, 'race_no': rno, 'top3': [f['umaban'] for f in top], 'moisture': m.get('moisture'),
                    'trifecta': m['payouts']['trifecta'], 'trio': m['payouts']['trio'], 'issues': issues,
                    'status': 'final' if len(top) >= 3 and tri else 'pending'}
    return res, st

def um(h): return int(h['horse_id'].rsplit('-', 1)[1])
def prod_app_box(r):
    sm = r['selection_meta']; bp = sm.get('box_pipeline') or {}; gr = sm.get('graded_replacement') or {}; cr = sm.get('consensus_rain') or {}
    if bp.get('base') == '本番アプリ' and bp.get('base_box'): return [int(x) for x in bp['base_box'].split('-')]
    if gr.get('applied') and gr.get('prod_orig_top3'): return list(gr['prod_orig_top3'])
    if cr.get('prod_app_box_order'): return list(cr['prod_app_box_order'])
    return [t['umaban'] for t in sm['top3']]

def layer_of(r):
    n = r.get('race_name') or ''
    if '重賞' in n: return '重賞'
    ages = [h.get('features', {}).get('age') for h in r.get('predictions', [])]
    return 'unknown'

def read_box_csv(path, date):
    path, _, col = str(path).partition('#'); out = {}
    for r in csv.DictReader(open(path, encoding='utf-8-sig')):
        rid = r.get('race_id') or r.get('rid')
        if not rid or not rid.startswith(date.replace('-', '')): continue
        if all(k in r for k in ('umaban1', 'umaban2', 'umaban3')): b = [int(r['umaban1']), int(r['umaban2']), int(r['umaban3'])]
        else: b = [int(x) for x in (r.get(col) if col else (r.get('final_box') or r.get('box'))).split('-')]
        out[rid] = {'box': b, 'layer': r.get('layer') or r.get('層')}
    return out

def settle_box(box, res):
    if res is None or res['status'] != 'final': return None
    hit = set(box) == set(res['top3'])
    pay = 0
    if hit:
        for p in res['trifecta']:
            if list(p['combo']) == res['top3'] or set(p['combo']) == set(box): pay += p['yen']
    return {'hit': hit, 'stake': 600, 'return': pay}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--snapshot'); ap.add_argument('--current-prod-snapshot')
    ap.add_argument('--boxes', action='append', default=[]); ap.add_argument('--raw-dir'); ap.add_argument('--out', required=True)
    ap.add_argument('--delay', type=float, default=1.5); ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--races-json', help='層の判定用の出走表（app形式、layer付き）'); ap.add_argument('--no-refetch', action='store_true')
    ap.add_argument('--rollback-start', default=ROLLBACK['start_date'], help='試験用。既定 2027-01-02')
    a = ap.parse_args(); date = a.date; d8 = date.replace('-', ''); layers_pre = {}
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    raw = pathlib.Path(a.raw_dir) if a.raw_dir else ROOT / 'shadow_records' / 'results_raw' / d8
    res, st = load_results(date, raw, a.delay, a.no_refetch)
    if a.races_json:
        for r in json.loads(pathlib.Path(a.races_json).read_text()):
            ages = [e.get('age') for e in r['entries']]
            L = r.get('layer'); nm = r.get('name') or ''
            layers_pre[r['race_id']] = '重賞' if (L == 'O_graded' and 'ばんえい記念まであと' not in nm) else ('≤3歳' if any(x is not None and x <= 3 for x in ages) else '≥4歳平場')
    systems, layers = {}, dict(layers_pre)
    if a.snapshot:
        s = json.loads(pathlib.Path(a.snapshot).read_text())
        rows = [r for r in s['races'] if r['race_date'] == date and r.get('snapshot_timing') == 'prestart' and r.get('tickets')]
        if rows:
            systems['prod_published'] = {r['race_id']: list(r['tickets'][0]) for r in rows}
            systems['prod_app'] = {r['race_id']: prod_app_box(r) for r in rows}
            for r in rows: layers[r['race_id']] = layers.get(r['race_id']) or (r['selection_meta'].get('box_pipeline') or {}).get('layer') or (r['selection_meta'].get('consensus_rain') or {}).get('layer') or layer_of(r)
    if a.current_prod_snapshot:
        s = json.loads(pathlib.Path(a.current_prod_snapshot).read_text())
        systems['shadow_current_prod'] = {r['race_id']: list(r['tickets'][0]) for r in s['races'] if r['race_date'] == date and r.get('tickets')}
    for p in sorted(glob.glob(str(ROOT / 'shadow_records' / 'boxes' / d8 / '*.csv'))):
        systems.setdefault(pathlib.Path(p).stem, {k: v['box'] for k, v in read_box_csv(p, date).items()})
    for spec_ in a.boxes:
        label, _, p = spec_.partition('=')
        bx = read_box_csv(p, date); systems[label] = {k: v['box'] for k, v in bx.items()}
        for k, v in bx.items():
            if v['layer'] and layers.get(k) in (None, 'unknown'): layers[k] = v['layer']
    rows_out = []
    for sysname, boxes in systems.items():
        for rid, box in sorted(boxes.items()):
            r = res.get(rid); s_ = settle_box(box, r)
            rows_out.append({'date': date, 'race_id': rid, 'system': sysname, 'layer': layers.get(rid, ''), 'box': '-'.join(map(str, box)),
                             'result_top3': '-'.join(map(str, r['top3'])) if r else '', 'status': r['status'] if r else 'missing',
                             'hit': '' if s_ is None else int(s_['hit']), 'stake': '' if s_ is None else 600, 'return': '' if s_ is None else s_['return']})
    with open(out / f'settle_{d8}.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['date', 'race_id', 'system', 'layer', 'box', 'result_top3', 'status', 'hit', 'stake', 'return']); w.writeheader(); w.writerows(rows_out)
    # 比較表
    def agg(rows):
        e = [r for r in rows if r['hit'] != '']; st_ = sum(r['stake'] for r in e); rt = sum(r['return'] for r in e)
        return {'races': len(e), 'hits': sum(r['hit'] for r in e), 'stake': st_, 'return': rt, 'roi_pct': round(100 * rt / st_, 1) if st_ else None}
    table = {}
    for sysname in systems:
        rs = [r for r in rows_out if r['system'] == sysname]
        table[sysname] = {'all': agg(rs), **{L: agg([r for r in rs if r['layer'] == L]) for L in sorted({r['layer'] for r in rs if r['layer']})}}
    md = [f'# 精算 {date}（系統×層、三連単3頭BOX 6点・600円）', '', '| 系統 | 層 | R | 的中 | 投資 | 払戻 | 回収率 |', '|---|---|---|---|---|---|---|']
    for sysname, t in table.items():
        for L, v in t.items(): md.append(f"| {sysname} | {L} | {v['races']} | {v['hits']} | {v['stake']} | {v['return']} | {v['roi_pct'] if v['roi_pct'] is not None else '-'}% |")
    # ロールバック判定（本番 vs shadow_current_prod）
    rb = None
    if 'prod_published' in systems and 'shadow_current_prod' in systems and date >= a.rollback_start:
        led = out / 'rollback_ledger.csv' if a.dry_run else ROOT / 'shadow_records' / 'settle' / 'rollback_ledger.csv'
        led.parent.mkdir(parents=True, exist_ok=True)
        prev = [r for r in csv.DictReader(open(led, encoding='utf-8'))] if led.exists() else []
        prev = [r for r in prev if r['date'] != date]
        P = {r['race_id']: r for r in rows_out if r['system'] == 'prod_published'}; S = {r['race_id']: r for r in rows_out if r['system'] == 'shadow_current_prod'}
        new = [{'date': date, 'race_id': k, 'changed': int(P[k]['box'] != S[k]['box']), 'prod_hit': P[k]['hit'], 'prod_ret': P[k]['return'], 'shadow_hit': S[k]['hit'], 'shadow_ret': S[k]['return']} for k in P if k in S and P[k]['hit'] != '']
        allr = prev + new
        with open(led, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['date', 'race_id', 'changed', 'prod_hit', 'prod_ret', 'shadow_hit', 'shadow_ret']); w.writeheader(); w.writerows(allr)
        ch = sum(int(r['changed']) for r in allr); ph = sum(int(r['prod_hit']) for r in allr); sh = sum(int(r['shadow_hit']) for r in allr)
        pr = sum(int(r['prod_ret']) for r in allr); sr = sum(int(r['shadow_ret']) for r in allr)
        rb = {'start_date': a.rollback_start, 'races': len(allr), 'changed_races': ch, 'prod': {'hits': ph, 'return': pr}, 'shadow_current_prod': {'hits': sh, 'return': sr},
              'rollback': ch >= ROLLBACK['min_changed_races'] and ph < sh and pr < sr}
        md += ['', f"ロールバック判定: BOX変更 {ch}R（基準10R）、本番 {ph}的中・払戻{pr}円 / 影 {sh}的中・払戻{sr}円 → {'翌朝戻す' if rb['rollback'] else '継続'}"]
    # 再建へ結果だけ返す
    share = (out / 'share_from_lambda' if a.dry_run else pathlib.Path('/workspace/banma-v2-rebuild/share_from_lambda')) / f'daily_{d8}'
    share.mkdir(parents=True, exist_ok=True)
    rp = share / 'results.csv'
    if not rp.exists():
        with open(rp, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(['race_id', 'status', 'top3', 'trifecta_combo', 'trifecta_yen', 'trio_combo', 'trio_yen', 'official_moisture'])
            for rid, r in sorted(res.items()):
                t = r['trifecta'][0] if r['trifecta'] else {}; o = r['trio'][0] if r['trio'] else {}
                w.writerow([rid, r['status'], '-'.join(map(str, r['top3'])), '-'.join(map(str, t.get('combo', []))), t.get('yen', ''), '-'.join(map(str, o.get('combo', []))), o.get('yen', ''), r['moisture']])
    (out / f'three_way_{d8}.md').write_text('\n'.join(md) + '\n')
    summary = {'date': date, 'fetch': st, 'final': sum(1 for r in res.values() if r['status'] == 'final'), 'issues': {k: v['issues'] for k, v in res.items() if v['issues']},
               'systems': list(systems), 'table': table, 'rollback': rb, 'share_results': str(rp), 'dry_run': a.dry_run}
    (out / f'settle_summary_{d8}.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n')
    print('\n'.join(md))

if __name__ == '__main__':
    main()
