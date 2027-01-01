#!/usr/bin/env python3
# ===== 復旧メモ（2027年1月1日、記録からの復元。この注記ブロックは原文には無い） =====
# 状態: 再構成（reconstructed）。原文の最終版は 295 行・19240 バイト（記録の wc -l と ls）。このファイルは本文 295 行で行数は一致するが、バイト数は一致しない。
# 逐語（記録に残った表示そのまま）:
#   - ガード追加前の版（43a49258 の初回書き込み＋62・94 行目の修正。b3394a42 の 18:56 の read と一致）
#   - 1〜60 行目（79008c1d の 19:38 の sed -n 1,60p）
#   - parse_box_ordered の残り（e54f389e の sed -n 60,295p の表示の先頭）
#   - 174〜215 行目（e54f389e の sed -n 174,215p）
#   - 末尾の manifest・出力部分（e54f389e の表示の末尾）
#   - grep で出た 24 行（行番号つき。245・246・255 行目を含む）
# 再構成（表示が残っていないので推定で書いた部分）:
#   - 247〜254 行目と 256〜263 行目の固定馬ガード本体。仕様（docstring・fixed_horses.json）と 246・255 行目に合わせた。
#     固定馬が重賞レースに出走していて、差し替え後の BOX にいなければ、BOX の3番目（P4 で差し替えたレースは P4 の umaban3、
#     そうでなければ本番 box_rank_order の3番目）を外して固定馬を入れ、box_source の末尾に +fixed_horse を付ける。
#   - read_p4 の 'order' の入れ方、notes・reason の文言、fixed_applied の中身のキー名。
# =====================================================================
"""本番予想の保存後に、重賞レースだけ並行ベース再建 P4_layer_rule の3頭BOXへ差し替える（2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」）。
- 重賞の判定は本番保存 races.csv の layer（本番 selection_meta.is_grade）を使う。
- 再建の入力: /workspace/banma-v2-rebuild/share_for_lambda/daily_<YYYYMMDD>/box_p4_graded.csv（読むだけ）。
  環境変数 BANMA_P4_GRADED_FILE でファイルを直接指定、BANMA_REBUILD_SHARE で share フォルダを差し替えできる（試運転用）。
  既存の box.csv は使わない。
- 出力（新規ファイルのみ、既存は上書きしない）: <prod_dir>/graded_p4_boxes.csv と <prod_dir>/graded_p4_manifest.json
  box 列＝差し替え後の本番BOX、prod_orig_box 列＝差し替え前の本番BOX、box_source 列＝由来（prod / rebuild_p4_graded）。
  元の races.csv・horses.csv・rows.json は変更しない。
- 再建ファイルが無い・読めない日は本番BOXのまま記録し、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に残す（エラーにしない）。
- レースは見送らない。
- 2027年1月1日 16:12 ユーザー判断: 本番の重賞には P4_basebag+P3rank を使う。model 列に対象モデル名を含む行だけを使う（表記ゆれは NFKC・小文字・空白除去の部分一致で吸収）。
  対象モデルは環境変数 BANMA_GRADED_PROD_MODEL（既定 P4_basebag+P3rank）。NP_blend の行では差し替えない。
  対象モデルの行が無い日・レースは本番のまま、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に理由を残す。
- 2027年1月1日 19:20 ユーザー指示「メムロボブサップは固定で入れといて」: ops/prod/fixed_horses.json の固定馬が、本番の重賞判定レースに出走していて、
  差し替え後のBOXに入っていなければ、そのBOXの3番目を固定馬に替える。替えたら box_source の末尾に +fixed_horse を付け、manifest の notes と fixed_horse_guard に書く。
  3番目は P4 で差し替えたレースなら P4 の umaban3（並び順）、P4 で差し替えなかった重賞なら本番 box_rank_order の3番目。重賞以外は変えない。
  設定ファイルが無い・読めないときはガードをかけず notes に残す（差し替え自体は止めない）。
  --copy-data-ro-after: 差し替えの後で /workspace/banma-v2-rebuild/data_ro/prod_scores_<YYYYMMDD>/ に graded_p4_boxes.csv と graded_p4_manifest.json を追加する（既存ファイルは上書きしない）。
usage: graded_p4_apply.py --date YYYY-MM-DD [--mode live|dryrun] --prod-dir DIR [--model NAME] [--copy-data-ro-after]
"""
import sys, os, re, json, csv, hashlib, argparse, pathlib, unicodedata
from datetime import datetime, timezone, timedelta
sys.dont_write_bytecode = True
JST = timezone(timedelta(hours=9))
ROOT = pathlib.Path('/workspace/banma-hyo/recovery/graded_reconstruct/test_20270102/ops_root')
OPS = ROOT / 'ops'
SHARE = pathlib.Path(os.environ.get('BANMA_REBUILD_SHARE', '/workspace/banma-v2-rebuild/share_for_lambda'))
OUT_CSV = 'graded_p4_boxes.csv'
OUT_MAN = 'graded_p4_manifest.json'
DATA_RO = pathlib.Path(os.environ.get('BANMA_DATA_RO', '/workspace/banma-v2-rebuild/data_ro'))
DEFAULT_PROD_MODEL = 'P4_basebag+P3rank'
FIXED_FILE = pathlib.Path(os.environ.get('BANMA_FIXED_HORSES_FILE', str(OPS / 'prod' / 'fixed_horses.json')))
FIXED_MARK = '+fixed_horse'

