import json, hashlib, shutil, os
from pathlib import Path
BASE = Path('/home/workdir/banma-hyo/validations/pipeline_deploy_20261228')
F = BASE / 'repo/frontend'
def load(p): return json.loads(Path(p).read_text())
def dump(obj, indent):
    return (json.dumps(obj, indent=indent, ensure_ascii=False) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()

prev_version = load(F/'public/prediction-version.json')['version']
assert prev_version == 'pred-20261221T121345JST-95fa47026efe', prev_version

# 1) archive current version (exact copies)
arc = F/'public/prediction-history'/prev_version
arc.mkdir(exist_ok=True)
for name in ['recommendations.json','confidence-results.json','verified-results.json','feedback-inputs.json','results.json','prediction-snapshot.json','prediction-version.json']:
    src = F/'public'/name
    dst = arc/name
    if dst.exists():
        assert dst.read_bytes() == src.read_bytes(), dst
    else:
        shutil.copyfile(src, dst)

# 2) races_from_pdf: append 12/28 card (existing schema: drop band_prevday / body_weight_source)
races_path = F/'src/data/races_from_pdf.json'
races = load(races_path)
assert not any(r['race_date'] == '2026-12-28' for r in races)
card = load(BASE/'day_weights/races_20261228_with_weights.json')
assert len(card) == 12
new_card = []
for r in card:
    rr = {k: v for k, v in r.items() if k != 'band_prevday'}
    rr['entries'] = []
    for e in r['entries']:
        assert e.get('body_weight') is None, e
        rr['entries'].append({k: v for k, v in e.items() if k != 'body_weight_source'})
    new_card.append(rr)
races_out = races + new_card
races_bytes = dump(races_out, 2)
races_path.write_bytes(races_bytes)

# 3) band_prevday: add 2026-12-28 once
for p in [F/'public/band_prevday.json', F/'src/data/band_prevday.json']:
    b = load(p)
    assert '2026-12-28' not in b['days']
    b['days']['2026-12-28'] = load(BASE/'runs/band_dryrun.json')
    p.write_bytes(dump(b, 1))

# 4) snapshot rows
am = load(BASE/'runs/after_morning.json')
generated = am['generated']
rows_new = am['rows']
assert len(rows_new) == 12 and all(r['race_date'] == '2026-12-28' and r['snapshot_timing'] == 'prestart' for r in rows_new)

snap = load(F/'public/prediction-snapshot.json')
meta = snap['meta']

# weather: add missing days from this morning's forecast (existing days untouched)
wn = load(BASE/'runs/weather_now.json')['daily']
daily = meta['weather']['raw']['daily']
added_days = []
for i, d in enumerate(wn['time']):
    if d in daily['time']:
        continue
    daily['time'].append(d)
    for k in ['precipitation_sum', 'relative_humidity_2m_mean', 'et0_fao_evapotranspiration']:
        daily[k].append(wn[k][i])
    added_days.append(d)
order = sorted(range(len(daily['time'])), key=lambda i: daily['time'][i])
for k in ['time', 'precipitation_sum', 'relative_humidity_2m_mean', 'et0_fao_evapotranspiration']:
    daily[k] = [daily[k][i] for i in order]
meta['weather']['note'] = meta['weather'].get('note', '') + f" 12/28 予想用に Open-Meteo forecast（2026-12-28 05:46 JST 取得）の {', '.join(added_days)} を追加。12/22 以前は旧保存版の値を保持。"

# engine hash (same file list as generate_prediction_snapshot.mjs)
engine_files = ['feedback.js','learnScore.js','learnCore.js','moisture.js','memrobo.js','trio.js','selectionReason.js','calculateSnapshot.js','snapshotPolicy.js','confidenceTable.js','boxSelection.js','cardScoreAge4.js','ySignalsScore.js','ySignalsGate.js']
h = hashlib.sha256()
for n in engine_files:
    h.update((F/'src'/n).read_bytes())
engine_new = h.hexdigest()
engine_old = meta['engine']

models = meta['models']
import subprocess
def node_version(rows_for_hash):
    payload = {'generated': generated, 'weather': meta['weather'], 'models': models, 'engine': engine_new, 'rows': rows_for_hash}
    js = "const c=require('crypto');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const v=JSON.parse(s);const b=Buffer.from(JSON.stringify(v,null,1)+'\\n');process.stdout.write(c.createHash('sha256').update(b).digest('hex'))})"
    out = subprocess.check_output(['node', '-e', js], input=json.dumps(payload, ensure_ascii=False).encode())
    return out.decode()

# Build rows list without version first, hash includes rows stamped with version? generator stamps version AFTER computing hash from rows without snapshot_version.
hash_rows = [dict(r) for r in snap['races']] + [dict(r) for r in rows_new]
for r in hash_rows:
    r.pop('snapshot_version', None)
digest = node_version(hash_rows)
stamp = generated.replace('-', '').replace(':', '').replace('+0900', 'JST')
version = f'pred-{stamp}-{digest[:12]}'
print('version', version, 'engine', engine_old, '->', engine_new, 'added weather days', added_days)

old_rows = []
for r in snap['races']:
    rr = dict(r)
    rr['snapshot_version'] = version
    old_rows.append(rr)
new_rows = []
for r in rows_new:
    rr = dict(r)
    rr['snapshot_version'] = version
    new_rows.append(rr)

note = (f" {generated} after_y_only（当日計量馬体重のみ・前走馬体重フォールバック廃止、長期騎手履歴はY層 p9〔≤3歳〕のみ）を反映し、"
        "12/28 発走前予想12Rを追加（水分は 2026-12-28 05:46 JST 保存の v2 stage1: 1〜5R 2.8%, 6〜12R 2.7%；前日帯 band_prevday L=2.1 12/21 R12公式, P0=2.2mm, yhat=2.171118, rain）。"
        "12/28 の当日馬体重は計量前のため117/117頭が未公表 null（学習平均補完）。12/21 以前の保存行は内容不変（snapshot_version のみ更新）。"
        f"前版 {prev_version} は prediction-history に保存。learned_model*.json・水分ログ不変。")
meta_new = dict(meta)
meta_new['version'] = version
meta_new['generated_at_asia_tokyo'] = generated
meta_new['snapshot_saved_at'] = generated
meta_new['previous_snapshot_version'] = prev_version
meta_new['engine_previous'] = meta.get('engine_previous')
meta_new['engine'] = engine_new
meta_new['source_races_sha256'] = sha(races_bytes)
meta_new['append_note'] = meta.get('append_note', '') + note
meta_new['pipeline_fix_1228'] = {
    'variant': 'after_y_only',
    'body_weight': '当日計量値のみ。未公表・欠損は null（学習平均補完）。前走馬体重フォールバック廃止。12/28 は計量前のため 117/117 頭 null。',
    'jockey_history': 'frontend/src/data/jockey_history.json（through 20261221, 8714R）を Y層 y-signals p9（≤3歳）のみに使用。雨・通常モデルは従来どおり騎手系を定数のまま。',
    'engine_previous': engine_old,
    'engine': engine_new,
    'band_prevday_1228': {'L': 2.1, 'P0_mm': 2.2, 'yhat': 2.171118, 'band': 'rain'},
    'moisture_v2_stage1': {r['race_id']: r['moisture']['v2']['value'] for r in new_rows},
    'added_rows': [r['race_id'] for r in new_rows],
    'saved_at_asia_tokyo': generated,
}
snap_new = {'schema_version': snap['schema_version'], 'meta': meta_new, 'races': old_rows + new_rows}
snap_bytes = dump(snap_new, 1)

rec = load(F/'public/recommendations.json')
rec_old = []
for r in rec['races']:
    rr = dict(r); rr['snapshot_version'] = version; rec_old.append(rr)
rec_new = []
for r in new_rows:
    rr = {k: v for k, v in r.items() if k != 'predictions'}
    rec_new.append(rr)
rec_out = {'meta': meta_new, 'races': rec_old + rec_new}

conf = load(F/'public/confidence-results.json')
conf_old = []
for r in conf['races']:
    rr = dict(r); rr['snapshot_version'] = version; conf_old.append(rr)
conf_new = []
for r in new_rows:
    rr = dict(r)
    rr['result'] = {'status': 'missing', 'finishes': []}
    rr['hit'] = None
    rr['reference_box_hit'] = None
    rr['evaluation_status'] = 'pending' if rr['recommended'] else 'nonrecommended_reference'
    conf_new.append(rr)
conf_out = {'schema_version': conf['schema_version'], 'meta': meta_new, 'races': conf_old + conf_new}

ver = load(F/'public/prediction-version.json')
ver_new = dict(ver)
ver_new['version'] = version
ver_new['generated_at_asia_tokyo'] = generated
ver_new['previous_snapshot_version'] = prev_version
ver_new['snapshot_sha256'] = sha(snap_bytes)
ver_new['engine'] = engine_new
ver_new['pipeline_fix_1228'] = meta_new['pipeline_fix_1228']

for p in [F/'public/prediction-snapshot.json', F/'src/data/prediction_snapshot.json']:
    p.write_bytes(snap_bytes)
for p in [F/'public/recommendations.json', F/'src/data/recommendations.json']:
    p.write_bytes(dump(rec_out, 1))
for p in [F/'public/confidence-results.json', F/'src/data/confidence-results.json']:
    p.write_bytes(dump(conf_out, 1))
for p in [F/'public/prediction-version.json', F/'src/data/prediction_version.json']:
    p.write_bytes(dump(ver_new, 1))
print('snapshot sha', sha(snap_bytes))
print('rows', len(snap_new['races']), 'rec', len(rec_out['races']), 'conf', len(conf_out['races']))
