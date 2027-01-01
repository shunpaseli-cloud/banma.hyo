#!/usr/bin/env python3
"""1月2日の公開版を静的H（B または C）のBOXで作り直す。apply_0102_consensus.py（雨帯合議版）と同じ形。
BOXが替わったレースだけ selection_meta.top3 / box_horses / tickets / selection_comment を差し替え、selection_meta.h_static に印と由来を入れる。
自信度・推奨・軸の表示・予測スコアは本番のまま。コラムは comments_<V>.json（COMMENT_BRIEF.md の型、材料パック 20270102 で照合、303〜329字）に差し替える。
前版は prediction-history に保存。learned_model*.json・水分ログには触れない。
usage: apply_h_static_0102.py --variant B|C --frontend DIR --boxes h_static_boxes.csv [--expect-prev VERSION]
"""
import json, hashlib, shutil, subprocess, csv, argparse, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
JST = timezone(timedelta(hours=9)); HERE = Path(__file__).resolve().parent; D = '2027-01-02'
ap = argparse.ArgumentParser(); ap.add_argument('--variant', required=True, choices=['B', 'C']); ap.add_argument('--frontend', required=True); ap.add_argument('--boxes', required=True)
ap.add_argument('--expect-prev', default='pred-20270101T194536JST-65f585763a18')
a = ap.parse_args(); V = a.variant; F = Path(a.frontend); BOXES = Path(a.boxes); COMMENTS = HERE / f'comments_{V}.json'
def load(p): return json.loads(Path(p).read_text())
def dump(o, indent): return (json.dumps(o, indent=indent, ensure_ascii=False) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()
prev_version = load(F / 'public/prediction-version.json')['version']
if prev_version != a.expect_prev: sys.exit(f'公開中の版が想定と違う: {prev_version}（想定 {a.expect_prev}）。誰かが先に公開した可能性があるので止める')
arc = F / 'public/prediction-history' / prev_version; arc.mkdir(exist_ok=True)
for name in ['recommendations.json', 'confidence-results.json', 'verified-results.json', 'feedback-inputs.json', 'results.json', 'prediction-snapshot.json', 'prediction-version.json']:
    src = F / 'public' / name; dst = arc / name
    if not src.exists(): continue
    if dst.exists(): assert dst.read_bytes() == src.read_bytes(), dst
    else: shutil.copyfile(src, dst)
Bx = {r['race_id']: r for r in csv.DictReader(open(BOXES, encoding='utf-8-sig'))}; boxsha = sha(BOXES.read_bytes())
assert len(Bx) == 12 and all(Bx[r].get(f'box_{V}') for r in Bx), 'h_static_boxes.csv に12R分の box_%s が無い' % V
CM = load(COMMENTS)
generated = datetime.now(JST).replace(microsecond=0).isoformat()
snap = load(F / 'public/prediction-snapshot.json')
byid = {r['race_id']: r for r in snap['races'] if r['race_date'] == D}; assert len(byid) == 12
def top3_of(r): return [int(h['umaban']) for h in r['selection_meta']['top3']]
changes = []
RULE = {'B': '静的H土台（11月7日凍結の≤3歳リッジ、≥4歳平場はO_H50＋class_up）。乾（朝の水分1.8未満）はF1、雨帯（1.8以上3.0未満）は合議R1（静的Hの順位＋再建NP_blendの順位の和）、重（3.0以上）は静的H。重賞は再建P4＋固定馬ガードのまま',
        'C': '静的H土台（11月7日凍結の≤3歳リッジ、≥4歳平場はO_H50＋class_up）。乾（朝の水分1.8未満）はF1、それ以外は静的Hの上位3頭。重賞は再建P4＋固定馬ガードのまま'}[V]
for rid, r in byid.items():
    b = Bx[rid]; cur = top3_of(r); new_set = sorted(int(x) for x in b[f'box_{V}'].split('-'))
    assert sorted(cur) == sorted(int(x) for x in b['cur_box'].split('-')), (rid, cur, b['cur_box'])
    sm = dict(r['selection_meta'])
    info = {'variant': V, 'rule': RULE, 'moisture_pct': float(b['moisture_pct']) if b.get('moisture_pct') else None, 'band': b.get('band'), 'layer': b['layer'],
            'box_source': b.get(f'src_{V}'), 'changed': sorted(cur) != new_set, 'previous_box_order': cur, 'applied_at': generated, 'boxes_file_sha256': boxsha}
    if sorted(cur) == new_set:
        sm['h_static'] = dict(info, mark=None); r['selection_meta'] = sm; continue
    new = [int(x) for x in b[f'order_{V}'].split('-')]; assert sorted(new) == new_set
    byu = {int(p['horse_id'][-2:]): p for p in r['predictions']}
    r4 = lambda x: None if x is None else round(float(x), 4)
    sm['top3'] = [{'umaban': u, 'name': byu[u]['name'], 'score': r4(byu[u]['score']), 'past_form': r4(byu[u].get('past_form'))} for u in new]
    sm['box_horses'] = [f"{u}番{byu[u]['name']}" for u in new]
    sm['h_static'] = dict(info, mark={'B': '静的H×合議BOX', 'C': '静的HのBOX'}[V], new_box_order=new)
    r['selection_meta'] = sm
    x, y, z = new; r['tickets'] = [[x, y, z], [x, z, y], [y, x, z], [y, z, x], [z, x, y], [z, y, x]]
    oldtxt = '−'.join(f"{u}番{byu[u]['name']}" for u in cur); newtxt = '−'.join(f"{u}番{byu[u]['name']}" for u in new)
    t = r['selection_comment']; assert oldtxt in t, (rid, oldtxt)
    r['selection_comment'] = t.replace(oldtxt, newtxt) + f" 【{sm['h_static']['mark']}】BOXを{'・'.join(f'{u}番' for u in new)}に差し替え（{RULE}）。自信度・推奨は本番のまま。"
    assert rid in CM, f'{rid} のコラムが comments_{V}.json に無い'
    changes.append({'race_id': rid, 'old': cur, 'new': new})
assert sorted(c['race_id'] for c in changes) == sorted(CM), ('コラムを用意したレースとBOXが替わるレースが一致しない', [c['race_id'] for c in changes], sorted(CM))
meta = snap['meta']
engine_files = ['feedback.js','learnScore.js','learnCore.js','moisture.js','memrobo.js','trio.js','selectionReason.js','calculateSnapshot.js','snapshotPolicy.js','confidenceTable.js','boxSelection.js','cardScoreAge4.js','ySignalsScore.js','ySignalsGate.js']
h = hashlib.sha256()
for n in engine_files: h.update((F / 'src' / n).read_bytes())
engine = h.hexdigest(); assert engine == meta['engine'], 'engine changed'
all_rows = [byid.get(r['race_id'], r) if r['race_date'] == D else r for r in snap['races']]
hash_rows = [dict(r) for r in all_rows]
for r in hash_rows: r.pop('snapshot_version', None)
payload = {'generated': generated, 'weather': meta['weather'], 'models': meta['models'], 'engine': engine, 'rows': hash_rows}
js = "const c=require('crypto');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const v=JSON.parse(s);const b=Buffer.from(JSON.stringify(v,null,1)+'\\n');process.stdout.write(c.createHash('sha256').update(b).digest('hex'))})"
digest = subprocess.check_output(['node', '-e', js], input=json.dumps(payload, ensure_ascii=False).encode()).decode()
version = f"pred-{generated.replace('-', '').replace(':', '').replace('+0900', 'JST')}-{digest[:12]}"
for r in all_rows: r['snapshot_version'] = version
chg = '・'.join(c['race_id'][-3:].lstrip('R0').lstrip('R') + 'R' for c in changes)
note = (f" {generated} 2027-01-02 の12Rを静的H（案{V}）で作り直し（ユーザー選択）。{RULE}。BOX変更は{chg}。自信度・推奨・軸・スコアは本番のまま。"
        f"コラムはBOXが替わったレースを書き直し。前版 {prev_version} は prediction-history に保存。learned_model*.json・水分ログ不変。")
key = f'h_static_20270102'
meta_new = dict(meta, version=version, generated_at_asia_tokyo=generated, snapshot_saved_at=generated, previous_snapshot_version=prev_version, append_note=meta.get('append_note', '') + note)
meta_new[key] = {'variant': V, 'boxes_file': str(BOXES), 'boxes_file_sha256': boxsha, 'changed': changes, 'supersedes_version': prev_version, 'config': 'ops/prod/h_static_prod.json'}
snap_bytes = dump({'schema_version': snap['schema_version'], 'meta': meta_new, 'races': all_rows}, 1)
def redo(name):
    o = load(F / 'public' / name); rows = []
    for r in o['races']:
        r = dict(r, snapshot_version=version)
        if r['race_date'] == D:
            n = byid[r['race_id']]
            for k in ('selection_meta', 'tickets', 'selection_comment'): r[k] = n[k]
        rows.append(r)
    return dict(o, meta=meta_new, races=rows)
rec_out = redo('recommendations.json'); conf_out = redo('confidence-results.json')
ver = load(F / 'public/prediction-version.json')
ver_new = dict(ver, version=version, generated_at_asia_tokyo=generated, previous_snapshot_version=prev_version, snapshot_sha256=sha(snap_bytes), engine=engine); ver_new[key] = meta_new[key]
for p in [F / 'public/prediction-snapshot.json', F / 'src/data/prediction_snapshot.json']: p.write_bytes(snap_bytes)
for p in [F / 'public/recommendations.json', F / 'src/data/recommendations.json']: p.write_bytes(dump(rec_out, 1))
for p in [F / 'public/confidence-results.json', F / 'src/data/confidence-results.json']: p.write_bytes(dump(conf_out, 1))
for p in [F / 'public/prediction-version.json', F / 'src/data/prediction_version.json']: p.write_bytes(dump(ver_new, 1))
ed_p = F / 'src/data/editorial_comments.json'; ed = load(ed_p)
before = {k: ed.get(k) for k in list(CM) + [r for r in byid]}
out_dir = Path(a.boxes).parent if False else HERE / f'runs'; out_dir.mkdir(exist_ok=True)
(out_dir / f'editorial_before_{V}_{generated[11:19].replace(":", "")}.json').write_text(json.dumps(before, ensure_ascii=False, indent=2) + '\n')
ed.update(CM)
if V == 'B':   # 合議の説明を静的H土台に合わせる（BOXは変わらない雨帯の合議レース）
    for rid in byid:
        if rid not in CM and isinstance(ed.get(rid), str) and '本番と再建の2モデル' in ed[rid]: ed[rid] = ed[rid].replace('本番と再建の2モデル', '静的Hと再建の2モデル')
ed_p.write_text(json.dumps(ed, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'version': version, 'previous': prev_version, 'generated': generated, 'variant': V, 'changes': changes, 'snapshot_sha256': sha(snap_bytes)}, ensure_ascii=False))
