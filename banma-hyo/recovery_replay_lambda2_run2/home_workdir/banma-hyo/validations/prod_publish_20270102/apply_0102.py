#!/usr/bin/env python3
"""2027-01-02 本番予想の公開（発走前・前日生成）。apply_1228.py / apply_prevbw.py と同じ形。
入力: shadow_records/prod_preview_20270102/prod/20270102/rows.json（本番 calculateRows の出力、水分 v2 stage1 前日時点）
重賞差し替え: 8R のみ 再建 box_p4_graded.csv の P4_basebag+P3rank 行（5-3-4）。自信度・推奨は差し替え前の本番のまま。
"""
import json, hashlib, shutil, subprocess, csv
from pathlib import Path
PV = Path('/home/workdir/banma-hyo/shadow_records/prod_preview_20270102')
F = Path('/home/workdir/banma-hyo/validations/prod_publish_20270102/repo/frontend')
D = '2027-01-02'
def load(p): return json.loads(Path(p).read_text())
def dump(obj, indent): return (json.dumps(obj, indent=indent, ensure_ascii=False) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()

OLD = 'pred-20261228T125738JST-4ea8b8324121'
prev_version = load(F/'public/prediction-version.json')['version']
assert prev_version == OLD, prev_version

# 1) 前版を prediction-history に丸ごと保存
arc = F/'public/prediction-history'/prev_version
arc.mkdir(exist_ok=True)
for name in ['recommendations.json','confidence-results.json','verified-results.json','feedback-inputs.json','results.json','prediction-snapshot.json','prediction-version.json']:
    src = F/'public'/name; dst = arc/name
    if dst.exists(): assert dst.read_bytes() == src.read_bytes(), dst
    else: shutil.copyfile(src, dst)

new = load(PV/'prod/20270102/rows.json')
generated = new['generated']
rows = [dict(r) for r in new['rows']]
assert len(rows) == 12 and all(r['race_date'] == D and r['snapshot_timing'] == 'prestart' for r in rows)

# 2) 重賞の差し替え（8R のみ）
P4FILE = Path('/home/workdir/banma-v2-rebuild/share_for_lambda/daily_20270102/box_p4_graded.csv')
p4sha = sha(P4FILE.read_bytes())
p4 = [q for q in csv.DictReader(open(P4FILE, encoding='utf-8-sig')) if q['model'] == 'P4_basebag+P3rank']
assert len(p4) == 1 and p4[0]['rid'] == '20270102-R08', p4
newbox = [int(p4[0]['umaban1']), int(p4[0]['umaban2']), int(p4[0]['umaban3'])]
assert newbox == [5, 3, 4]
graded_log = []
for r in rows:
    sm = r['selection_meta']
    orig = [h['umaban'] for h in sm['top3']]
    if r['race_id'] != '20270102-R08':
        graded_log.append({'race_id': r['race_id'], 'box': '-'.join(map(str, sorted(orig))), 'prod_orig_box': '-'.join(map(str, sorted(orig))), 'box_source': 'prod',
                           'reason': '重賞以外：本番のまま' if not sm.get('is_grade') else '本番は重賞判定だが再建ファイルに行が無い（名称に「ばんえい記念」を含む平場）：本番のまま'})
        continue
    assert orig == [5, 4, 6], orig
    rec_before, conf_before = r['recommended'], r['confidence']
    byu = {int(p['horse_id'][-2:]): p for p in r['predictions']}
    r4 = lambda x: None if x is None else round(float(x), 4)
    sm = dict(sm)
    sm['top3'] = [{'umaban': u, 'name': byu[u]['name'], 'score': r4(byu[u]['score']), 'past_form': r4(byu[u].get('past_form'))} for u in newbox]
    sm['box_horses'] = [f"{u}番{byu[u]['name']}" for u in newbox]
    sm['graded_replacement'] = {'applied': True, 'source': 'rebuild_p4_graded', 'model': 'P4_basebag+P3rank', 'file': str(P4FILE), 'file_sha256': p4sha,
                                'train_end': p4[0]['train_end'], 'prod_orig_top3': orig, 'new_top3': newbox,
                                'decision': '2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」、16:12 本番の重賞は P4_basebag+P3rank',
                                'note': 'BOXの3頭だけを差し替え。自信度・推奨・軸は差し替え前の本番の値のまま'}
    r['selection_meta'] = sm
    a, b, c = newbox
    r['tickets'] = [[a, b, c], [a, c, b], [b, a, c], [b, c, a], [c, a, b], [c, b, a]]
    oldtxt = '5番メムロボブサップ−4番クリスタルコルド−6番コウテイ'
    r['selection_comment'] = r['selection_comment'].replace(oldtxt, '5番メムロボブサップ−3番タカラキングダム−4番クリスタルコルド') + \
        ' 【重賞差し替え】BOXは再建モデル（P4_basebag+P3rank）の5番・3番・4番に差し替え（差し替え前の本番BOXは5番・4番・6番）。自信度・推奨は差し替え前の本番の値。'
    assert r['recommended'] == rec_before and r['confidence'] == conf_before
    graded_log.append({'race_id': r['race_id'], 'box': '3-4-5', 'prod_orig_box': '4-5-6', 'box_source': 'rebuild_p4_graded', 'reason': '重賞：再建 P4_basebag+P3rank に差し替え'})
rows_new = {r['race_id']: r for r in rows}

snap = load(F/'public/prediction-snapshot.json')
meta = snap['meta']
assert not any(r['race_date'] == D for r in snap['races'])
engine_files = ['feedback.js','learnScore.js','learnCore.js','moisture.js','memrobo.js','trio.js','selectionReason.js','calculateSnapshot.js','snapshotPolicy.js','confidenceTable.js','boxSelection.js','cardScoreAge4.js','ySignalsScore.js','ySignalsGate.js']
h = hashlib.sha256()
for n in engine_files: h.update((F/'src'/n).read_bytes())
engine_new = h.hexdigest(); engine_old = meta['engine']

old_rows = [dict(r) for r in snap['races']]
new_rows = [rows_new[k] for k in sorted(rows_new)]
all_rows = old_rows + new_rows
hash_rows = [dict(r) for r in all_rows]
for r in hash_rows: r.pop('snapshot_version', None)
payload = {'generated': generated, 'weather': meta['weather'], 'models': meta['models'], 'engine': engine_new, 'rows': hash_rows}
js = "const c=require('crypto');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const v=JSON.parse(s);const b=Buffer.from(JSON.stringify(v,null,1)+'\\n');process.stdout.write(c.createHash('sha256').update(b).digest('hex'))})"
digest = subprocess.check_output(['node', '-e', js], input=json.dumps(payload, ensure_ascii=False).encode()).decode()
stamp = generated.replace('-', '').replace(':', '').replace('+0900', 'JST')
version = f'pred-{stamp}-{digest[:12]}'
print('version', version, 'engine', engine_old, '->', engine_new)
for r in all_rows: r['snapshot_version'] = version

mv = {rid: r['moisture'].get('v2') for rid, r in rows_new.items()}
note = (f" {generated} 2027-01-02 発走前予想12Rを前日に生成して追加（本番 calculateRows、main 2db7272、保護モデル3ファイル不変）。"
        "水分は moisture_v2.py stage1 の前日時点予測（2027-01-01 18:54 JST、moisture-v2-m7-20261117）: 1〜7R 2.8%, 8〜12R 2.7%。マスターの水分ログには未保存（翌朝9時の朝の回で正式に保存される）。"
        "馬体重は前走公式馬体重、当日馬体重・オッズ・人気は不使用。重賞8R帯広記念のみBOXを再建モデル P4_basebag+P3rank の3-4-5に差し替え（差し替え前 4-5-6、自信度・推奨は差し替え前のまま）。"
        "12R「ばんえい記念まであと78日」は平場のため差し替えなし。"
        f"既存の保存行は内容不変（snapshot_version のみ更新）。前版 {prev_version} は prediction-history に保存。learned_model*.json・水分ログ不変。")
meta_new = dict(meta)
meta_new['version'] = version
meta_new['generated_at_asia_tokyo'] = generated
meta_new['snapshot_saved_at'] = generated
meta_new['previous_snapshot_version'] = prev_version
meta_new['engine_previous'] = engine_old
meta_new['engine'] = engine_new
meta_new['append_note'] = meta.get('append_note', '') + note
meta_new['prod_20270102'] = {
    'source': str(PV/'prod/20270102'), 'generated_at_engine': generated,
    'moisture_v2_effective': mv,
    'moisture_source': 'moisture_v2.py stage1（前日時点、作業用コピーのログに保存: shadow_records/prod_preview_20270102/moisture/log_copy.json）',
    'graded_replacement': graded_log,
    'replaced_race': '20270102-R08', 'rebuild_file_sha256': p4sha,
    'added_rows': sorted(rows_new), 'supersedes_version': prev_version, 'saved_at_asia_tokyo': generated,
}
snap_new = {'schema_version': snap['schema_version'], 'meta': meta_new, 'races': all_rows}
snap_bytes = dump(snap_new, 1)

rec = load(F/'public/recommendations.json')
assert not any(r['race_date'] == D for r in rec['races'])
rec_rows = [dict(r, snapshot_version=version) for r in rec['races']] + [dict({k: v for k, v in r.items() if k != 'predictions'}) for r in new_rows]
rec_out = {'meta': meta_new, 'races': rec_rows}

conf = load(F/'public/confidence-results.json')
assert not any(r['race_date'] == D for r in conf['races'])
conf_new = []
for r in new_rows:
    rr = dict(r); rr['result'] = {'status': 'missing', 'finishes': []}; rr['hit'] = None; rr['reference_box_hit'] = None
    rr['evaluation_status'] = 'pending' if rr['recommended'] else 'nonrecommended_reference'
    conf_new.append(rr)
conf_rows = [dict(r, snapshot_version=version) for r in conf['races']] + conf_new
conf_out = {'schema_version': conf['schema_version'], 'meta': meta_new, 'races': conf_rows}

ver = load(F/'public/prediction-version.json')
ver_new = dict(ver)
ver_new['version'] = version
ver_new['generated_at_asia_tokyo'] = generated
ver_new['previous_snapshot_version'] = prev_version
ver_new['snapshot_sha256'] = sha(snap_bytes)
ver_new['engine'] = engine_new
ver_new['prod_20270102'] = meta_new['prod_20270102']

for p in [F/'public/prediction-snapshot.json', F/'src/data/prediction_snapshot.json']: p.write_bytes(snap_bytes)
for p in [F/'public/recommendations.json', F/'src/data/recommendations.json']: p.write_bytes(dump(rec_out, 1))
for p in [F/'public/confidence-results.json', F/'src/data/confidence-results.json']: p.write_bytes(dump(conf_out, 1))
for p in [F/'public/prediction-version.json', F/'src/data/prediction_version.json']: p.write_bytes(dump(ver_new, 1))

# コメント（手書き、発走前データのみ）
ed_p = F/'src/data/editorial_comments.json'
ed = load(ed_p); add = load(PV/'editorial_comments_20270102.json')
assert not (set(ed) & set(add)); ed.update(add)
ed_p.write_text(json.dumps(ed, ensure_ascii=False, indent=2) + '\n')

# 差し替え記録（プレビュー側、新規ファイルのみ）
gp = PV/'prod/20270102/graded_p4_boxes_publish.csv'
if not gp.exists():
    with open(gp, 'x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(graded_log[0].keys())); w.writeheader(); w.writerows(graded_log)
print('snapshot sha', sha(snap_bytes))
print('rows', len(all_rows), 'rec', len(rec_rows), 'conf', len(conf_rows))
print(json.dumps({'version': version}))
