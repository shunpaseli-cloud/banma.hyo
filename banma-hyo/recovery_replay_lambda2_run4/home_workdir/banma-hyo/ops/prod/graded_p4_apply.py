#!/usr/bin/env python3
"""本番予想の保存後に、重賞レースだけ並行ベース再建 P4_layer_rule の3頭BOXへ差し替える（2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」）。
- 重賞の判定は本番保存 races.csv の layer（本番 selection_meta.is_grade）を使う。
- 再建の入力: /home/workdir/banma-v2-rebuild/share_for_lambda/daily_<YYYYMMDD>/box_p4_graded.csv（読むだけ）。
  環境変数 BANMA_P4_GRADED_FILE でファイルを直接指定、BANMA_REBUILD_SHARE で share フォルダを差し替えできる（試運転用）。
  既存の box.csv は使わない。
- 出力（新規ファイルのみ、既存は上書きしない）: <prod_dir>/graded_p4_boxes.csv と <prod_dir>/graded_p4_manifest.json
  box 列＝差し替え後の本番BOX、prod_orig_box 列＝差し替え前の本番BOX、box_source 列＝由来（prod / rebuild_p4_graded）。
  元の races.csv・horses.csv・rows.json は変更しない。
- 再建ファイルが無い・読めない日は本番BOXのまま記録し、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に残す（エラーにしない）。
- レースは見送らない。
usage: graded_p4_apply.py --date YYYY-MM-DD [--mode live|dryrun] --prod-dir DIR
"""
import sys, os, re, json, csv, hashlib, argparse, pathlib, unicodedata
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/home/workdir/banma-hyo')
OPS = ROOT / 'ops'
SHARE = pathlib.Path(os.environ.get('BANMA_REBUILD_SHARE', '/home/workdir/banma-v2-rebuild/share_for_lambda'))
OUT_CSV = 'graded_p4_boxes.csv'
OUT_MAN = 'graded_p4_manifest.json'