def hnorm(s): return unicodedata.normalize('NFKC', str(s or '')).strip()

def load_fixed():
    """(固定馬名の集合（NFKC）, 適用層の集合, 状態)"""
    if not FIXED_FILE.is_file(): return set(), set(), 'fixed_horses_missing'
    try:
        c = json.loads(FIXED_FILE.read_text(encoding='utf-8'))
        names = {hnorm(x) for x in c.get('fixed_horses', []) if hnorm(x)}
        layers = {hnorm(x) for x in c.get('layers', ['重賞'])}
        return names, layers, 'ok'
    except Exception as e:
        return set(), set(), f'fixed_horses_read_error: {type(e).__name__}: {e}'

def ordered(s):
    return [int(x) for x in re.split(r'[-,\s/]+', str(s or '').strip()) if x.strip().isdigit()]

def parse_box_ordered(q, cols):
    """P4 のBOXを並び順（umaban1, umaban2, umaban3）のまま返す。"""
    for pre in ('umaban', 'uma', 'horse_no', 'box', 'u', 'n', '馬番', '馬'):
        ks = [k for k in cols if re.fullmatch(pre + r'_?\d', k)]
        if len(ks) >= 3:
            ks = sorted(ks, key=lambda k: int(re.findall(r'\d', k)[-1]))[:3]
            vals = [nk(q.get(k)) for k in ks]
            if all(v.isdigit() for v in vals): return [int(v) for v in vals]
    for k in ('box', 'box_p4_layer_rule', 'p4_box', 'box_p4', 'trifecta_box', 'top3', 'box3', '3頭box', '買い目'):
        if k in cols and q.get(k):
            xs = ordered(q[k])
            if len(xs) == 3: return xs
    for k in cols:
        if 'box' in k and q.get(k):
            xs = ordered(q[k])
            if len(xs) == 3: return xs
    return None

def mnorm(s): return re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(s or '')).lower())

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
    for k in ('rid', 'race_id', 'raceid', 'race_key', 'レースid', 'レース'):
        if k in cols and str(q.get(k) or '').strip():
            v = nk(q[k]).upper()
            m = re.search(r'(\d{8})\D*R?(\d{1,2})$', v)
            if m: return f'{m[1]}-R{int(m[2]):02d}'
            m = re.fullmatch(r'R?(\d{1,2})', v)
            if m: return f'{DN}-R{int(m[1]):02d}'
            return v
    for k in ('race_no', 'raceno', 'race', 'r', 'レース番号', 'レースno', 'r番号'):
        if k in cols and nk(q.get(k)).isdigit():
            d = None
            for dk in ('date', 'race_date'):
                if dk in cols and q.get(dk): d = re.sub(r'\D', '', str(q[dk]))[:8]
            return f'{d or DN}-R{int(nk(q[k])):02d}'
    return None

