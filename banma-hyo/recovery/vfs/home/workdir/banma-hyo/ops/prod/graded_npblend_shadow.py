#!/usr/bin/env python3
"""影の記録 shadow_graded_npblend: 本番が重賞と判定したレースだけ、再建 box_p4_graded.csv の NP_blend 行の3頭BOXに差し替える。
重賞以外は本番のまま。レースは見送らない。本番保存・再建ファイルは読むだけ。
NP_blend の行が無い日は保存せず、ops/runs/shadow_graded_npblend/skip_<YYYYMMDD>.jsonl に理由を残して skipped を返す（エラーにしない）。
model 列の照合は graded_p4_apply と同じ（NFKC・小文字・空白除去の部分一致）。対象は環境変数 BANMA_GRADED_SHADOW_MODEL（既定 NP_blend）。
"""
import sys, os, json, pathlib
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, OPS, LAYERS, now, iso, rcsv, wcsv, box, bstr, sha, band, start
import graded_p4_apply as G

KIND = 'shadow_graded_npblend'
SHADOW_MODEL = os.environ.get('BANMA_GRADED_SHADOW_MODEL', 'NP_blend')

def log_skip(c, reason, extra=None):
    d = OPS / 'runs' / KIND
    d.mkdir(parents=True, exist_ok=True)
    rec = {'logged_at': iso(), 'date': c.D, 'mode': c.mode, 'kind': KIND, 'status': 'skipped', 'reason': reason,
           'out_root': str(c.out), 'prod_dir': str(c.prod), 'shadow_model': SHADOW_MODEL, **(extra or {})}
    with open(d / f'skip_{c.DN}.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return {'status': 'skipped', 'reason': reason, 'log': str(d / f'skip_{c.DN}.jsonl'), **(extra or {})}

def save_graded_npblend(c):
    dest = c.out / KIND / c.DN
    if dest.exists():
        return {'status': 'already_saved', 'dir': str(dest)}
    p = G.p4_path(c.DN)
    if not p.is_file():
        return log_skip(c, 'rebuild_p4_graded_missing', {'expected': str(p)})
    t = now()
    eligible = [r for r in c.races if c.mode != 'live' or t < start(c.D, r)]
    if not eligible:
        return {'status': 'all_started_no_save', 'date': c.D}
    psha = sha(p)
    try:
        p4, why, notes, has_model = G.read_p4(p, c.DN)
    except Exception as e:
        return log_skip(c, f'read_error: {type(e).__name__}: {e}', {'expected': str(p)})
    if why:
        return log_skip(c, why, {'expected': str(p)})
    if not has_model:
        return log_skip(c, 'model_column_missing', {'expected': str(p)})
    graded = [r['race_id'] for r in eligible if r.get('layer') == '重賞' or str(r.get('is_grade')) == 'True']
    if graded and not any(G.pick_model(p4, g, SHADOW_MODEL)[0] for g in graded):
        return log_skip(c, 'shadow_model_rows_missing_for_day', {'expected': str(p), 'graded_races_prod': graded,
                        'models_in_file': sorted({x['model'] for v in p4.values() for x in v})})
    rows, race_skips = [], []
    for r in eligible:
        rid = r['race_id']; lay = r['layer']
        if lay not in LAYERS:
            raise RuntimeError(f'{rid}: unknown layer {lay}')
        pb = box(r['box'])
        is_g = lay == '重賞' or str(r.get('is_grade')) == 'True'
        horses = {int(h['umaban']) for h in c.horses.get(rid, [])}
        b, src, qb, qlay, qmodel, reason = pb, '本番', None, '', '', '重賞以外：本番のまま'
        if is_g:
            q, miss = G.pick_model(p4, rid, SHADOW_MODEL)
            if q is None:
                reason = f'{miss}：本番のまま'; race_skips.append({'race_id': rid, 'reason': miss})
            elif q['box'] is None or len(q['box']) != 3 or (horses and not q['box'] <= horses):
                reason = '再建BOXが不正：本番のまま'; race_skips.append({'race_id': rid, 'reason': 'invalid_box'})
            else:
                qb, qlay, qmodel = q['box'], q['layer'], q['model']
                b, src, reason = qb, 'rebuild_npblend', f'重賞：再建 {qmodel}'
        if len(pb) != 3:
            raise RuntimeError(f'{rid}: 本番BOXが不正')
        rows.append({
            'date': c.D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'],
            'race_name': r['race_name'], 'layer': lay, 'prod_graded': int(is_g),
            'moisture_pre_start': r.get('moisture_model_pct', ''), 'moisture_band': band(r.get('moisture_model_pct')),
            'decision': 'BOX変更' if b != pb else '本番3頭BOX',
            'prod_box': bstr(pb), 'box': bstr(b), 'points': 6, 'stake_yen': 600,
            'source': src, 'npblend_box': bstr(qb) if qb else '', 'npblend_model': qmodel, 'npblend_layer': qlay,
            'changed': int(b != pb), 'reason': reason,
        })
    if race_skips:
        log_skip(c, 'shadow_model_row_missing_for_some_races', {'expected': str(p), 'races': race_skips, 'note': '該当レースは本番のまま保存'})
    if sha(p) != psha:
        raise RuntimeError('保存中に再建ファイルが変化した')
    stamp = t.strftime('%Y%m%d_%H%M%S_%f')
    tmp = c.out / KIND / f'.{c.DN}.tmp_{stamp}'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=False)
    from added_shadows_save import commit
    arch = OPS / 'cache' / KIND / c.mode / c.DN
    try:
        meta = {
            'rule': '本番が重賞と判定したレースだけ、再建 box_p4_graded.csv の NP_blend 行の3頭BOXに差し替える。重賞以外・NP_blend 行が無いレースは本番のまま。',
            'role': '影の記録（本番の重賞は P4_basebag+P3rank に差し替え。NP_blend 版を並べて比べる）',
            'shadow_model': SHADOW_MODEL, 'rebuild_file': str(p), 'rebuild_file_sha256': psha,
            'graded_races_prod': graded,
            'npblend_races': sum(x['source'] == 'rebuild_npblend' for x in rows),
            'changed_races': sum(x['changed'] for x in rows), 'race_skips': race_skips, 'notes': notes,
        }
        res = commit(c, KIND, rows, tmp, meta)
        if res.get('status') == 'saved':
            res.update(npblend_races=meta['npblend_races'], changed_races=meta['changed_races'])
        if tmp.exists():
            arch.mkdir(parents=True, exist_ok=True); os.rename(tmp, arch / f'not_saved_{stamp}')
        return res
    except Exception:
        if tmp.exists():
            arch.mkdir(parents=True, exist_ok=True); os.rename(tmp, arch / f'failed_{stamp}')
        raise