def iso(): return datetime.now(JST).isoformat(timespec='seconds')
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def rcsv(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def box(s): return frozenset(int(x) for x in re.split(r'[-,\s/]+', str(s or '').strip()) if x.strip().isdigit())
def bstr(xs): return '-'.join(str(x) for x in sorted(xs))
def nk(s): return unicodedata.normalize('NFKC', str(s or '')).strip().lower()

def p4_path(DN):
    if os.environ.get('BANMA_P4_GRADED_FILE'): return pathlib.Path(os.environ['BANMA_P4_GRADED_FILE'])
    return SHARE / f'daily_{DN}' / 'box_p4_graded.csv'

def log_skip(D, DN, mode, prod, reason, extra=None):
    d = OPS / 'runs' / 'graded_p4'; d.mkdir(parents=True, exist_ok=True)
    rec = {'logged_at': iso(), 'date': D, 'mode': mode, 'status': 'skipped', 'reason': reason, 'prod_dir': str(prod), **(extra or {})}
    with open(d / f'skip_{DN}.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return str(d / f'skip_{DN}.jsonl')

def norm_rid(q, DN, cols):
    for k in ('rid', 'race_id', 'raceid', 'race_key'):
        if k in cols and str(q.get(k) or '').strip():
            v = nk(q[k]).upper()
            m = re.search(r'(\d{8})\D*R?(\d{1,2})$', v)
            if m: return f'{m[1]}-R{int(m[2]):02d}'
            m = re.fullmatch(r'R?(\d{1,2})', v)
            if m: return f'{DN}-R{int(m[1]):02d}'
            return v
    for k in ('race_no', 'raceno', 'race', 'r'):
        if k in cols and nk(q.get(k)).isdigit():
            d = None
            for dk in ('date', 'race_date'):
                if dk in cols and q.get(dk): d = re.sub(r'\D', '', str(q[dk]))[:8]
            return f'{d or DN}-R{int(nk(q[k])):02d}'
    return None

def parse_box(q, cols):
    for pre in ('umaban', 'uma', 'horse_no', 'box', 'u', 'n'):
        ks = [k for k in cols if re.fullmatch(pre + r'_?\d', k)]
        if len(ks) >= 3:
            ks = sorted(ks, key=lambda k: int(re.findall(r'\d', k)[-1]))[:3]
            vals = [nk(q.get(k)) for k in ks]
            if all(v.isdigit() for v in vals): return frozenset(int(v) for v in vals)
    for k in ('box', 'box_p4_layer_rule', 'p4_box', 'box_p4', 'trifecta_box', 'top3', 'box3'):
        if k in cols and q.get(k):
            b = box(q[k])
            if b: return b
    for k in cols:
        if 'box' in k and q.get(k) and len(box(q[k])) == 3: return box(q[k])
    return None

def read_p4(p, DN):
    rows = rcsv(p)
    if not rows: return {}, 'empty_file', []
    cols = {nk(c): c for c in rows[0].keys() if c is not None}
    out, notes = {}, []
    for q0 in rows:
        q = {k: q0.get(c) for k, c in cols.items()}
        rid = norm_rid(q, DN, cols)
        if rid is None: return None, 'no_race_key_column', []
        if not rid.startswith(DN): notes.append(f'別の日の行を無視: {rid}'); continue
        b = parse_box(q, cols)
        lay = ''
        for k in ('layer', '層', 'race_layer'):
            if k in cols: lay = str(q.get(k) or '')
        if rid in out: notes.append(f'重複行を無視: {rid}'); continue
        out[rid] = {'box': b, 'layer': lay, 'model': str(q.get('model') or '')}
    return out, None, notes

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--mode', choices=['live', 'dryrun'], default='live')
    ap.add_argument('--prod-dir', required=True)
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    prod = pathlib.Path(a.prod_dir).resolve()
    if not (prod / 'races.csv').is_file():
        print(json.dumps({'status': 'no_prod_saved', 'date': D, 'dir': str(prod)}, ensure_ascii=False)); return 0
    if (prod / OUT_CSV).exists() or (prod / OUT_MAN).exists():
        print(json.dumps({'status': 'already_saved', 'date': D, 'file': str(prod / OUT_CSV)}, ensure_ascii=False)); return 0
    races = rcsv(prod / 'races.csv')
    horses = {}
    if (prod / 'horses.csv').is_file():
        for h in rcsv(prod / 'horses.csv'): horses.setdefault(h['race_id'], []).append(int(h['umaban']))
    p = p4_path(DN)
    p4, why, notes, p4sha = None, None, [], None
    if not p.is_file(): why = 'rebuild_p4_graded_missing'
    else:
        try:
            p4sha = sha(p); p4, why, notes = read_p4(p, DN)
        except Exception as e:
            why = f'read_error: {type(e).__name__}: {e}'
    graded = [r['race_id'] for r in races if r.get('layer') == '重賞' or str(r.get('is_grade')) == 'True']
    if p4 is not None and not why and graded and not any(g in p4 for g in graded):
        # ファイルはあるが本番の重賞が1つも無い場合も、レース単位で本番のまま（記録は manifest に残す）
        notes.append('本番の重賞が再建ファイルに1つも無い')
    skip_log = None
    if why:
        skip_log = log_skip(D, DN, a.mode, prod, why, {'expected': str(p), 'graded_races_prod': graded})
        p4 = {}
    out = []
    for r in races:
        rid = r['race_id']; pb = box(r['box'])
        is_g = r.get('layer') == '重賞' or str(r.get('is_grade')) == 'True'
        eff, src, reason, qb, qlay = pb, 'prod', '', None, ''
        if not is_g:
            reason = '重賞以外：本番のまま'
        elif why:
            reason = f'再建ファイル使用不可（{why}）：本番のまま'
        elif rid not in p4:
            reason = '再建ファイルに無い重賞：本番のまま'
        else:
            qb = p4[rid]['box']; qlay = p4[rid]['layer']
            field = set(horses.get(rid, []))
            if qb is None or len(qb) != 3 or len(set(qb)) != 3:
                reason = '再建BOXが3頭でない：本番のまま'
            elif field and not qb <= field:
                reason = '再建BOXに出走馬以外の馬番：本番のまま'
            else:
                eff, src, reason = qb, 'rebuild_p4_graded', '重賞：再建P4に差し替え'
        out.append({'date': D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r.get('post_time', ''), 'race_name': r.get('race_name', ''),
                    'layer': r.get('layer', ''), 'prod_graded': int(is_g), 'box': bstr(eff), 'prod_orig_box': bstr(pb),
                    'box_source': src, 'replaced': int(eff != pb), 'p4_box': bstr(qb) if qb else '', 'p4_layer': qlay,
                    'layer_agree': ('' if not qlay else int(qlay == r.get('layer'))), 'reason': reason})
    man = {'kind': 'prod_graded_p4_replacement', 'date': D, 'mode': a.mode, 'saved_at': iso(), 'prod_dir': str(prod),
           'rule': '本番が重賞と判定したレースだけ、再建 box_p4_graded.csv の3頭BOXに差し替える。再建ファイルに無いレース・重賞以外は本番のまま。レースは見送らない。',
           'decision': '2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」',
           'graded_judgement': '本番保存 races.csv の layer==重賞（prod_predict.layer_of: selection_meta.is_grade）',
           'rebuild_file': str(p), 'rebuild_file_sha256': p4sha, 'rebuild_status': why or 'ok', 'skip_log': skip_log,
           'prod_races_sha256': sha(prod / 'races.csv'),
           'graded_races_prod': graded, 'replaced_races': [x['race_id'] for x in out if x['box_source'] == 'rebuild_p4_graded'],
           'changed_races': [x['race_id'] for x in out if x['replaced']], 'notes': notes}
    tmp = prod / f'.{OUT_CSV}.tmp{os.getpid()}'
    with open(tmp, 'x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    os.link(tmp, prod / OUT_CSV); tmp.unlink()
    with open(prod / OUT_MAN, 'x', encoding='utf-8') as f: json.dump(man, f, ensure_ascii=False, indent=1)
    print(json.dumps({'status': 'saved_prod_only' if why else 'saved', 'date': D, 'file': str(prod / OUT_CSV), 'rebuild_status': why or 'ok',
                      'graded_races_prod': graded, 'replaced_races': man['replaced_races'], 'changed_races': man['changed_races'],
                      'skip_log': skip_log, 'notes': notes}, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:
        print(json.dumps({'status': 'graded_p4_failed_prod_unchanged', 'error': f'{type(e).__name__}: {e}'}, ensure_ascii=False)); sys.exit(0)
