#!/usr/bin/env python3
"""ばん馬表 ループやり直し ハーネス（事前登録プロトコル用）。

usage:
  harness.py --dry-run                 合成データで候補評価〜区分付けまで通す（実データの成績は計算しない）
  harness.py --check-start AGREEMENT   一致率CSV（year,layer,races,box_same_rate）で開始条件を判定する
  harness.py --run-selection           本番の選択。凍結・ロック・開始条件がそろうまで拒否する
  harness.py --run-confirm             本番の確認。同上

既存ファイルは上書きしない。出力は新しいフォルダにだけ書く。
"""
import sys, os, json, csv, hashlib, argparse, pathlib, random
from datetime import datetime, timezone, timedelta

sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path('/home/workdir/banma-hyo')
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
BANDS = ['乾<1.8%', '雨1.8〜2.9%', '重≥3.0%']
PROTECTED = {
    ROOT / 'ops/work/main_ro/frontend/src/data/learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
    ROOT / 'ops/work/main_ro/frontend/src/data/learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
    ROOT / 'ops/work/main_ro/frontend/src/data/learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b',
}

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def now(): return datetime.now(JST).isoformat(timespec='seconds')

def check_protected():
    out = {}
    for p, want in PROTECTED.items():
        got = sha(p)
        out[p.name] = {'sha256': got, 'ok': got == want}
    return out

def write_new(path, text):
    with open(path, 'x', encoding='utf-8') as f:
        f.write(text)

def load_protocol():
    proto = HERE / 'protocol.md'
    cfg = json.loads((HERE / 'candidates.json').read_text(encoding='utf-8'))
    cands = cfg['candidates']
    if len(cands) > cfg['max_single_candidates']:
        raise SystemExit(f"単独候補が上限{cfg['max_single_candidates']}を超えている: {len(cands)}")
    if len(cands) + cfg['max_combinations'] > cfg['max_candidates_total']:
        raise SystemExit('候補の合計が上限を超えている')
    for c in cands:
        if len(c['grid']) > cfg['max_grid_points_per_candidate']:
            raise SystemExit(f"{c['id']}: 設定値の格子が上限を超えている")
        if '見送' in c['desc']:
            raise SystemExit(f"{c['id']}: 見送り案は入れない")
    ids = [c['id'] for c in cands]
    if len(ids) != len(set(ids)):
        raise SystemExit('候補IDが重複している')
    return proto, cfg

# ---------- 指標 ----------
def summarize(rows, key):
    """rows: dict のリスト。key は 'base' か 'cand'。"""
    n = len(rows)
    if n == 0:
        return {'races': 0, 'hits': 0, 'hit_rate': None, 'roi': None, 'roi_ex_top3': None, 'zero': 0, 'stake': 0}
    hits = sum(r[key + '_hit'] for r in rows)
    stake = sum(r[key + '_stake'] for r in rows)
    pays = sorted((r[key + '_pay'] for r in rows), reverse=True)
    pay = sum(pays)
    ex = sum(pays[3:])
    zero = sum(r[key + '_zero'] for r in rows)
    return {'races': n, 'hits': hits, 'hit_rate': round(100 * hits / n, 2),
            'roi': round(100 * pay / stake, 2) if stake else None,
            'roi_ex_top3': round(100 * ex / stake, 2) if stake else None,
            'zero': zero, 'stake': stake}

def ge(a, b):
    return a is not None and b is not None and a >= b

# ---------- 合成データ（ドライラン専用） ----------
def synthetic_rows(seed=20270101):
    rng = random.Random(seed)
    rows = []
    for year in (2020, 2021, 2022, 2023):
        for day in range(60):
            date = f"{year}-{1 + day // 6:02d}-{1 + (day % 6) * 4:02d}"
            moist = rng.choice([1.2, 1.5, 2.0, 2.4, 2.8, 3.2])
            band = BANDS[0] if moist < 1.8 else (BANDS[1] if moist < 3.0 else BANDS[2])
            for rno in range(1, 13):
                layer = rng.choices(LAYERS, weights=[56, 42, 2])[0]
                hit = 1 if rng.random() < 0.07 else 0
                pay = rng.choice([1500, 3000, 6000, 12000, 30000, 90000]) if hit else 0
                rows.append({'year': year, 'date': date, 'rid': f'{date}-R{rno:02d}', 'layer': layer, 'band': band,
                             'base_hit': hit, 'base_pay': pay, 'base_stake': 600,
                             'base_zero': 1 if rng.random() < 0.09 else 0})
    return rows

