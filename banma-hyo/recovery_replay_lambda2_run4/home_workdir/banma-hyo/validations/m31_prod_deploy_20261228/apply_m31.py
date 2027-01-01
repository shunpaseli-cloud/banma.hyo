import json, hashlib, shutil, subprocess
from pathlib import Path
BASE = Path('/home/workdir/banma-hyo/validations/m31_prod_deploy_20261228')
F = Path('/home/workdir/banma-hyo/validations/prev_weight_prod_deploy_20261228/repo/frontend')
def load(p): return json.loads(Path(p).read_text())
def dump(obj, indent): return (json.dumps(obj, indent=indent, ensure_ascii=False) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()

OLD = 'pred-20261228T115118JST-be1ef454feaf'
prev_version = load(F/'public/prediction-version.json')['version']
assert prev_version == OLD, prev_version

arc = F/'public/prediction-history'/prev_version
arc.mkdir(exist_ok=True)
for name in ['recommendations.json','confidence-results.json','verified-results.json','feedback-inputs.json','results.json','prediction-snapshot.json','prediction-version.json']:
    src = F/'public'/name
    dst = arc/name
    if dst.exists():
        assert dst.read_bytes() == src.read_bytes(), dst
    else:
        shutil.copyfile(src, dst)

new = load(BASE/'runs/repro_measured31.json')
generated = new['generated']
rows_new = {r['race_id']: r for r in new['rows']}
assert len(rows_new) == 12 and all(r['race_date'] == '2026-12-28' and r['snapshot_timing'] == 'prestart' for r in rows_new.values())
for r in rows_new.values():
    m = r['moisture']
    assert m['measured_pct'] == 3.1 and m['model_selection_pct'] == 3.1 and m['source'] == 'race_input_measured', m
    assert r['model']['which'] == 'rain' and r['model']['moist'] == 3.1, r['model']

snap = load(F/'public/prediction-snapshot.json')
meta = snap['meta']

engine_files = ['feedback.js','learnScore.js','learnCore.js','moisture.js','memrobo.js','trio.js','selectionReason.js','calculateSnapshot.js','snapshotPolicy.js','confidenceTable.js','boxSelection.js','cardScoreAge4.js','ySignalsScore.js','ySignalsGate.js']
h = hashlib.sha256()
for n in engine_files:
    h.update((F/'src'/n).read_bytes())
engine_new = h.hexdigest()
engine_old = meta['engine']
assert engine_new == engine_old, (engine_new, engine_old)

def replace_rows(rows, drop_predictions=False):
    out = []
    replaced = 0
    for r in rows:
        if r['race_date'] == '2026-12-28':
            nr = dict(rows_new[r['race_id']])
            if drop_predictions:
                nr.pop('predictions', None)
            out.append(nr)
            replaced += 1
        else:
            out.append(dict(r))
    assert replaced == 12, replaced
    return out

snap_rows = replace_rows(snap['races'])
hash_rows = [dict(r) for r in snap_rows]
for r in hash_rows:
    r.pop('snapshot_version', None)
payload = {'generated': generated, 'weather': meta['weather'], 'models': meta['models'], 'engine': engine_new, 'rows': hash_rows}
js = "const c=require('crypto');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const v=JSON.parse(s);const b=Buffer.from(JSON.stringify(v,null,1)+'\\n');process.stdout.write(c.createHash('sha256').update(b).digest('hex'))})"
digest = subprocess.check_output(['node', '-e', js], input=json.dumps(payload, ensure_ascii=False).encode()).decode()
stamp = generated.replace('-', '').replace(':', '').replace('+0900', 'JST').replace('+09:00', 'JST')
version = f'pred-{stamp}-{digest[:12]}'
print('version', version, 'engine', engine_new)

for r in snap_rows:
    r['snapshot_version'] = version

def box(r):
    ps = sorted(r['predictions'], key=lambda p: p['pred_rank'])
    return '-'.join(str(int(p['horse_id'].split('-')[-1])) for p in ps[:3])
boxes = {rid: box(r) for rid, r in sorted(rows_new.items())}
recs = [rid[-3:] for rid, r in sorted(rows_new.items()) if r['recommended']]

note = (f" {generated} 12/28 馬場水分3.1%（実測扱い）で発走前予想12Rを再計算：全12R track_moisture=3.1"
        "（measured_pct 3.1, model_selection_pct 3.1, source race_input_measured, model.which rain）。"
        "前走公式馬体重（prev_official）仕様・after_y_only・エンジンは前版のまま不変。保護モデルは再学習せず重み不変。"
        "気象入力は前版 11:51 生成と同じ weather_now_0546。"
        "買い目変更: 1R 9-1-5→9-1-7, 2R 8-4-6→4-7-5, 3R 9-2-8→8-2-6, 4R 7-6-5→7-8-6, 5R 2-3-7→2-5-1, 6R 7-5-6→6-1-5, 8R 9-6-3→9-6-2。7R・9R〜12R は不変。"
        "推奨は 5R・9R の2レース（3R は推奨→見送り）。"
        f"12/21 以前の保存行は内容不変（snapshot_version のみ更新）。前版 {prev_version} は prediction-history に保存。learned_model*.json・水分ログ不変。")
meta_new = dict(meta)
meta_new['version'] = version
meta_new['generated_at_asia_tokyo'] = generated
meta_new['snapshot_saved_at'] = generated
meta_new['previous_snapshot_version'] = prev_version
meta_new['engine'] = engine_new
meta_new['append_note'] = meta.get('append_note', '') + note
audit = load(BASE/'runs/repro_measured31_audit.json')
meta_new['measured_moisture_31_1228'] = {
    'track_moisture': 3.1,
    'source': 'race_input_measured',
    'model_which': 'rain',
    'body_weight': meta['prev_body_weight_1228']['body_weight'],
    'coverage_1228': {'horses': len(audit), 'prev_official': sum(1 for a in audit if a['body_weight_source'] == 'prev_official'), 'null': sum(1 for a in audit if a['body_weight_source'] != 'prev_official')},
    'boxes': boxes,
    'recommended': recs,
    'engine': engine_new,
    'supersedes_version': prev_version,
    'saved_at_asia_tokyo': generated,
}
snap_new = {'schema_version': snap['schema_version'], 'meta': meta_new, 'races': snap_rows}
snap_bytes = dump(snap_new, 1)

rec = load(F/'public/recommendations.json')
rec_rows = replace_rows(rec['races'], drop_predictions=True)
for r in rec_rows:
    r['snapshot_version'] = version
rec_out = {'meta': meta_new, 'races': rec_rows}

conf = load(F/'public/confidence-results.json')
conf_rows = []
replaced = 0
for r in conf['races']:
    if r['race_date'] == '2026-12-28':
        nr = dict(rows_new[r['race_id']])
        nr['result'] = {'status': 'missing', 'finishes': []}
        nr['hit'] = None
        nr['reference_box_hit'] = None
        nr['evaluation_status'] = 'pending' if nr['recommended'] else 'nonrecommended_reference'
        conf_rows.append(nr)
        replaced += 1
    else:
        conf_rows.append(dict(r))
assert replaced == 12
for r in conf_rows:
    r['snapshot_version'] = version
conf_out = {'schema_version': conf['schema_version'], 'meta': meta_new, 'races': conf_rows}

ver = load(F/'public/prediction-version.json')
ver_new = dict(ver)
ver_new['version'] = version
ver_new['generated_at_asia_tokyo'] = generated
ver_new['previous_snapshot_version'] = prev_version
ver_new['snapshot_sha256'] = sha(snap_bytes)
ver_new['engine'] = engine_new
ver_new['measured_moisture_31_1228'] = meta_new['measured_moisture_31_1228']

for p in [F/'public/prediction-snapshot.json', F/'src/data/prediction_snapshot.json']:
    p.write_bytes(snap_bytes)
for p in [F/'public/recommendations.json', F/'src/data/recommendations.json']:
    p.write_bytes(dump(rec_out, 1))
for p in [F/'public/confidence-results.json', F/'src/data/confidence-results.json']:
    p.write_bytes(dump(conf_out, 1))
for p in [F/'public/prediction-version.json', F/'src/data/prediction_version.json']:
    p.write_bytes(dump(ver_new, 1))
print('snapshot sha', sha(snap_bytes))
print('boxes', boxes)
print('recommended', recs)
print('coverage', meta_new['measured_moisture_31_1228']['coverage_1228'])
print('archive', sorted(p.name for p in arc.iterdir()))