def parse_box(q, cols):
    for pre in ('umaban', 'uma', 'horse_no', 'box', 'u', 'n', '馬番', '馬'):
        ks = [k for k in cols if re.fullmatch(pre + r'_?\d', k)]
        if len(ks) >= 3:
            ks = sorted(ks, key=lambda k: int(re.findall(r'\d', k)[-1]))[:3]
            vals = [nk(q.get(k)) for k in ks]
            if all(v.isdigit() for v in vals): return frozenset(int(v) for v in vals)
    for k in ('box', 'box_p4_layer_rule', 'p4_box', 'box_p4', 'trifecta_box', 'top3', 'box3', '3頭box', '買い目'):
        if k in cols and q.get(k):
            b = box(q[k])
            if b: return b
    for k in cols:
        if 'box' in k and q.get(k) and len(box(q[k])) == 3: return box(q[k])
    return None

def read_p4(p, DN):
    """rid -> [行, ...]（同じレースに複数モデルの行がありうる）。"""
    rows = rcsv(p)
    if not rows: return {}, 'empty_file', [], False
    cols = {nk(c): c for c in rows[0].keys() if c is not None}
    has_model = any(k in cols for k in ('model', 'モデル', 'model_name'))
    out, notes = {}, []
    for q0 in rows:
        q = {k: q0.get(c) for k, c in cols.items()}
        rid = norm_rid(q, DN, cols)
        if rid is None: return None, 'no_race_key_column', [], has_model
        if not rid.startswith(DN): notes.append(f'別の日の行を無視: {rid}'); continue
        b = parse_box(q, cols)
        lay = ''
        for k in ('layer', '層', 'race_layer', 'レイヤー'):
            if k in cols: lay = str(q.get(k) or '')
        model = ''
        for k in ('model', 'モデル', 'model_name'):
            if k in cols: model = str(q.get(k) or '')
        lst = out.setdefault(rid, [])
        if any(x['model'] == model and x['box'] == b for x in lst):
            notes.append(f'重複行を無視: {rid} {model}'); continue
        lst.append({'box': b, 'layer': lay, 'model': model, 'order': parse_box_ordered(q, cols)})
    return out, None, notes, has_model

def pick_model(p4, rid, target):
    """対象モデル名を model 列に含む行を返す。(行 or None, 理由)"""
    rows = p4.get(rid) or []
    if not rows: return None, 'rebuild_row_missing'
    t = mnorm(target)
    hit = [x for x in rows if t and t in mnorm(x['model'])]
    if not hit: return None, 'target_model_row_missing'
    boxes = {x['box'] for x in hit}
    if len(boxes) > 1: return None, 'target_model_rows_conflict'
    return hit[0], None