def synthetic_apply(rows, cand, split, seed):
    """候補ごとに合成の変更を加える。実データとは無関係。"""
    rng = random.Random(f"{seed}-{cand['id']}-{split}")
    out = []
    for r in rows:
        c = dict(r)
        c['cand_hit'], c['cand_pay'], c['cand_stake'], c['cand_zero'] = r['base_hit'], r['base_pay'], 600, r['base_zero']
        in_scope = cand['scope'] == 'all' or cand['scope'] == r['layer']
        if in_scope and rng.random() < 0.08:
            k = int(cand['id'][1:])
            mode = k % 4
            if mode == 1:      # 的中も回収も上がりやすい
                if not c['cand_hit'] and rng.random() < 0.25:
                    c['cand_hit'], c['cand_pay'] = 1, rng.choice([4000, 8000, 15000])
            elif mode == 2:    # 的中は増えるが安い
                if not c['cand_hit'] and rng.random() < 0.4:
                    c['cand_hit'], c['cand_pay'] = 1, 1200
            elif mode == 3:    # 当たりを高配当に入れ替える
                if c['cand_hit']:
                    c['cand_pay'] = int(c['cand_pay'] * 1.3)
                elif rng.random() < 0.1:
                    pass
            else:              # 悪化
                if c['cand_hit'] and rng.random() < 0.3:
                    c['cand_hit'], c['cand_pay'] = 0, 0
        if cand['kind'] == 'bet_addon' and r['band'] == BANDS[1] and rng.random() < 0.1:
            c['cand_stake'] = 2400
            if not c['cand_hit'] and rng.random() < 0.05:
                c['cand_hit'], c['cand_pay'] = 1, rng.choice([5000, 20000])
        out.append(c)
    return out

# ---------- 評価 ----------
def evaluate_candidate(rows, cand, cfg, apply_fn, seed):
    years = cfg['selection_years']
    votes = []
    detail = []
    pooled = {}
    for split in cfg['splits']:
        applied = apply_fn(rows, cand, split, seed)
        applied = [r for r in applied if r['year'] in years]
        pooled[split] = applied
        for y in years:
            sub = [r for r in applied if r['year'] == y]
            b, c = summarize(sub, 'base'), summarize(sub, 'cand')
            win = ge(c['hits'], b['hits']) and ge(c['roi'], b['roi'])
            votes.append({'split': split, 'year': y, 'win': win})
            detail.append({'candidate': cand['id'], 'split': split, 'year': y, 'slice': '全体',
                           'base_hits': b['hits'], 'cand_hits': c['hits'], 'base_roi': b['roi'], 'cand_roi': c['roi'],
                           'base_roi_ex_top3': b['roi_ex_top3'], 'cand_roi_ex_top3': c['roi_ex_top3'],
                           'base_zero': b['zero'], 'cand_zero': c['zero'], 'races': b['races'], 'win': int(win)})
        for y in years:
            for lay in LAYERS + BANDS:
                sub = [r for r in applied if r['year'] == y and (r['layer'] == lay or r['band'] == lay)]
                b, c = summarize(sub, 'base'), summarize(sub, 'cand')
                detail.append({'candidate': cand['id'], 'split': split, 'year': y, 'slice': lay,
                               'base_hits': b['hits'], 'cand_hits': c['hits'], 'base_roi': b['roi'], 'cand_roi': c['roi'],
                               'base_roi_ex_top3': b['roi_ex_top3'], 'cand_roi_ex_top3': c['roi_ex_top3'],
                               'base_zero': b['zero'], 'cand_zero': c['zero'], 'races': b['races'], 'win': ''})
    res = {'candidate': cand['id'], 'desc': cand['desc'], 'side': cand['side'], 'scope': cand['scope'],
           'votes_won': sum(v['win'] for v in votes), 'votes_total': len(votes)}
    pooled_ok = True; ex_ok = True; hits_all = True; roi_all = True
    for split in cfg['splits']:
        b, c = summarize(pooled[split], 'base'), summarize(pooled[split], 'cand')
        res[f'{split}_base_hits'], res[f'{split}_cand_hits'] = b['hits'], c['hits']
        res[f'{split}_base_roi'], res[f'{split}_cand_roi'] = b['roi'], c['roi']
        res[f'{split}_base_ex3'], res[f'{split}_cand_ex3'] = b['roi_ex_top3'], c['roi_ex_top3']
        pooled_ok &= ge(c['hits'], b['hits']) and ge(c['roi'], b['roi'])
        ex_ok &= ge(c['roi_ex_top3'], b['roi_ex_top3'])
        hits_all &= ge(c['hits'], b['hits'])
        roi_all &= ge(c['roi'], b['roi'])
    y23 = [v['win'] for v in votes if v['year'] == 2023]
    res['year2023_any_win'] = any(y23)
    res['year2023_both_win'] = all(y23)
    # 層の歯止め
    guard_ok = True
    g = cfg['layer_guard']
    for lay in g['layers']:
        sub = [r for r in pooled[cfg['splits'][0]] if r['layer'] == lay]
        b, c = summarize(sub, 'base'), summarize(sub, 'cand')
        if b['races'] >= g['min_races'] and c['roi'] is not None and b['roi'] is not None:
            if (b['roi'] - c['roi']) >= g['roi_drop_pt'] and c['hits'] < b['hits']:
                guard_ok = False
    res['layer_guard_ok'] = guard_ok
    res['pooled_ok'], res['ex_top3_ok'] = pooled_ok, ex_ok
    res['p_roi'] = bootstrap_p(pooled[cfg['splits'][0]], cfg['bootstrap_reps'] if seed != 'dry' else 300, cfg['bootstrap_seed'])
    res['_flags'] = {'hits_all': hits_all, 'roi_all': roi_all}
    return res, detail

