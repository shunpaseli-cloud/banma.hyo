#!/usr/bin/env python3
"""静的H土台の本番BOX（B: 乾F1＋雨帯合議R1＋重H / C: 乾F1＋それ以外H）。重賞は graded_p4_boxes.csv（再建P4＋メムロボブサップ固定）のまま。
朝の保存で prod_predict.py → graded_p4_apply.py → consensus_rain_apply.py → run_h_daily.py の後に実行する。
- H順位: ≤3歳は ops/h_daily/out/<DN>/h_horse_scores.csv の h_rank（静的H、メムロボブサップは先頭固定）。≥4歳平場は本番アプリの順位で代用（静的H版が届いたら差し替え）。
- 本番アプリ順位: races.csv の box_rank_order → 残りを pred_rank（consensus_rain_apply.base_rank と同じ）
- F1（validations/prod_app_backtest_20270101/analyze_build.py の fuse と同じ式）: HのBOXと本番アプリのBOXの共通馬を (rp+rh, rh, 馬番) 順で先に、残りを同じ順で、上位3頭
- R1: rb=H順位、rp=再建 share（NP_blend）の score 降順順位、borda=rb+rp 昇順、同点は rb、馬番
出力（書き込み一回きり）: live は <prod_dir>/h_static_boxes.csv と h_static_manifest.json。dryrun は shadow_records/_dryrun/h_static_prod/<DN>/
box 列 = 設定 variant の最終BOX（enabled=false なら今の本番 cur_box）。box_B / box_C は常に両方出す。
"""
import sys, os, csv, json, argparse, pathlib
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import consensus_rain_apply as CR
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo'); OPS = ROOT / 'ops'
CONFIG = pathlib.Path(os.environ.get('BANMA_H_STATIC_CONFIG', str(OPS / 'prod' / 'h_static_prod.json')))
def now(): return datetime.now(JST)

def f1(h_rank, h_box, p_rank, p_box):
    horses = sorted(set(h_rank) | set(p_rank))
    mp, mh = max(p_rank.values()) + 1, max(h_rank.values()) + 1
    rp = {u: p_rank.get(u, mp) for u in horses}; rh = {u: h_rank.get(u, mh) for u in horses}
    key = lambda u: (rp[u] + rh[u], rh[u], u)
    common = [u for u in horses if u in p_box and u in h_box]
    rest = sorted([u for u in horses if u not in common], key=key)
    return (sorted(common, key=key) + rest)[:3]

