#!/usr/bin/env python3
"""ばん馬表 公開データへの BOX 差し替え（重賞P4・雨帯合議・確定形など共通）。復旧版 2027-01-01 再実装。

発走前の保存版 snapshot のうち指定レースの BOX（tickets / selection_meta.top3 / box_horses）だけを差し替え、
自信度・推奨・軸・スコアは変えない。全行の snapshot_version を新版に更新し、旧版は
public/prediction-history/<旧版>/ に保存する。書き込み先は --repo の作業ツリーだけ（push はしない）。

使い方:
  python3 apply_box_override.py --repo /workspace/banma-hyo/app/frontend --overrides overrides.json [--generated ISO] [--version ID] [--dry-run]
overrides.json:
  {"meta_key": "kakutei_20270102", "meta_value": {...}, "append_note": "…",
   "race_meta_key": "kakutei", "races": {"20270102-R03": {"box": [9,4,8], "race_meta": {...},
   "comment_append": " 【…】", "editorial": "…"}}}
"""
import argparse, hashlib, json, pathlib, shutil, sys
from datetime import datetime, timezone, timedelta

JST = timezone(timedelta(hours=9))
ARCHIVE = ['recommendations.json', 'confidence-results.json', 'verified-results.json', 'feedback-inputs.json',
           'results.json', 'prediction-snapshot.json', 'prediction-version.json']
PAIRS = [('prediction-snapshot.json', 'prediction_snapshot.json'), ('prediction-version.json', 'prediction_version.json'),
         ('recommendations.json', 'recommendations.json'), ('confidence-results.json', 'confidence-results.json')]
