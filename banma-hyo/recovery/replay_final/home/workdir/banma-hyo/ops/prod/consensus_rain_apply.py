#!/usr/bin/env python3
"""本番BOXの雨帯合議（2027年1月1日 19:37 ユーザー承認「本番に反映して」）。
朝の保存で本番保存（prod_predict.py）と重賞差し替え（graded_p4_apply.py、固定馬ガード込み）の後に実行する。
上から順に:
 1. 重賞は graded_p4_boxes.csv の box（再建 P4＋固定馬ガード）のまま。合議は使わない。
 2. 重賞以外で、朝の水分 moisture_model_pct が 1.8 以上 3.0 未満のレースは合議BOX R1（Borda）。
 3. それ以外は本番アプリのBOX（graded_p4_boxes.csv の box、無ければ races.csv の box）。
見送りは作らない。自信度・推奨は本番のまま。
R1（validations/consensus_box_20270101/evaluate.py と同じ式）:
 基準順位 rb = 本番アプリの順位（BOXの3頭を box_rank_order の順で1〜3位、残りを pred_rank 昇順、同順は馬番昇順）。
   ※検証の基準は H_prev_all3（model_rank、BOX＝上位3頭）。毎朝の H_prev_all3 は作れないため本番アプリで代用。
 再建順位 rp = share_for_lambda/daily_<YYYYMMDD>/horse_scores.csv の score 降順、同点は馬番昇順（毎日の share は NP_blend。検証は P4_layer_rule）。
 borda = rb + rp。borda 昇順、同点は rb 昇順、さらに同じなら馬番昇順で上位3頭。
層: 本番の layer が重賞でも、再建 share の layer が重賞でなく、かつ重賞差し替えが行われていないレース（例: 名前に「ばんえい記念」を含む平場）は、再建の層で扱う。
出力（新規のみ、既存は上書きしない）:
 <prod_dir>/consensus_rain_boxes.csv, consensus_rain_manifest.json … 本番の最終BOX（box 列）
 <out_root>/shadow_current_prod/<YYYYMMDD>/races.csv, manifest.json … 影の記録（今の本番のやり方のBOX）
share がまだ無いときは BANMA_CONSENSUS_WAIT_SEC 秒（既定1500）まで60秒おきに待つ。それでも無ければ本番のBOXのまま記録し（box_source=prod_no_share）、skip を ops/runs/consensus_rain/ に残す。
usage: consensus_rain_apply.py --date YYYY-MM-DD --prod-dir DIR [--mode live|dryrun] [--out-root DIR] [--graded-csv FILE] [--config FILE] [--no-wait] [--copy-data-ro-after]
"""
import sys, os, csv, json, time, hashlib, argparse, pathlib, shutil
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo'); OPS = ROOT / 'ops'
SHARE = pathlib.Path(os.environ.get('BANMA_REBUILD_SHARE', '/home/workdir/banma-v2-rebuild/share_for_lambda'))
DATA_RO = pathlib.Path(os.environ.get('BANMA_DATA_RO', '/home/workdir/banma-v2-rebuild/data_ro'))
CONFIG = pathlib.Path(os.environ.get('BANMA_CONSENSUS_CONFIG', str(OPS / 'prod' / 'consensus_rain_prod.json')))
SHADOW_KIND = 'shadow_current_prod'
def now(): return datetime.now(JST)
def iso(d=None): return (d or now()).isoformat(timespec='seconds')
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def rcsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def wcsv_x(p, rows):
    with open(p, 'x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
def wjson_x(p, o):
    with open(p, 'x', encoding='utf-8') as f: json.dump(o, f, ensure_ascii=False, indent=1); f.write('\n')
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def boxl(s): return [int(x) for x in str(s or '').replace(',', '-').split('-') if x.strip()]
def bstr(xs): return '-'.join(str(x) for x in sorted(xs))
def in_rain(m, cfg):
    b = cfg['rain_band']; return m is not None and b['min_inclusive'] <= m < b['max_exclusive']

def base_rank(race, horses):
    """本番アプリの順位: BOX（box_rank_order順）→ 残りを pred_rank 昇順・馬番昇順。"""
    order = boxl(race.get('box_rank_order')) or sorted(boxl(race['box']))
    if set(order) != set(boxl(race['box'])): order = sorted(boxl(race['box']))
    rest = sorted([h for h in horses if int(h['umaban']) not in order],
                  key=lambda h: (num(h.get('pred_rank')) if num(h.get('pred_rank')) is not None else 999, int(h['umaban'])))
    seq = order + [int(h['umaban']) for h in rest]
    return {u: i + 1 for i, u in enumerate(seq)}

def share_rank(rows):
    seq = sorted(rows, key=lambda q: (-float(q['score']), int(q['umaban'])))
    return {int(q['umaban']): i + 1 for i, q in enumerate(seq)}

def borda_top3(rb, rp):
    us = sorted(rb, key=lambda u: (rb[u] + rp[u], rb[u], u))
    return us[:3], {u: rb[u] + rp[u] for u in rb}

def compute(D, prod_dir, graded_csv, cfg, share_file):
    DN = D.replace('-', '')
    races = rcsv(prod_dir / 'races.csv'); H = {}
    for h in rcsv(prod_dir / 'horses.csv'): H.setdefault(h['race_id'], []).append(h)
    G = {r['race_id']: r for r in rcsv(graded_csv)} if graded_csv and pathlib.Path(graded_csv).is_file() else {}
    S = {}; share_ok = share_file is not None and share_file.is_file()
    if share_ok:
        for q in rcsv(share_file):
            if not q['rid'].startswith(DN): raise RuntimeError(f'shareに別の日のレース: {q["rid"]}')
            S.setdefault(q['rid'], []).append(q)
    out = []
    for r in races:
        rid = r['race_id']; hs = H.get(rid, [])
        g = G.get(rid)
        cur = boxl(g['box']) if g and g.get('box') else boxl(r['box'])
        cur_src = (g.get('box_source') if g else '') or 'prod'
        m = num(r.get(cfg['moisture_field']))
        share_layer = S[rid][0].get('layer', '') if rid in S else ''
        graded_applied = cur_src.startswith('rebuild_p4_graded')
        if r['layer'] == '重賞' and (graded_applied or not share_layer or share_layer == '重賞'): lay = '重賞'
        elif r['layer'] == '重賞': lay = share_layer
        else: lay = r['layer']
        rec = {'date': D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'], 'race_name': r['race_name'],
               'layer_prod': r['layer'], 'layer': lay, 'moisture_pct': '' if m is None else m,
               'rain_band': int(in_rain(m, cfg)), 'cur_box': bstr(cur), 'cur_box_source': cur_src,
               'r1_box': '', 'r1_order': '', 'box': bstr(cur), 'box_source': cur_src, 'changed': 0, 'reason': ''}
        if lay == '重賞': rec['reason'] = '重賞: 再建P4差し替え＋固定馬ガードのまま（合議は使わない）'
        elif not in_rain(m, cfg): rec['reason'] = '雨帯外: 本番アプリのまま'
        elif not cfg.get('enabled', False): rec['reason'] = '雨帯だが合議は停止中（enabled=false、ロールバック済み）: 本番アプリのまま'
        elif lay in cfg.get('disabled_layers', []): rec['reason'] = f'雨帯だがこの層（{lay}）は合議を停止中: 本番アプリのまま'
        elif lay not in cfg.get('rule_layers', []): rec['reason'] = f'層 {lay} は対象外: 本番アプリのまま'
        elif not share_ok: rec['reason'] = '雨帯だが再建 share が無い: 本番アプリのまま'; rec['box_source'] = 'prod_no_share'
        else:
            us = {int(h['umaban']) for h in hs}; su = {int(q['umaban']) for q in S.get(rid, [])}
            if not hs or us != su:
                rec['reason'] = f'雨帯だが本番と再建で出走馬が一致しない（本番のみ{sorted(us-su)}、再建のみ{sorted(su-us)}）: 本番アプリのまま'
                rec['box_source'] = 'prod_runner_mismatch'
            else:
                rb = base_rank(r, hs); rp = share_rank(S[rid]); top, bd = borda_top3(rb, rp)
                rec.update(r1_box=bstr(top), r1_order='-'.join(map(str, top)), box=bstr(top), box_source='consensus_r1',
                           changed=int(set(top) != set(cur)), reason='雨帯: 合議BOX R1')
                rec['r1_detail'] = json.dumps({str(u): [rb[u], rp[u], bd[u]] for u in sorted(rb, key=lambda u: (bd[u], rb[u], u))})
        rec.setdefault('r1_detail', '')
        out.append(rec)
    return out, share_ok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--prod-dir', required=True)
    ap.add_argument('--mode', choices=['live', 'dryrun'], default='live'); ap.add_argument('--out-root')
    ap.add_argument('--graded-csv'); ap.add_argument('--config'); ap.add_argument('--no-wait', action='store_true')
    ap.add_argument('--copy-data-ro-after', action='store_true')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    prod = pathlib.Path(a.prod_dir).resolve()
    out_root = pathlib.Path(a.out_root).resolve() if a.out_root else (ROOT / 'shadow_records' if a.mode == 'live' else ROOT / 'shadow_records/_dryrun').resolve()
    dry = (ROOT / 'shadow_records/_dryrun').resolve()
    if a.mode == 'dryrun' and dry not in [out_root, *out_root.parents]: raise SystemExit('dryrunの出力先はshadow_records/_dryrun配下に限る')
    cfg_p = pathlib.Path(a.config) if a.config else CONFIG
    cfg = json.loads(cfg_p.read_text(encoding='utf-8'))
    graded = pathlib.Path(a.graded_csv) if a.graded_csv else prod / 'graded_p4_boxes.csv'
    # 書き出し先: live は本番保存フォルダ、dryrun は out_root/consensus_rain_prod/<DN>/
    fin_dir = prod if a.mode == 'live' else out_root / 'consensus_rain_prod' / DN
    fin_csv = fin_dir / 'consensus_rain_boxes.csv'
    shadow_dir = out_root / SHADOW_KIND / DN
    if fin_csv.exists() and shadow_dir.exists():
        print(json.dumps({'status': 'already_saved', 'final': str(fin_csv), 'shadow': str(shadow_dir)}, ensure_ascii=False)); return 0
    share_file = SHARE / f'daily_{DN}' / 'horse_scores.csv'
    waited = 0
    wait_max = 0 if (a.no_wait or a.mode != 'live') else int(os.environ.get('BANMA_CONSENSUS_WAIT_SEC', '1500'))
    races0 = rcsv(prod / 'races.csv')
    first = min(datetime.fromisoformat(f"{D}T{r['post_time']}:00+09:00") for r in races0)
    need_share = cfg.get('enabled') and any(in_rain(num(r.get(cfg['moisture_field'])), cfg) for r in races0)
    while need_share and not share_file.is_file() and waited < wait_max and now() < first - timedelta(minutes=10):
        time.sleep(60); waited += 60
    rows, share_ok = compute(D, prod, graded, cfg, share_file if share_file.is_file() else None)
    if need_share and not share_ok:
        d = pathlib.Path(os.environ.get('BANMA_CONSENSUS_RUNS', str(OPS / 'runs' / 'consensus_rain'))); d.mkdir(parents=True, exist_ok=True)
        with open(d / f'skip_{DN}.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps({'logged_at': iso(), 'date': D, 'mode': a.mode, 'status': 'share_missing', 'expected': str(share_file), 'waited_sec': waited}, ensure_ascii=False) + '\n')
    t = now()
    meta = {'date': D, 'mode': a.mode, 'saved_at': iso(t), 'prod_dir': str(prod),
            'prod_sha256': {f: sha(prod / f) for f in ['races.csv', 'horses.csv']},
            'graded_csv': str(graded) if graded.is_file() else None, 'graded_sha256': sha(graded) if graded.is_file() else None,
            'share_file': str(share_file) if share_ok else None, 'share_sha256': sha(share_file) if share_ok else None, 'share_waited_sec': waited,
            'config': str(cfg_p), 'config_sha256': sha(cfg_p), 'enabled': bool(cfg.get('enabled')), 'disabled_layers': cfg.get('disabled_layers', []),
            'changed_races': sum(r['changed'] for r in rows), 'rain_races': sum(r['rain_band'] for r in rows),
            'r1_races': sum(r['box_source'] == 'consensus_r1' for r in rows)}
    res = {'status': 'saved', **{k: meta[k] for k in ('enabled', 'rain_races', 'r1_races', 'changed_races', 'share_waited_sec')}}
    if not fin_csv.exists():
        fin_dir.mkdir(parents=True, exist_ok=True)
        wcsv_x(fin_csv, rows)
        wjson_x(fin_dir / 'consensus_rain_manifest.json', {**meta, 'kind': 'prod_final_consensus_rain',
                 'rule': cfg['rule'], 'note': 'box 列が本番の最終BOX。cur_box 列が今の本番のやり方（影 shadow_current_prod と同じ）。自信度・推奨は本番のまま。'})
        res['final'] = str(fin_csv)
    if not shadow_dir.exists():
        tmp = out_root / SHADOW_KIND / f'.{DN}.tmp_{t.strftime("%H%M%S_%f")}'; tmp.mkdir(parents=True)
        srows = [{'date': D, 'race_id': r['race_id'], 'race_no': r['race_no'], 'post_time': r['post_time'], 'race_name': r['race_name'],
                  'layer': r['layer'], 'moisture_pre_start': r['moisture_pct'], 'rain_band': r['rain_band'],
                  'decision': '本番3頭BOX（今のやり方）', 'box': r['cur_box'], 'box_source': r['cur_box_source'],
                  'prod_new_box': r['box'], 'changed_in_prod': r['changed'], 'points': 6, 'stake_yen': 600} for r in rows]
        wcsv_x(tmp / 'races.csv', srows)
        wjson_x(tmp / 'manifest.json', {**meta, 'kind': SHADOW_KIND,
                 'rule': '今の本番のやり方のBOX（本番アプリ。重賞は再建P4差し替え＋固定馬ガード）。雨帯合議を本番に入れた後の比較用の影。見送りなし。',
                 'policy': '発走前の保存済み本番予想のみ使用。記録専用。書き込み一回きり。公開しない。'})
        os.rename(tmp, shadow_dir); res['shadow'] = str(shadow_dir)
    if a.copy_data_ro_after and a.mode == 'live':
        dd = DATA_RO / f'prod_scores_{DN}'
        if dd.is_dir():
            for f in ['consensus_rain_boxes.csv', 'consensus_rain_manifest.json']:
                if not (dd / f).exists(): shutil.copy2(fin_dir / f, dd / f)
    print(json.dumps(res, ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