def compute(D, prod_dir, h_dir, cfg, share_file):
    DN = D.replace('-', '')
    races = CR.rcsv(prod_dir / 'races.csv'); HS = {}
    for h in CR.rcsv(prod_dir / 'horses.csv'): HS.setdefault(h['race_id'], []).append(h)
    G = {r['race_id']: r for r in CR.rcsv(prod_dir / 'graded_p4_boxes.csv')} if (prod_dir / 'graded_p4_boxes.csv').is_file() else {}
    C = {r['race_id']: r for r in CR.rcsv(prod_dir / 'consensus_rain_boxes.csv')} if (prod_dir / 'consensus_rain_boxes.csv').is_file() else {}
    HH = {}
    if (h_dir / 'h_horse_scores.csv').is_file():
        for q in CR.rcsv(h_dir / 'h_horse_scores.csv'): HH.setdefault(q['race_id'], []).append(q)
    S = {}; share_ok = share_file is not None and share_file.is_file()
    if share_ok:
        for q in CR.rcsv(share_file):
            if not q['rid'].startswith(DN): raise RuntimeError(f'shareに別の日のレース: {q["rid"]}')
            S.setdefault(q['rid'], []).append(q)
    out = []
    for r in races:
        rid = r['race_id']; hs = HS.get(rid, [])
        g = G.get(rid); c = C.get(rid)
        cur = CR.boxl(c['box']) if c and c.get('box') else (CR.boxl(g['box']) if g and g.get('box') else CR.boxl(r['box']))
        cur_src = (c.get('box_source') if c else '') or ((g.get('box_source') if g else '') or 'prod')
        g_src = (g.get('box_source') if g else '') or 'prod'
        share_layer = S[rid][0].get('layer', '') if rid in S else ''
        if r['layer'] == '重賞' and (g_src.startswith('rebuild_p4_graded') or not share_layer or share_layer == '重賞'): lay = '重賞'
        elif r['layer'] == '重賞': lay = share_layer
        else: lay = r['layer']
        m = CR.num(r.get(cfg['moisture_field']))
        band = '' if m is None else ('乾<1.8' if m < cfg['dry_max_exclusive'] else ('雨1.8-2.9' if m < cfg['rain_band']['max_exclusive'] else '重≥3.0'))
        rec = dict(date=D, race_id=rid, race_no=r['race_no'], post_time=r['post_time'], race_name=r['race_name'], layer=lay, moisture_pct='' if m is None else m, band=band,
                   cur_box=CR.bstr(cur), cur_box_source=cur_src, h_source='', h_box='', h_order='', prod_box=CR.bstr(CR.boxl(r['box'])),
                   box_B='', order_B='', src_B='', box_C='', order_C='', src_C='', reason='')
        p_rank = CR.base_rank(r, hs) if hs else {}
        p_box = set(CR.boxl(r['box']))
        if lay == '重賞':
            gb = CR.boxl(g['box']) if g and g.get('box') else CR.boxl(r['box'])
            for v in 'BC': rec[f'box_{v}'] = CR.bstr(gb); rec[f'order_{v}'] = '-'.join(map(str, gb)); rec[f'src_{v}'] = 'graded:' + g_src
            rec['reason'] = '重賞: 再建P4＋固定馬ガード（graded_p4_boxes.csv）のまま'
        else:
            if lay == '≤3歳':
                q = HH.get(rid, [])
                h_rank = {int(x['umaban']): int(float(x['h_rank'])) for x in q if x.get('h_rank') not in ('', None)}
                rec['h_source'] = 'h_static_y_frozen_20261107'
            else:
                h_rank = dict(p_rank); rec['h_source'] = 'prod_code_substitute'
            us = {int(h['umaban']) for h in hs}
            if not h_rank or set(h_rank) != us or m is None:
                for v in 'BC': rec[f'box_{v}'] = CR.bstr(cur); rec[f'order_{v}'] = ''; rec[f'src_{v}'] = 'cur_fallback'
                rec['reason'] = f'H順位が無い／出走馬不一致（H{sorted(set(h_rank)-us)}、本番{sorted(us-set(h_rank))}）または水分なし: 今の本番のまま'
            else:
                h_order = sorted(h_rank, key=lambda u: (h_rank[u], u)); h_box = set(h_order[:3])
                rec['h_box'] = CR.bstr(h_box); rec['h_order'] = '-'.join(map(str, h_order[:3]))
                fo = f1(h_rank, h_box, p_rank, p_box)
                # B
                if band == '乾<1.8': rec.update(box_B=CR.bstr(fo), order_B='-'.join(map(str, fo)), src_B='F1')
                elif band == '雨1.8-2.9':
                    su = {int(q['umaban']) for q in S.get(rid, [])}
                    if share_ok and su == us:
                        top, bd = CR.borda_top3(h_rank, CR.share_rank(S[rid]))
                        rec.update(box_B=CR.bstr(top), order_B='-'.join(map(str, top)), src_B='consensus_r1_h')
                    else: rec.update(box_B=CR.bstr(h_box), order_B=rec['h_order'], src_B='h_no_share')
                else: rec.update(box_B=CR.bstr(h_box), order_B=rec['h_order'], src_B='h')
                # C
                if band == '乾<1.8': rec.update(box_C=CR.bstr(fo), order_C='-'.join(map(str, fo)), src_C='F1')
                else: rec.update(box_C=CR.bstr(h_box), order_C=rec['h_order'], src_C='h')
                rec['reason'] = f'{lay} {band}'
        v = cfg.get('variant', 'B')
        if cfg.get('enabled', False):
            rec['box'] = rec[f'box_{v}']; rec['order'] = rec[f'order_{v}']; rec['box_source'] = f'h_static_{v}:' + rec[f'src_{v}']
        else:
            rec['box'] = rec['cur_box']; rec['order'] = ''; rec['box_source'] = 'disabled:' + cur_src
        rec['changed'] = int(set(CR.boxl(rec['box'])) != set(cur))
        out.append(rec)
    return out, share_ok

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--prod-dir', required=True); ap.add_argument('--h-dir')
    ap.add_argument('--mode', choices=['live', 'dryrun'], default='live'); ap.add_argument('--out-root'); ap.add_argument('--config'); ap.add_argument('--share-file')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    prod = pathlib.Path(a.prod_dir).resolve()
    h_dir = pathlib.Path(a.h_dir) if a.h_dir else OPS / 'h_daily/out' / DN
    cfg = json.loads((pathlib.Path(a.config) if a.config else CONFIG).read_text(encoding='utf-8'))
    share = pathlib.Path(a.share_file) if a.share_file else CR.SHARE / f'daily_{DN}' / 'horse_scores.csv'
    rows, share_ok = compute(D, prod, h_dir, cfg, share)
    if a.mode == 'live': od = prod
    else:
        base = pathlib.Path(a.out_root).resolve() if a.out_root else (ROOT / 'shadow_records/_dryrun').resolve()
        if (ROOT / 'shadow_records/_dryrun').resolve() not in [base, *base.parents]: raise SystemExit('dryrunの出力先はshadow_records/_dryrun配下に限る')
        od = base / 'h_static_prod' / DN; od.mkdir(parents=True, exist_ok=True)
    f = od / 'h_static_boxes.csv'
    if f.exists(): print(json.dumps(dict(status='exists', file=str(f)), ensure_ascii=False)); return 0
    CR.wcsv_x(f, rows)
    CR.wjson_x(od / 'h_static_manifest.json', dict(kind='h_static_prod', date=D, generated_at=now().isoformat(timespec='seconds'), config=cfg, h_dir=str(h_dir),
               share=str(share), share_ok=share_ok, changed=sum(r['changed'] for r in rows),
               note='box 列が最終BOX（enabled=false なら今の本番のまま）。box_B・box_C は両案の記録。'))
    print(json.dumps(dict(status='ok', file=str(f), enabled=cfg.get('enabled'), variant=cfg.get('variant'), share_ok=share_ok,
                          diff_B=sum(r['box_B'] != r['cur_box'] for r in rows), diff_C=sum(r['box_C'] != r['cur_box'] for r in rows)), ensure_ascii=False)); return 0

if __name__ == '__main__': sys.exit(main())