PROTECTED = {'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
             'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
             'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}

def dump1(o): return (json.dumps(o, ensure_ascii=False, indent=1) + '\n').encode()
def dump2(o): return (json.dumps(o, ensure_ascii=False, indent=2) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()

def check_protected(repo):
    for n, h in PROTECTED.items():
        got = sha((repo / 'src/data' / n).read_bytes())
        if got != h: raise SystemExit(f'保護ファイルのハッシュ不一致: {n} {got}')

def tickets(a, b, c): return [[a, b, c], [a, c, b], [b, a, c], [b, c, a], [c, a, b], [c, b, a]]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True); ap.add_argument('--overrides', required=True)
    ap.add_argument('--generated'); ap.add_argument('--version'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    repo = pathlib.Path(a.repo); ov = json.loads(pathlib.Path(a.overrides).read_text())
    check_protected(repo)
    data = repo / 'src/data'; pub = repo / 'public'
    snap = json.loads((data / 'prediction_snapshot.json').read_text())
    pv = json.loads((data / 'prediction_version.json').read_text())
    conf = json.loads((data / 'confidence-results.json').read_text())
    prev = snap['meta']['version']
    gen = a.generated or datetime.now(JST).replace(microsecond=0).isoformat()
    rows = {r['race_id']: r for r in snap['races']}
    changed = []
    for rid, o in ov['races'].items():
        r = rows.get(rid)
        if r is None: raise SystemExit(f'snapshot に無いレース: {rid}')
        if r.get('snapshot_timing') != 'prestart': raise SystemExit(f'発走前保存でない行は差し替えない: {rid}')
        sm = r['selection_meta']; preds = {h['horse_id'].rsplit('-', 1)[1]: h for h in r['predictions']}
        old = [t['umaban'] for t in sm['top3']]
        box = o.get('box')
        if box and list(box) != old:
            if len(set(box)) != 3: raise SystemExit(f'BOXは3頭: {rid} {box}')
            top3 = []
            for u in box:
                h = preds.get(f'{int(u):02d}')
                if h is None: raise SystemExit(f'出走表に無い馬番: {rid} {u}')
                top3.append({'umaban': int(u), 'name': h['name'], 'score': h['score'], 'past_form': round(h['past_form'], 4)})
            sm['top3'] = top3
            sm['box_horses'] = [f"{t['umaban']}番{t['name']}" for t in top3]
            r['tickets'] = tickets(*[int(u) for u in box])
            if r.get('selection_comment') and 'old_box_text' in o and 'new_box_text' in o:
                r['selection_comment'] = r['selection_comment'].replace(o['old_box_text'], o['new_box_text'])
            changed.append({'race_id': rid, 'old': old, 'new': [int(u) for u in box]})
        if 'selection_comment' in o: r['selection_comment'] = o['selection_comment']
        elif o.get('comment_append'): r['selection_comment'] = (r.get('selection_comment') or '') + o['comment_append']
        if ov.get('race_meta_key') and 'race_meta' in o: sm[ov['race_meta_key']] = o['race_meta']
        r['selection_meta'] = sm
    # 新版
    meta = snap['meta']
    meta['previous_snapshot_version'] = prev
    meta['generated_at_asia_tokyo'] = gen; meta['snapshot_saved_at'] = gen
    if ov.get('append_note'): meta['append_note'] = (meta.get('append_note') or '') + ' ' + gen + ' ' + ov['append_note']
    mv = dict(ov.get('meta_value') or {}); mv.setdefault('changed', changed); mv.setdefault('supersedes_version', prev)
    if ov.get('meta_key'): meta[ov['meta_key']] = mv
    stamp = gen[:19].replace('-', '').replace(':', '')
    version = a.version or ('pred-' + stamp + 'JST-' + sha(dump1(snap))[:12])
    meta['version'] = version
    for r in snap['races']: r['snapshot_version'] = version
    snap_b = dump1(snap)
    rec = {'meta': meta, 'races': [{k: v for k, v in r.items() if k != 'predictions'} for r in snap['races']]}
    # 結果の突合は既存の投影行を保持し、予想側の列だけ新しい行で上書き（差し替えは未発走のレースのみ）
    proj = {r['race_id']: r for r in conf['races']}
    new_conf_rows = []
    for r in snap['races']:
        p = proj.get(r['race_id'])
        if p is None: raise SystemExit(f'confidence-results に無い行: {r["race_id"]}')
        if r['race_id'] in ov['races'] and (p.get('result') or {}).get('status') == 'final':
            raise SystemExit(f'結果確定済みのレースは差し替えない: {r["race_id"]}')
        keep = ('result', 'hit', 'reference_box_hit', 'evaluation_status')
        row = {k: (p[k] if (k in keep or k not in r) else r[k]) for k in p}  # 既存行のキー順を保つ
        for k, v in r.items():
            if k not in row: row[k] = v
        new_conf_rows.append(row)
    conf_new = {'schema_version': conf.get('schema_version', 2), 'meta': meta, 'races': new_conf_rows}
    pv['version'] = version; pv['generated_at_asia_tokyo'] = gen; pv['previous_snapshot_version'] = prev
    if ov.get('meta_key'): pv[ov['meta_key']] = mv
    pv['snapshot_sha256'] = sha(snap_b)
    outs = {'prediction-snapshot.json': snap_b, 'prediction-version.json': dump1(pv),
            'recommendations.json': dump1(rec), 'confidence-results.json': dump1(conf_new)}
    summary = {'previous': prev, 'version': version, 'generated': gen, 'changed': changed, 'dry_run': a.dry_run}
    if a.dry_run:
        print(json.dumps(summary, ensure_ascii=False)); return summary
    hist = pub / 'prediction-history' / prev
    if hist.exists(): raise SystemExit(f'履歴フォルダが既にある（上書きしない）: {hist}')
    hist.mkdir(parents=True)
    for n in ARCHIVE:
        if (pub / n).exists(): shutil.copyfile(pub / n, hist / n)
    for pubn, srcn in PAIRS:
        (pub / pubn).write_bytes(outs[pubn]); (data / srcn).write_bytes(outs[pubn])
    eds = {rid: o['editorial'] for rid, o in ov['races'].items() if o.get('editorial')}
    if eds:
        ep = data / 'editorial_comments.json'; e = json.loads(ep.read_text()); e.update(eds); ep.write_bytes(dump2(e))
    check_protected(repo)
    print(json.dumps(summary, ensure_ascii=False)); return summary

if __name__ == '__main__':
    main()
