#!/usr/bin/env python3
"""H2減点のみの固定ルールを、無変更のshadow_rule.pyから呼び出して保存する。"""
import sys, os, json, pathlib, subprocess, io, csv
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from added_shadows_save import ROOT, OPS, LAYERS, now, rcsv, wcsv, box, bstr, sha, band, start

H2DIR = ROOT / 'validations/h2_penalty_frozen_20270101_grokbot'
H2KINDS = {'h2_penalty_s050': 0.5, 'h2_penalty_s025': 0.25}
FROZEN_SHA256 = '641cd19a38ccb799dfab49773e6585418592c35897e887467c75449045aec860'
SCRIPT_SHA256 = '3714590c579c921ad649b749a7e4875588aae0603044feecefc203c9074e8671'
HISTORY = ROOT / 'data_dig_lambda2/outputs/a_history_2019_2022_v2.csv'
HISTORY_SHA256 = 'c8de9831eca662d38793d442629a018bb9b4d27f45bce583525a511945379da5'

def exclusive_copy(src, dst):
    with open(dst, 'xb') as f:
        f.write(pathlib.Path(src).read_bytes())
    if sha(src) != sha(dst):
        raise RuntimeError(f'コピー後のsha256が一致しない: {dst}')

def save_h2(c, kind):
    dest = c.out / kind / c.DN
    if dest.exists():
        return {'status': 'already_saved', 'dir': str(dest)}
    t = now()
    eligible = [r for r in c.races if c.mode != 'live' or t < start(c.D, r)]
    if not eligible:
        return {'status': 'all_started_no_save', 'date': c.D}
    checks = {
        H2DIR / 'frozen_rule.json': FROZEN_SHA256,
        H2DIR / 'shadow_rule.py': SCRIPT_SHA256,
        HISTORY: HISTORY_SHA256,
    }
    for p, expected in checks.items():
        if sha(p) != expected:
            raise RuntimeError(f'{p} のsha256が組み込み時と異なる')
    inputs = ['races.csv', 'horses.csv', 'rows.json', 'manifest.json']
    for f in inputs:
        if not (c.prod / f).is_file():
            raise RuntimeError(f'本番保存の入力がない: {c.prod / f}')
    before = {f: sha(c.prod / f) for f in inputs}
    strength = H2KINDS[kind]
    stamp = t.strftime('%Y%m%d_%H%M%S_%f')
    archive = OPS / 'cache/h2_shadows' / c.mode / c.DN / f'{kind}_{stamp}'
    archive.mkdir(parents=True, exist_ok=False)
    cmd = [sys.executable, str(H2DIR / 'shadow_rule.py'), c.D, '--strength', f'{strength:g}',
           '--prod-dir', str(c.prod), '--out', str(archive)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', TZ='Asia/Tokyo')
    p = subprocess.run(cmd, cwd=str(H2DIR), env=env, capture_output=True, text=True, timeout=600)
    with open(archive / 'run.log', 'x', encoding='utf-8') as f:
        f.write(p.stdout + p.stderr)
    if p.returncode:
        raise RuntimeError(f'H2 shadow_rule.py failed: {p.stderr[-2000:]} {p.stdout[-1000:]}')
    rawdir = archive / c.DN / f's{strength:g}'
    meta_doc = json.loads((rawdir / 'boxes.json').read_text(encoding='utf-8'))
    meta = meta_doc['meta']
    if (meta.get('date') != c.D or float(meta['strength']) != strength
        or pathlib.Path(meta['prod_dir']).resolve() != c.prod.resolve()
        or meta.get('frozen_rule_sha256') != FROZEN_SHA256
        or meta.get('history_sha256') != HISTORY_SHA256):
        raise RuntimeError('H2出力の日付・強さ・入力・固定ルールが一致しない')
    if before != {f: sha(c.prod / f) for f in inputs}:
        raise RuntimeError('H2計算中に本番保存の入力が変化した')
    for f in ['races.csv', 'horses.csv', 'rows.json']:
        if meta['prod_files_sha256'].get(f) != before[f]:
            raise RuntimeError(f'H2出力の入力sha256が一致しない: {f}')
    listing = rcsv(rawdir / 'boxes.csv')
    raw = {r['race_id']: r for r in listing}
    if len(listing) != len(raw) or set(raw) != {r['race_id'] for r in c.races}:
        raise RuntimeError('H2出力レースが本番保存と一致しない')

    rows = []
    for r in c.races:
        rid = r['race_id']; q = raw[rid]
        if r['layer'] not in LAYERS or q['layer'] != r['layer'] or q['date'] != c.D:
            raise RuntimeError(f'{rid}: H2出力の日付または層が一致しない')
        pb = box(r['box']); b = box(q['shadow_box'])
        if len(pb) != 3 or box(q['prod_box']) != pb:
            raise RuntimeError(f'{rid}: H2出力が本番BOXと一致しない')
        horses = {int(h['umaban']) for h in c.horses.get(rid, [])}
        if len(b) != 3 or not b <= horses:
            raise RuntimeError(f'{rid}: H2のBOXが不正')
        changed = b != pb
        rows.append({
            'date': c.D, 'race_id': rid, 'race_no': r['race_no'], 'post_time': r['post_time'],
            'race_name': r['race_name'], 'layer': r['layer'],
            'moisture_pre_start': r.get('moisture_model_pct', ''),
            'moisture_band': band(r.get('moisture_model_pct')),
            'decision': 'BOX変更' if changed else '本番3頭BOX',
            'prod_box': bstr(pb), 'box': bstr(b), 'points': 6, 'stake_yen': 600,
            'strength': f'{strength:g}', 'lam': q['lam'],
            'changed': int(changed), 'reproduced_at_s0': q['reproduced_at_s0'],
            'penalized_horses': q['penalized_horses'], 'h2_matched': q['h2_matched'],
            'note': q['note'],
        })

    final_t = now()
    skipped = [r['race_id'] for r in c.races if c.mode == 'live' and final_t >= start(c.D, r)]
    kept = [r for r in rows if r['race_id'] not in skipped]
    if not kept:
        return {'status': 'all_started_no_save', 'skipped_after_start': skipped, 'archive': str(archive)}

    tmp = c.out / kind / f'.{c.DN}.tmp_{stamp}'
    tmp.mkdir(parents=True, exist_ok=False)
    from added_shadows_save import commit
    try:
        keep_ids = {r['race_id'] for r in kept}
        for name in ['boxes.csv', 'horses.csv']:
            if not skipped:
                exclusive_copy(rawdir / name, tmp / name)
            else:
                data = rcsv(rawdir / name)
                with open(rawdir / name, encoding='utf-8-sig', newline='') as f:
                    cols = next(csv.reader(f))
                wcsv(tmp / name, [r for r in data if r['race_id'] in keep_ids], cols)
        if not skipped:
            exclusive_copy(rawdir / 'boxes.json', tmp / 'boxes.json')
        else:
            from added_shadows_save import wjson
            wjson(tmp / 'boxes.json', {
                'meta': {**meta, 'races': len(kept),
                         'changed': sum(r['changed'] for r in kept),
                         'not_reproduced': sum(str(r['reproduced_at_s0']) == '0' for r in kept)},
                'races': [r for r in meta_doc['races'] if r['race_id'] in keep_ids]})
        extra = {
            'strength': strength, 'lam': meta['lam'],
            'rule': 'H2減点のみ固定版。2019〜2021年の走歴による補正を、本番がBOXを決めているスコアへ適用。',
            'role': '固定ルール' if strength == 0.5 else '事後参考の別シャドー',
            'frozen_rule_sha256': FROZEN_SHA256, 'shadow_rule_sha256': SCRIPT_SHA256,
            'history_sha256': HISTORY_SHA256, 'prod_input_sha256': before,
            'source_archive': str(archive), 'command': cmd,
            'changed_races': sum(r['changed'] for r in kept),
            'not_reproduced': sum(str(r['reproduced_at_s0']) == '0' for r in kept),
            'caveat': '係数は研究用基準スコアで学習。reproduced_at_s0=0のレースは参考値。',
        }
        res = commit(c, kind, kept, tmp, extra)
        if res.get('status') == 'saved':
            res.update(changed_races=extra['changed_races'], not_reproduced=extra['not_reproduced'])
        if tmp.exists():
            os.rename(tmp, archive / 'not_saved')
        return res
    except Exception:
        if tmp.exists():
            os.rename(tmp, archive / 'failed')
        raise