def copy_to_data_ro(DN, prod):
    dst = DATA_RO / f'prod_scores_{DN}'
    if not dst.is_dir(): return {'status': 'no_data_ro_copy', 'dir': str(dst)}
    res = {}
    for n in (OUT_CSV, OUT_MAN):
        src = prod / n
        if not src.is_file(): res[n] = 'source_missing'; continue
        if (dst / n).exists(): res[n] = 'exists_not_overwritten'; continue
        tmp = dst / f'.{n}.tmp{os.getpid()}'
        tmp.write_bytes(src.read_bytes())
        try: os.link(tmp, dst / n); res[n] = 'copied'
        except FileExistsError: res[n] = 'exists_not_overwritten'
        finally: tmp.unlink(missing_ok=True)
    return {'status': 'done', 'dir': str(dst), 'files': res}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--mode', choices=['live', 'dryrun'], default='live')
    ap.add_argument('--prod-dir', required=True)
    ap.add_argument('--model', default=os.environ.get('BANMA_GRADED_PROD_MODEL', DEFAULT_PROD_MODEL))
    ap.add_argument('--copy-data-ro-after', action='store_true')
    a = ap.parse_args(); D = a.date; DN = D.replace('-', '')
    prod = pathlib.Path(a.prod_dir).resolve()
    if not (prod / 'races.csv').is_file():
        print(json.dumps({'status': 'no_prod_saved', 'date': D, 'dir': str(prod)}, ensure_ascii=False)); return 0
    target = a.model
    if (prod / OUT_CSV).exists() or (prod / OUT_MAN).exists():
        res = {'status': 'already_saved', 'date': D, 'file': str(prod / OUT_CSV)}
        if a.copy_data_ro_after: res['data_ro'] = copy_to_data_ro(DN, prod)
        print(json.dumps(res, ensure_ascii=False)); return 0
    races = rcsv(prod / 'races.csv')
    horses = {}
    horse_names = {}
    if (prod / 'horses.csv').is_file():
        for h in rcsv(prod / 'horses.csv'):
            horses.setdefault(h['race_id'], []).append(int(h['umaban']))
            horse_names.setdefault(h['race_id'], []).append((int(h['umaban']), hnorm(h.get('name'))))
    fixed_names, fixed_layers, fixed_status = load_fixed()
    fixed_applied = []
    p = p4_path(DN)
    p4, why, notes, p4sha, has_model = None, None, [], None, False
    if not p.is_file(): why = 'rebuild_p4_graded_missing'
    else:
        try:
            p4sha = sha(p); p4, why, notes, has_model = read_p4(p, DN)
        except Exception as e:
            why = f'read_error: {type(e).__name__}: {e}'
    graded = [r['race_id'] for r in races if r.get('layer') == '重賞' or str(r.get('is_grade')) == 'True']
    if p4 is not None and not why and not has_model:
        why = 'model_column_missing'
    if p4 is not None and not why:
        models_seen = sorted({x['model'] for v in p4.values() for x in v})
        if graded and not any(pick_model(p4, g, target)[0] for g in graded):
            why = 'target_model_rows_missing_for_day'
    if fixed_status != 'ok': notes.append(f'固定馬ガード未適用（{fixed_status}）: {FIXED_FILE}')
    skip_log = None
    race_skips = []
    if why:
        skip_log = log_skip(D, DN, a.mode, prod, why, {'expected': str(p), 'target_model': target, 'graded_races_prod': graded,
                                                     'models_in_file': sorted({x['model'] for v in (p4 or {}).values() for x in v})})
        p4 = {}
    out = []
    for r in races:
        rid = r['race_id']; pb = box(r['box'])
        is_g = r.get('layer') == '重賞' or str(r.get('is_grade')) == 'True'
        eff, src, reason, qb, qlay, qmodel = pb, 'prod', '', None, '', ''
        if not is_g:
            reason = '重賞以外：本番のまま'
        elif why:
            reason = f'再建ファイル使用不可（{why}）：本番のまま'
        else:
            q, miss = pick_model(p4, rid, target)
            if q is None:
                reason = {'rebuild_row_missing': '再建ファイルに無い重賞：本番のまま',
                          'target_model_row_missing': f'再建ファイルに対象モデル（{target}）の行が無い重賞：本番のまま',
                          'target_model_rows_conflict': f'対象モデル（{target}）の行が食い違う：本番のまま'}[miss]
                race_skips.append({'race_id': rid, 'reason': miss, 'models_for_race': [x['model'] for x in p4.get(rid, [])]})
            else:
                qb = q['box']; qlay = q['layer']; qmodel = q['model']
                field = set(horses.get(rid, []))
                if qb is None or len(qb) != 3 or len(set(qb)) != 3:
                    reason = '再建BOXが3頭でない：本番のまま'; race_skips.append({'race_id': rid, 'reason': 'invalid_box'})
                elif field and not qb <= field:
                    reason = '再建BOXに出走馬以外の馬番：本番のまま'; race_skips.append({'race_id': rid, 'reason': 'box_not_in_field'})
                else:
                    eff, src, reason = qb, 'rebuild_p4_graded', f'重賞：再建 {qmodel} に差し替え'
        # 固定馬ガード（2027年1月1日 19:20 ユーザー指示）。重賞判定のレースだけ。
        if is_g and fixed_names and (not fixed_layers or '重賞' in fixed_layers or hnorm(r.get('layer')) in fixed_layers):
            names_here = {nm: u for u, nm in horse_names.get(rid, [])}
            for fname in sorted(fixed_names):
                fu = names_here.get(fname)
                if fu is None or fu in eff: continue
                if src == 'rebuild_p4_graded' and q.get('order'):
                    seq = list(q['order'])
                else:
                    seq = ordered(r.get('box_rank_order') or r.get('box'))
                third = seq[2]
                if third == fu: continue
                eff = frozenset((set(eff) - {third}) | {fu})
                src = src + FIXED_MARK
                reason = (reason + '；' if reason else '') + f'固定馬ガード：{third}番を外して固定馬 {fname}（{fu}番）を入れた'
                fixed_applied.append({'race_id': rid, 'fixed_horse': fname, 'fixed_umaban': fu, 'removed_umaban': third,
                                      'box_after': bstr(eff)})
                notes.append(f'固定馬ガード: {rid} {third}番→{fu}番（{fname}）')
        out.append({'date': D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r.get('post_time', ''), 'race_name': r.get('race_name', ''),
                    'layer': r.get('layer', ''), 'prod_graded': int(is_g), 'box': bstr(eff), 'prod_orig_box': bstr(pb),
                    'box_source': src, 'replaced': int(eff != pb), 'p4_box': bstr(qb) if qb else '', 'p4_layer': qlay,
                    'layer_agree': ('' if not qlay else int(qlay == r.get('layer'))), 'p4_model': qmodel, 'target_model': target, 'reason': reason})
    if race_skips and not why:
        skip_log = log_skip(D, DN, a.mode, prod, 'target_model_row_missing_for_some_races', {'expected': str(p), 'target_model': target, 'races': race_skips})
    man = {'kind': 'prod_graded_p4_replacement', 'target_model': target, 'date': D, 'mode': a.mode, 'saved_at': iso(), 'prod_dir': str(prod),
           'rule': '本番が重賞と判定したレースだけ、再建 box_p4_graded.csv のうち model 列に対象モデルを含む行の3頭BOXに差し替える。再建ファイルに無いレース・重賞以外は本番のまま。レースは見送らない。',
           'decision': '2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」、16:12 本番の重賞は P4_basebag+P3rank', 'race_skips': race_skips,
           'graded_judgement': '本番保存 races.csv の layer==重賞（prod_predict.layer_of: selection_meta.is_grade）',
           'rebuild_file': str(p), 'rebuild_file_sha256': p4sha, 'rebuild_status': why or 'ok', 'skip_log': skip_log,
           'prod_races_sha256': sha(prod / 'races.csv'),
           'graded_races_prod': graded, 'replaced_races': [x['race_id'] for x in out if x['box_source'].split(FIXED_MARK)[0] == 'rebuild_p4_graded'],
           'changed_races': [x['race_id'] for x in out if x['replaced']], 'notes': notes,
           'fixed_horse_guard': {'file': str(FIXED_FILE), 'status': fixed_status, 'horses': sorted(fixed_names), 'layers': sorted(fixed_layers),
                                 'instruction': '2027年1月1日 19:20 ユーザー「メムロボブサップは固定で入れといて」', 'applied': fixed_applied}}
    tmp = prod / f'.{OUT_CSV}.tmp{os.getpid()}'
    with open(tmp, 'x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    os.link(tmp, prod / OUT_CSV); tmp.unlink()
    with open(prod / OUT_MAN, 'x', encoding='utf-8') as f: json.dump(man, f, ensure_ascii=False, indent=1)
    res = {'status': 'saved_prod_only' if (why or (graded and not man['replaced_races'])) else 'saved', 'date': D, 'file': str(prod / OUT_CSV), 'rebuild_status': why or 'ok',
                      'graded_races_prod': graded, 'replaced_races': man['replaced_races'], 'changed_races': man['changed_races'],
                      'target_model': target, 'skip_log': skip_log, 'race_skips': race_skips, 'notes': notes,
                      'fixed_horse_applied': [x['race_id'] for x in fixed_applied]}
    if a.copy_data_ro_after: res['data_ro'] = copy_to_data_ro(DN, prod)
    print(json.dumps(res, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:
        print(json.dumps({'status': 'graded_p4_failed_prod_unchanged', 'error': f'{type(e).__name__}: {e}'}, ensure_ascii=False)); sys.exit(0)
