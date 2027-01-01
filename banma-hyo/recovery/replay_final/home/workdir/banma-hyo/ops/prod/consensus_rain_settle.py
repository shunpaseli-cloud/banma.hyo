#!/usr/bin/env python3
"""夜の精算（雨帯合議の本番と影 shadow_current_prod）とロールバック判定。
settle.py の後に run_shadow_settle.sh から呼ぶ。保存済みの prod/<YYYYMMDD>/consensus_rain_boxes.csv（box=本番の最終BOX、cur_box=今のやり方）を
NAR公式の三連単払戻と突き合わせ、shadow_records/settle/consensus_rain_ledger.csv に (date, system, race_id) が無い確定レースだけ追記する。
system: prod_consensus_rain（本番・新）/ shadow_current_prod（影・今の本番のやり方）。
ロールバック: 設定 start_date からの累積で、範囲（全体・≤3歳・≥4歳平場）ごとにBOXが替わったレースが min_changed_races（10）以上たまっていて、
本番（新）の的中数 < 影 かつ 回収率 < 影 なら、全体は enabled=false、層は disabled_layers に追加する（翌朝の保存から今のやり方に戻る）。
設定の書き換え前の版は ops/runs/consensus_rain/config_history/ に残し、判定は毎回 ops/runs/consensus_rain/rollback_checks.jsonl に追記する。
usage: consensus_rain_settle.py --date YYYY-MM-DD [--root shadow_records] [--results FILE] [--config FILE] [--no-rollback-write]
"""
import sys, os, csv, json, glob, argparse, subprocess, pathlib, shutil
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo'); OPS = ROOT / 'ops'
FETCH = os.environ.get('BANMA_FETCH_RESULTS', '/workspace/banma_scripts/fetch_banei_results.py')
CONFIG = pathlib.Path(os.environ.get('BANMA_CONSENSUS_CONFIG', str(OPS / 'prod' / 'consensus_rain_prod.json')))
SYS_NEW, SYS_OLD = 'prod_consensus_rain', 'shadow_current_prod'
COLS = ['date', 'system', 'race_id', 'layer', 'box', 'changed', 'stake_yen', 'hit', 'pay', 'zero', 'n_in_top3', 'settled_at']
RUNS = pathlib.Path(os.environ.get('BANMA_CONSENSUS_RUNS', str(OPS / 'runs' / 'consensus_rain')))
def now(): return datetime.now(JST)
def rcsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def boxset(s): return frozenset(int(x) for x in str(s).split('-') if x.strip())

def load_official(D, root, results):
    DN = D.replace('-', '')
    if results: src = results
    else:
        c = sorted(glob.glob(str(root / 'settle' / DN / 'official_results_*.json')))
        if c: src = c[-1]
        else:
            d = root / 'settle' / DN; d.mkdir(parents=True, exist_ok=True)
            src = str(d / f'official_results_{now().strftime("%H%M%S")}_consensus.json')
            p = subprocess.run([sys.executable, FETCH, D, src], capture_output=True, text=True)
            if p.returncode != 0: return None, src
    res = json.load(open(src)); off = {}
    for r in res.get('races', []):
        rid = f"{DN}-R{int(r['race_no']):02d}"
        if r.get('status') != '確定' or not r.get('三連単'): off[rid] = None; continue
        pays = [(frozenset(int(x) for x in p['組合せ'].split('-')), int(p['払戻円'])) for p in r['三連単']]
        top3 = frozenset(int(h['馬番']) for h in (r.get('top3') or []))
        off[rid] = {'pays': pays, 'top3': top3 | frozenset().union(*[c for c, _ in pays]), 'deadheat': len(pays) > 1}
    return off, src

def judge(o, box):
    hp = [y for c, y in o['pays'] if c == box]; hit = int(bool(hp)); k = len(box & o['top3'])
    return {'hit': hit, 'pay': sum(hp), 'zero': int(not hit and not o['deadheat'] and k == 0), 'n_in_top3': k}

def agg(rows):
    n = len(rows); h = sum(int(r['hit']) for r in rows); p = sum(int(r['pay']) for r in rows)
    return {'races': n, 'hits': h, 'pay': p, 'roi_pct': round(p / (600 * n) * 100, 2) if n else None}