def bootstrap_p(rows, reps, seed):
    days = {}
    for r in rows:
        days.setdefault(r['date'], []).append(r)
    keys = list(days)
    rng = random.Random(seed)
    le = 0
    for _ in range(reps):
        bp = bs = cp = cs = 0
        for _k in keys:
            for r in days[rng.choice(keys)]:
                bp += r['base_pay']; bs += r['base_stake']; cp += r['cand_pay']; cs += r['cand_stake']
        if (cp / cs if cs else 0) - (bp / bs if bs else 0) <= 0:
            le += 1
    return (le + 1) / (reps + 1)

def holm(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        adj[i] = running
    return adj

def classify(results, cfg, fallback_a=False):
    adj = holm([r['p_roi'] for r in results])
    for r, a in zip(results, adj):
        r['p_roi_holm'] = round(a, 4)
        need = cfg['votes_required']
        y23_ok = r['year2023_both_win'] if fallback_a else r['year2023_any_win']
        core = r['votes_won'] >= need and r['pooled_ok'] and y23_ok and r['ex_top3_ok'] and r['layer_guard_ok']
        f = r.pop('_flags')
        if core and a <= cfg['holm_alpha_roi']:
            r['class'] = '本命'
        elif core:
            r['class'] = '本命候補（統計的には未確定）'
        elif f['roi_all'] and not f['hits_all']:
            r['class'] = '回収率改善のみ'
        elif f['hits_all'] and not f['roi_all']:
            r['class'] = '的中のみ改善'
        else:
            r['class'] = '不採用'
    return results

# ---------- 開始条件 ----------
def agreement_from_csv(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    agg = {}
    for r in rows:
        for key in ('全体', r['layer']):
            a = agg.setdefault(key, [0.0, 0.0])
            a[0] += float(r['races']); a[1] += float(r['races']) * float(r['box_same_rate']) / 100
    return {k: round(100 * v[1] / v[0], 2) for k, v in agg.items() if v[0]}

def judge_start(agr, cfg):
    sc = cfg['start_conditions']
    def meets(th): return all(agr.get(k, 0) >= v for k, v in th.items())
    if meets(sc['full']):
        return 'start_full'
    if meets(sc['fallback_A']):
        return 'start_fallback_A'
    return 'do_not_start_fallback_B'

# ---------- 本番実行の門 ----------
def gate_real(stage, agr_path):
    reasons = []
    frozen = HERE / 'protocol.sha256'
    if not frozen.exists():
        reasons.append('protocol.sha256 が無い（プロトコル未凍結）')
    else:
        want = dict(line.split()[::-1] for line in frozen.read_text().splitlines() if line.strip())
        for name in ('protocol.md', 'candidates.json'):
            if want.get(name) != sha(HERE / name):
                reasons.append(f'{name} の sha256 が凍結時と違う')
    lock = HERE / ('loop_redo_select.lock' if stage == 'selection' else 'loop_redo_confirm.lock')
    if lock.exists():
        reasons.append(f'{lock.name} が既にある（1回だけ）')
    if stage == 'confirm' and not (HERE / 'frozen_selection.json').exists():
        reasons.append('frozen_selection.json が無い')
    if not agr_path:
        reasons.append('一致率ファイルが指定されていない')
    return reasons

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--check-start')
    ap.add_argument('--run-selection', action='store_true')
    ap.add_argument('--run-confirm', action='store_true')
    ap.add_argument('--agreement')
    ap.add_argument('--out')
    a = ap.parse_args()
    proto, cfg = load_protocol()
    prot = check_protected()
    if not all(v['ok'] for v in prot.values()):
        print(json.dumps({'status': 'protected_mismatch', 'protected': prot}, ensure_ascii=False)); return 3

    if a.check_start:
        agr = agreement_from_csv(a.check_start)
        print(json.dumps({'agreement': agr, 'decision': judge_start(agr, cfg), 'checked_at': now()}, ensure_ascii=False))
        return 0

    if a.run_selection or a.run_confirm:
        stage = 'selection' if a.run_selection else 'confirm'
        reasons = gate_real(stage, a.agreement)
        if not reasons:
            dec = judge_start(agreement_from_csv(a.agreement), cfg)
            if dec == 'do_not_start_fallback_B':
                reasons.append('開始条件を満たさない')
        if reasons:
            print(json.dumps({'status': 'refused', 'stage': stage, 'reasons': reasons}, ensure_ascii=False)); return 4
        print(json.dumps({'status': 'not_implemented_in_this_design_step', 'stage': stage}, ensure_ascii=False)); return 5

    if a.dry_run:
        out = pathlib.Path(a.out) if a.out else HERE / ('dryrun_' + datetime.now(JST).strftime('%Y%m%d_%H%M%S'))
        out.mkdir(parents=False, exist_ok=False)
        rows = synthetic_rows()
        results, details = [], []
        for cand in cfg['candidates']:
            r, d = evaluate_candidate(rows, cand, cfg, synthetic_apply, 'dry')
            results.append(r); details.extend(d)
        results = classify(results, cfg)
        cols = [k for k in results[0] if not k.startswith('_')]
        with open(out / 'dryrun_candidate_results.csv', 'x', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(results)
        with open(out / 'dryrun_detail_by_year_slice.csv', 'x', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(details[0].keys())); w.writeheader(); w.writerows(details)
        classes = {}
        for r in results:
            classes[r['class']] = classes.get(r['class'], 0) + 1
        summary = {'mode': 'dry-run（合成データ。実データの成績は計算していない）', 'run_at': now(),
                   'protocol_sha256': sha(proto), 'candidates_sha256': sha(HERE / 'candidates.json'),
                   'candidates': len(cfg['candidates']), 'excluded': len(cfg['excluded']),
                   'synthetic_races_selection': sum(1 for r in rows if r['year'] in cfg['selection_years']),
                   'classes': classes, 'protected': prot,
                   'results': [{k: r[k] for k in ('candidate', 'votes_won', 'p_roi_holm', 'class')} for r in results]}
        write_new(out / 'dryrun_summary.json', json.dumps(summary, ensure_ascii=False, indent=1))
        print(json.dumps({k: summary[k] for k in ('candidates', 'excluded', 'synthetic_races_selection', 'classes')}, ensure_ascii=False))
        print('out', out)
        return 0
    ap.print_help(); return 1

if __name__ == '__main__':
    sys.exit(main())
