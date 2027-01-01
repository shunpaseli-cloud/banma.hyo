#!/usr/bin/env python3
"""開催日の夜の答え合わせ: 保存済みの本番予想・B1シャドー・4頭目シャドー・並行ベース再建BOXを、
NAR公式の確定着順・三連単払戻と突き合わせて、的中・回収・0頭絡みを記録する（保存済み予想は読むだけ）。
usage: settle.py --date YYYY-MM-DD [--root shadow_records] [--results official_results.json]
出力: <root>/settle/<YYYYMMDD>/settle_<HHMMSS>.json と summary_<HHMMSS>.md（毎回新規）、
      <root>/settle/ledger.csv（(date, system, race_id) が無い確定レースだけ追記。既存行は変えない）"""
import sys, os, csv, json, argparse, subprocess, pathlib
from datetime import datetime, timezone, timedelta
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo')
REBUILD = pathlib.Path('/home/workdir/banma-v2-rebuild/share_for_lambda')   # 読むだけ
FETCH = os.environ.get('BANMA_FETCH_RESULTS', '/workspace/banma_scripts/fetch_banei_results.py')
LAYERS = ['≤3歳', '≥4歳平場', '重賞']

def rcsv(p):
    with open(p, encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def boxset(s): return frozenset(int(x) for x in str(s).split('-') if x.strip())

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--root', default=str(ROOT / 'shadow_records')); ap.add_argument('--results')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', ''); root = pathlib.Path(a.root)
    ts = datetime.now(JST); out_dir = root / 'settle' / DN; out_dir.mkdir(parents=True, exist_ok=True)
    stamp = ts.strftime('%H%M%S')
    if a.results: res = json.load(open(a.results)); src = a.results
    else:
        rp = out_dir / f'official_results_{stamp}.json'
        p = subprocess.run([sys.executable, FETCH, D, str(rp)], capture_output=True, text=True)
        if p.returncode != 0 or not rp.exists():
            print(json.dumps({'status': 'results_fetch_failed', 'date': D, 'stderr': p.stderr[-500:]}, ensure_ascii=False)); return 10
        res = json.load(open(rp)); src = str(rp)
    official = {}
    for r in res.get('races', []):
        rid = f"{DN}-R{int(r['race_no']):02d}"
        if r.get('status') != '確定' or not r.get('三連単'): official[rid] = None; continue
        pays = [(frozenset(int(x) for x in p['組合せ'].split('-')), int(p['払戻円'])) for p in r['三連単']]
        top3 = frozenset(int(h['馬番']) for h in (r.get('top3') or []))
        official[rid] = {'pays': pays, 'top3': top3 | frozenset().union(*[c for c, _ in pays]), 'deadheat': len(pays) > 1}
    def judge(rid, box):
        o = official.get(rid)
        if o is None: return None
        hp = [y for c, y in o['pays'] if c == box]
        hit = int(bool(hp)); k = len(box & o['top3'])
        return {'hit': hit, 'pay': sum(hp), 'zero': int(not hit and not o['deadheat'] and k == 0), 'n_in_top3': k}
    def judge4(rid, box4):
        o = official.get(rid)
        if o is None: return None
        hp = [y for c, y in o['pays'] if c <= box4]
        return {'hit4': int(bool(hp)), 'pay4': sum(hp)}
    systems, rows, skipped, pending = {}, [], [], set()
    prod_p = root / 'prod' / DN / 'races.csv'
    layer_of = {}
    if prod_p.exists():
        P = rcsv(prod_p); layer_of = {r['race_id']: r['layer'] for r in P}
        systems['prod_H_prev_all3'] = [(r['race_id'], r['layer'], boxset(r['box'])) for r in P]
        # 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」: 本番は差し替え後のBOX（graded_p4_boxes.csv の box）で精算し、
        # 差し替え前の本番は prod_orig として別に精算する。差し替え記録が無い日（変更前の保存）は本番＝差し替え前。
        systems['prod_orig'] = [(r['race_id'], r['layer'], boxset(r['box'])) for r in P]
        gp = root / 'prod' / DN / 'graded_p4_boxes.csv'
        if gp.exists():
            G = {r['race_id']: r for r in rcsv(gp)}
            systems['prod_H_prev_all3'] = [(r['race_id'], r['layer'], boxset(G[r['race_id']]['box']) if r['race_id'] in G and G[r['race_id']].get('box') else boxset(r['box'])) for r in P]
        else: skipped.append('重賞P4差し替え: graded_p4_boxes.csv なし（本番は差し替え前のBOXで精算）')
        # 2027年1月1日 19:37 ユーザー承認「本番に反映して」: 雨帯合議を入れた日は、本番＝consensus_rain_boxes.csv の box、
        # 影 shadow_current_prod＝同ファイルの cur_box（今のやり方: 本番アプリ＋重賞P4差し替え＋固定馬ガード）で精算する。
        cp = root / 'prod' / DN / 'consensus_rain_boxes.csv'
        if cp.exists():
            CR = {r['race_id']: r for r in rcsv(cp)}
            systems['shadow_current_prod'] = [(rid, lay, boxset(CR[rid]['cur_box']) if rid in CR else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            systems['prod_H_prev_all3'] = [(rid, lay, boxset(CR[rid]['box']) if rid in CR else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
        # 2027年1月1日 21:10 追加: 静的H土台の両案（B・C）を影として精算。enabled=true の日は box 列が本番の最終BOX（=prod_H_prev_all3）。
        hp = root / 'prod' / DN / 'h_static_boxes.csv'
        if hp.exists():
            HS = {r['race_id']: r for r in rcsv(hp)}
            for v in ('B', 'C'):
                systems[f'shadow_h_static_{v}'] = [(rid, lay, boxset(HS[rid][f'box_{v}']) if rid in HS and HS[rid].get(f'box_{v}') else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            if any(r.get('box_source', '').startswith('h_static_') for r in HS.values()):
                systems['shadow_pre_h_static'] = [(rid, lay, bx) for rid, lay, bx in systems['prod_H_prev_all3']]
                systems['prod_H_prev_all3'] = [(rid, lay, boxset(HS[rid]['box']) if rid in HS and HS[rid].get('box') else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
        # 2027年1月1日 22:10 追加: 公開版を静的H（B/C）に差し替えた日は、公開したBOX（ops/prod/h_static_published/<YYYYMMDD>.json）を本番として精算し、
        # 差し替え前の本番を shadow_pre_h_static として残す（朝の生成時点では enabled=false だった日でも公開どおりに精算するため）。
        pub = pathlib.Path(os.environ.get('BANMA_H_STATIC_PUBLISHED_DIR', str(ROOT / 'ops/prod/h_static_published'))) / f'{DN}.json'
        if pub.exists():
            PB = json.load(open(pub))['boxes']
            if 'shadow_pre_h_static' not in systems: systems['shadow_pre_h_static'] = [(rid, lay, bx) for rid, lay, bx in systems['prod_H_prev_all3']]
            systems['prod_H_prev_all3'] = [(rid, lay, boxset(PB[rid]) if PB.get(rid) else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
        # 2027年1月1日 21:40 追加: 影(a) ≥4歳平場 H2M＋専用特徴量の減点のみ（記録だけ）。≥4歳平場のレースだけ差し替え、他の層は本番のまま。
        # shadow_age4flat_static_h＝静的H（ラムダ2）のBOXそのもの、_exp＝拡大型、_roll＝移動窓。比べるのは ≥4歳平場 の行。
        ap4 = root / 'shadow_age4flat_h2m_minus' / DN / 'boxes.csv'
        if ap4.exists():
            A4 = {r['race_id']: r for r in rcsv(ap4)}
            for nm, col in (('shadow_age4flat_static_h', 'static_h_box'), ('shadow_age4flat_h2m_minus_exp', 'box_exp'), ('shadow_age4flat_h2m_minus_roll', 'box_roll')):
                systems[nm] = [(rid, lay, boxset(A4[rid][col]) if rid in A4 and A4[rid].get(col) else bx) for rid, lay, bx in systems['prod_H_prev_all3']]
        else: skipped.append('影(a) ≥4歳平場H2M減点: 保存なし')
    else: skipped.append('prod: 保存なし')
    b1p = root / 'b1' / DN / 'races.csv'
    if b1p.exists(): systems['shadow_B1'] = [(r['race_id'], r['layer'], boxset(r['b1_box'])) for r in rcsv(b1p)]
    else: skipped.append('B1: 保存なし')
    rb = REBUILD / f'daily_{DN}' / 'box.csv'
    if rb.exists():
        R = rcsv(rb)
        for col in ('box_P4_layer_rule', 'box_NP_P2_gate'):
            if R and col in R[0]: systems[f'rebuild_{col[4:]}'] = [(r['rid'], r.get('layer') or layer_of.get(r['rid'], '?'), boxset(r[col])) for r in R if r.get(col)]
            else: skipped.append(f'rebuild {col}: 列なし')
    else: skipped.append(f'並行ベース再建: {rb} なし（スキップ）')
    for name, items in systems.items():
        for rid, lay, box in items:
            j = judge(rid, box)
            if j is None: pending.add(rid); continue
            rows.append({'date': D, 'system': name, 'race_id': rid, 'layer': lay, 'box': '-'.join(map(str, sorted(box))), 'stake_yen': 600, **j})
    add4 = []
    a4p = root / 'add4_heavy_graded' / DN / 'races.csv'
    if a4p.exists():
        for r in rcsv(a4p):
            j3 = judge(r['race_id'], boxset(r['prod_box'])); j4 = judge4(r['race_id'], boxset(r['box4']))
            if j3 is None: pending.add(r['race_id']); continue
            add4.append({'date': D, 'race_id': r['race_id'], 'layer': r['layer'], 'trigger': r['trigger'], 'prod_box': r['prod_box'], 'box4': r['box4'],
                         'hit3': j3['hit'], 'pay3': j3['pay'], 'hit4': j4['hit4'], 'pay4': j4['pay4'], 'extra_stake_yen': 1800, 'extra_return_yen': j4['pay4'] - j3['pay']})
    else: skipped.append('4頭目シャドー: 保存なし')
    def agg(rs):
        n = len(rs); h = sum(r['hit'] for r in rs); st = 600 * n; pay = sum(r['pay'] for r in rs)
        return {'races': n, 'hits': h, 'hit_rate_pct': round(100 * h / n, 2) if n else None, 'stake_yen': st, 'return_yen': pay,
                'roi_pct': round(100 * pay / st, 2) if st else None, 'zero': sum(r['zero'] for r in rs)}
    summary = {}
    for name in systems:
        rs = [r for r in rows if r['system'] == name]
        summary[name] = {'total': agg(rs), **{L: agg([r for r in rs if r['layer'] == L]) for L in LAYERS}}
    a4 = {'races': len(add4), 'hits3': sum(r['hit3'] for r in add4), 'hits4': sum(r['hit4'] for r in add4),
          'extra_stake_yen': 1800 * len(add4), 'extra_return_yen': sum(r['extra_return_yen'] for r in add4)}
    a4['extra_return_per_extra_stake_pct'] = round(100 * a4['extra_return_yen'] / a4['extra_stake_yen'], 2) if add4 else None
    doc = {'date': D, 'settled_at': ts.isoformat(timespec='seconds'), 'results_source': src, 'pending_races': sorted(pending), 'skipped': skipped,
           'summary': summary, 'add4_heavy_graded': {'summary': a4, 'races': add4}, 'races': rows}
    (out_dir / f'settle_{stamp}.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    md = [f'# 答え合わせ {int(DN[4:6])}月{int(DN[6:])}日（{ts.strftime("%H:%M")} JST 集計）', '', '参考回収率は1R600円（三連単3頭BOX6点）。未確定レースは集計外。', '']
    md += ['| 系列 | 層 | R | 的中 | 的中率 | 回収率 | 0頭絡み |', '|---|---|---:|---:|---:|---:|---:|']
    for name, s in summary.items():
        for L in ['total'] + LAYERS:
            x = s[L]
            if x['races']: md.append(f"| {name} | {'全体' if L == 'total' else L} | {x['races']} | {x['hits']} | {x['hit_rate_pct']}% | {x['roi_pct']}% | {x['zero']} |")
    md += ['', f"4頭目シャドー（重≥3.0%・重賞）: {a4['races']}R、3頭的中{a4['hits3']}・4頭的中{a4['hits4']}、追加投資{a4['extra_stake_yen']}円に対し追加払戻{a4['extra_return_yen']}円"
           + (f"（追加投資あたり {a4['extra_return_per_extra_stake_pct']}%）" if add4 else ''), '']
    if skipped: md += ['スキップ: ' + ' / '.join(skipped), '']
    if pending: md += ['未確定: ' + ', '.join(sorted(pending)), '']
    (out_dir / f'summary_{stamp}.md').write_text('\n'.join(md))
    led = root / 'settle' / 'ledger.csv'; keys = set()
    if led.exists(): keys = {(r['date'], r['system'], r['race_id']) for r in rcsv(led)}
    new = [r for r in rows if (r['date'], r['system'], r['race_id']) not in keys]
    new += [{'date': r['date'], 'system': 'shadow_add4_heavy_graded', 'race_id': r['race_id'], 'layer': r['layer'], 'box': r['box4'], 'stake_yen': 2400,
             'hit': r['hit4'], 'pay': r['pay4'], 'zero': '', 'n_in_top3': ''} for r in add4 if (r['date'], 'shadow_add4_heavy_graded', r['race_id']) not in keys]
    if new:
        cols = ['date', 'system', 'race_id', 'layer', 'box', 'stake_yen', 'hit', 'pay', 'zero', 'n_in_top3']
        exists = led.exists()
        with open(led, 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
            if not exists: w.writeheader()
            w.writerows(new)
    print(json.dumps({'status': 'settled', 'date': D, 'dir': str(out_dir), 'pending': len(pending), 'skipped': skipped, 'ledger_appended': len(new),
                      'summary': {k: v['total'] for k, v in summary.items()}, 'add4': a4}, ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