def check_rollback(cfg, led):
    start = cfg['start_date']; minc = int(cfg['rollback']['min_changed_races'])
    L = [r for r in led if r['date'] >= start]
    new = {(r['date'], r['race_id']): r for r in L if r['system'] == SYS_NEW}
    old = {(r['date'], r['race_id']): r for r in L if r['system'] == SYS_OLD}
    keys = sorted(set(new) & set(old))
    out = {}
    for scope in ['全体', '≤3歳', '≥4歳平場']:
        ks = [k for k in keys if scope == '全体' or new[k]['layer'] == scope]
        a, b = agg([new[k] for k in ks]), agg([old[k] for k in ks])
        changed = sum(int(new[k]['changed']) for k in ks)
        ready = changed >= minc
        trig = bool(ready and a['races'] and a['hits'] < b['hits'] and a['roi_pct'] < b['roi_pct'])
        out[scope] = {'races': a['races'], 'changed_races': changed, 'ready': ready, 'new': a, 'shadow': b, 'trigger': trig}
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--root', default=str(ROOT / 'shadow_records'))
    ap.add_argument('--results'); ap.add_argument('--config'); ap.add_argument('--no-rollback-write', action='store_true')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', ''); root = pathlib.Path(a.root)
    cfg_p = pathlib.Path(a.config) if a.config else CONFIG
    cp = root / 'prod' / DN / 'consensus_rain_boxes.csv'
    if not cp.exists():
        print(json.dumps({'status': 'no_consensus_record', 'date': D, 'expected': str(cp)}, ensure_ascii=False)); return 0
    off, src = load_official(D, root, a.results)
    if off is None:
        print(json.dumps({'status': 'results_fetch_failed', 'date': D}, ensure_ascii=False)); return 10
    C = rcsv(cp); stamp = now().isoformat(timespec='seconds')
    led_p = root / 'settle' / 'consensus_rain_ledger.csv'; led_p.parent.mkdir(parents=True, exist_ok=True)
    led = rcsv(led_p) if led_p.exists() else []
    have = {(r['date'], r['system'], r['race_id']) for r in led}
    new_rows, pending = [], []
    for r in C:
        o = off.get(r['race_id'])
        if o is None: pending.append(r['race_id']); continue
        for sysname, col in [(SYS_NEW, 'box'), (SYS_OLD, 'cur_box')]:
            if (D, sysname, r['race_id']) in have: continue
            j = judge(o, boxset(r[col]))
            new_rows.append({'date': D, 'system': sysname, 'race_id': r['race_id'], 'layer': r['layer'], 'box': r[col],
                             'changed': r['changed'], 'stake_yen': 600, **j, 'settled_at': stamp})
    if new_rows:
        ex = led_p.exists()
        with open(led_p, 'a', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            if not ex: w.writeheader()
            w.writerows(new_rows)
    led = rcsv(led_p) if led_p.exists() else []
    day = {s: agg([r for r in led if r['date'] == D and r['system'] == s]) for s in (SYS_NEW, SYS_OLD)}
    cfg = json.loads(cfg_p.read_text(encoding='utf-8'))
    chk = check_rollback(cfg, led)
    actions = []
    if not a.no_rollback_write:
        changed_cfg = False
        if chk['全体']['trigger'] and cfg.get('enabled'):
            cfg['enabled'] = False; changed_cfg = True; actions.append('全体を停止（enabled=false）')
        for L in ['≤3歳', '≥4歳平場']:
            if chk[L]['trigger'] and L not in cfg.get('disabled_layers', []):
                cfg.setdefault('disabled_layers', []).append(L); changed_cfg = True; actions.append(f'{L} を停止')
        if changed_cfg:
            hd = RUNS / 'config_history'; hd.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cfg_p, hd / f'consensus_rain_prod_before_{now().strftime("%Y%m%d_%H%M%S")}.json')
            cfg.setdefault('history', []).append({'at': stamp, 'event': 'rollback', 'actions': actions, 'settled_date': D, 'check': chk})
            tmp = cfg_p.with_suffix('.json.tmp'); tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + '\n', encoding='utf-8'); os.replace(tmp, cfg_p)
    rd = RUNS; rd.mkdir(parents=True, exist_ok=True)
    with open(rd / 'rollback_checks.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps({'at': stamp, 'date': D, 'results': src, 'check': chk, 'actions': actions, 'write': not a.no_rollback_write}, ensure_ascii=False) + '\n')
    od = root / 'settle' / DN; od.mkdir(parents=True, exist_ok=True)
    md = [f'# 雨帯合議 精算 {D}', '', f'公式結果: {src}', '', '| 範囲 | 本番(新) 的中/回収率 | 影(今のやり方) 的中/回収率 | BOX変更R | 判定可 | 戻す |', '|---|---|---|---:|---|---|']
    for s, x in chk.items():
        md.append(f"| 累積{s} | {x['new']['hits']} / {x['new']['roi_pct']}% | {x['shadow']['hits']} / {x['shadow']['roi_pct']}% | {x['changed_races']} | {'はい' if x['ready'] else '10R未満'} | {'はい' if x['trigger'] else 'いいえ'} |")
    md += ['', f"当日: 本番(新) {day[SYS_NEW]} / 影 {day[SYS_OLD]}", f"未確定: {', '.join(pending) or 'なし'}", f"ロールバック: {', '.join(actions) or 'なし'}"]
    (od / f'consensus_rain_{now().strftime("%H%M%S")}.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'settled', 'date': D, 'appended': len(new_rows), 'pending': len(pending), 'day': day,
                      'cumulative': {k: {'changed': v['changed_races'], 'new': [v['new']['hits'], v['new']['roi_pct']], 'shadow': [v['shadow']['hits'], v['shadow']['roi_pct']], 'trigger': v['trigger']} for k, v in chk.items()},
                      'rollback_actions': actions}, ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
