#!/usr/bin/env python3
"""層別ハイブリッド layer_hybrid_p4 の影保存。
≤3歳 = 本番アプリの保存BOX、≥4歳平場・重賞 = 並行ベース再建の毎日のBOX
（/home/workdir/banma-v2-rebuild/share_for_lambda/daily_<YYYYMMDD>/box.csv の box_P4_layer_rule）。
再建の daily がまだ無い場合は保存せず、ログだけ残して skipped を返す（エラーにしない）。
レースは見送らない。本番保存・再建ファイルは読むだけ。
"""
import sys, os, json, csv, pathlib
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, OPS, LAYERS, now, iso, rcsv, wcsv, box, bstr, sha, band, start

KIND = 'layer_hybrid_p4'
P4_LAYERS = ('≥4歳平場', '重賞')
SHARE = pathlib.Path(os.environ.get('BANMA_REBUILD_SHARE', '/home/workdir/banma-v2-rebuild/share_for_lambda'))

def daily_path(DN):
    return SHARE / f'daily_{DN}' / 'box.csv'

def log_skip(c, reason, extra=None):
    d = OPS / 'runs' / 'layer_hybrid_p4'
    d.mkdir(parents=True, exist_ok=True)
    rec = {'logged_at': iso(), 'date': c.D, 'mode': c.mode, 'kind': KIND, 'status': 'skipped', 'reason': reason,
           'out_root': str(c.out), 'prod_dir': str(c.prod), **(extra or {})}
    with open(d / f'skip_{c.DN}.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return {'status': 'skipped', 'reason': reason, 'log': str(d / f'skip_{c.DN}.jsonl'), **(extra or {})}

def save_layer_hybrid(c):
    dest = c.out / KIND / c.DN
    if dest.exists():
        return {'status': 'already_saved', 'dir': str(dest)}
    p4p = daily_path(c.DN)
    if not p4p.is_file():
        return log_skip(c, 'rebuild_daily_missing', {'expected': str(p4p)})
    t = now()
    eligible = [r for r in c.races if c.mode != 'live' or t < start(c.D, r)]
    if not eligible:
        return {'status': 'all_started_no_save', 'date': c.D}
    p4sha = sha(p4p)
    p4rows = rcsv(p4p)
    if not p4rows or 'box_P4_layer_rule' not in p4rows[0] or 'rid' not in p4rows[0]:
        raise RuntimeError(f'再建dailyの列が想定と違う: {p4p}')
    p4 = {}
    for q in p4rows:
        if not str(q['rid']).startswith(c.DN):
            raise RuntimeError(f'再建dailyに別の日のレースがある: {q["rid"]}')
        if q['rid'] in p4:
            raise RuntimeError(f'再建dailyにレースの重複: {q["rid"]}')
        p4[q['rid']] = q
    prod_ids = {r['race_id'] for r in c.races}
    if set(p4) != prod_ids:
        return log_skip(c, 'rebuild_daily_race_mismatch',
                        {'expected': str(p4p), 'only_prod': sorted(prod_ids - set(p4)), 'only_rebuild': sorted(set(p4) - prod_ids)})
    rows = []
    for r in c.races:
        rid = r['race_id']; lay = r['layer']
        if lay not in LAYERS:
            raise RuntimeError(f'{rid}: unknown layer {lay}')
        pb = box(r['box'])
        qb = box(p4[rid]['box_P4_layer_rule'])
        horses = {int(h['umaban']) for h in c.horses.get(rid, [])}
        if len(pb) != 3 or len(qb) != 3 or not qb <= horses:
            raise RuntimeError(f'{rid}: BOXが不正')
        use_p4 = lay in P4_LAYERS
        b = qb if use_p4 else pb
        rows.append({
            'date': c.D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'],
            'race_name': r['race_name'], 'layer': lay,
            'moisture_pre_start': r.get('moisture_model_pct', ''),
            'moisture_band': band(r.get('moisture_model_pct')),
            'decision': 'BOX変更' if b != pb else '本番3頭BOX',
            'prod_box': bstr(pb), 'box': bstr(b), 'points': 6, 'stake_yen': 600,
            'source': 'P4' if use_p4 else '本番',
            'p4_box': bstr(qb), 'p4_layer': p4[rid].get('layer', ''),
            'layer_agree': int(p4[rid].get('layer', '') == lay),
            'changed': int(b != pb),
        })
    final_t = now()
    skipped = [x['race_id'] for x in rows if c.mode == 'live' and final_t >= start(c.D, x)]
    kept = [x for x in rows if x['race_id'] not in skipped]
    if not kept:
        return {'status': 'all_started_no_save', 'skipped_after_start': skipped}
    if sha(p4p) != p4sha:
        raise RuntimeError('保存中に再建dailyが変化した')
    stamp = t.strftime('%Y%m%d_%H%M%S_%f')
    tmp = c.out / KIND / f'.{c.DN}.tmp_{stamp}'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=False)
    from added_shadows_save import commit
    try:
        wcsv(tmp / 'boxes.csv', kept)
        meta = {
            'rule': '層別ハイブリッド: ≤3歳は本番アプリの保存BOX、≥4歳平場と重賞は再建の毎日のBOX（box_P4_layer_rule）。層は本番保存の層を使う。',
            'role': '影の記録（検証では前向き割り当てで再現せず、観察用）',
            'rebuild_daily': str(p4p), 'rebuild_daily_sha256': p4sha,
            'p4_races': sum(x['source'] == 'P4' for x in kept),
            'changed_races': sum(x['changed'] for x in kept),
            'layer_disagree': sum(1 - x['layer_agree'] for x in kept),
            'caveat': '検証基準は H_prev_all3 で、本番アプリの予想とは上位3頭の組が約52%しか一致しない。再建の毎日のBOXは固定候補（全層 NP_blend）。',
        }
        res = commit(c, KIND, kept, tmp, meta)
        if res.get('status') == 'saved':
            res.update(p4_races=meta['p4_races'], changed_races=meta['changed_races'], layer_disagree=meta['layer_disagree'])
        if tmp.exists():
            arch = OPS / 'cache' / 'layer_hybrid_p4' / c.mode / c.DN
            arch.mkdir(parents=True, exist_ok=True)
            os.rename(tmp, arch / f'not_saved_{stamp}')
        return res
    except Exception:
        if tmp.exists():
            arch = OPS / 'cache' / 'layer_hybrid_p4' / c.mode / c.DN
            arch.mkdir(parents=True, exist_ok=True)
            os.rename(tmp, arch / f'failed_{stamp}')
        raise
