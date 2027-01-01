#!/usr/bin/env python3
"""1月2日の公開版を雨帯合議の新しい決め方で作り直す（2027年1月1日 19:37 ユーザー承認「本番に反映して」）。
apply_0102.py と同じ形。BOXが替わったレースだけ selection_meta.top3 / box_horses / tickets / selection_comment を差し替え、
selection_meta.consensus_rain に印と由来を入れる。自信度・推奨・軸・予測スコアは本番のまま。前版は prediction-history に保存。"""
import json, hashlib, shutil, subprocess, csv
from datetime import datetime, timezone, timedelta
from pathlib import Path
JST = timezone(timedelta(hours=9))
W = Path('/home/workdir/banma-hyo/validations/consensus_rain_prod_20270101')
F = W / 'publish/repo/frontend'
D = '2027-01-02'
BOXES = W.parent.parent / 'shadow_records/_dryrun/consensus_rain_20270101/jan02_preview/consensus_rain_prod/20270102/consensus_rain_boxes.csv'
COMMENTS = W / 'editorial_comments_20270102_consensus.json'
def load(p): return json.loads(Path(p).read_text())
def dump(o, indent): return (json.dumps(o, indent=indent, ensure_ascii=False) + '\n').encode()
def sha(b): return hashlib.sha256(b).hexdigest()
OLD = 'pred-20270101T185529JST-7c23736c6416'
prev_version = load(F / 'public/prediction-version.json')['version']; assert prev_version == OLD, prev_version
arc = F / 'public/prediction-history' / prev_version; arc.mkdir(exist_ok=True)
for name in ['recommendations.json', 'confidence-results.json', 'verified-results.json', 'feedback-inputs.json', 'results.json', 'prediction-snapshot.json', 'prediction-version.json']:
    src = F / 'public' / name; dst = arc / name
    if not src.exists(): continue
    if dst.exists(): assert dst.read_bytes() == src.read_bytes(), dst
    else: shutil.copyfile(src, dst)
B = {r['race_id']: r for r in csv.DictReader(open(BOXES, encoding='utf-8-sig'))}
boxsha = sha(BOXES.read_bytes())
generated = datetime.now(JST).replace(microsecond=0).isoformat()
snap = load(F / 'public/prediction-snapshot.json')
byid = {r['race_id']: r for r in snap['races'] if r['race_date'] == D}
assert len(byid) == 12
changes = []
def top3_of(r): return [int(h['umaban']) for h in r['selection_meta']['top3']]
def modify(r, predictions):
    rid = r['race_id']; b = B[rid]
    cur = top3_of(r)
    assert sorted(cur) == sorted(int(x) for x in b['cur_box'].split('-')), (rid, cur, b['cur_box'])
    sm = dict(r['selection_meta'])
    info = {'rule': '重賞以外で朝の水分が雨帯（1.8以上3.0未満）のレースは合議BOX R1（本番アプリと再建の順位の和）', 'moisture_pct': float(b['moisture_pct']),
            'rain_band': bool(int(b['rain_band'])), 'layer': b['layer'], 'box_source': b['box_source'], 'changed': bool(int(b['changed'])),
            'prod_app_box_order': cur, 'applied_at': generated, 'decision': '2027年1月1日 19:37 ユーザー承認「本番に反映して」',
            'rollback': '反映開始日からの累積で、今の本番のやり方（影 shadow_current_prod）を的中数と回収率の両方で下回ったら翌朝から戻す（BOXが替わったレース10R以上で判定）',
            'boxes_file_sha256': boxsha}
    if not int(b['changed']):
        sm['consensus_rain'] = dict(info, mark=None); r['selection_meta'] = sm; return
    new = [int(x) for x in b['r1_order'].split('-')]
    byu = {int(p['horse_id'][-2:]): p for p in predictions}
    r4 = lambda x: None if x is None else round(float(x), 4)
    sm['top3'] = [{'umaban': u, 'name': byu[u]['name'], 'score': r4(byu[u]['score']), 'past_form': r4(byu[u].get('past_form'))} for u in new]
    sm['box_horses'] = [f"{u}番{byu[u]['name']}" for u in new]
    sm['consensus_rain'] = dict(info, mark='雨帯合議BOX', new_box_order=new)
    r['selection_meta'] = sm
    a, b2, c = new
    r['tickets'] = [[a, b2, c], [a, c, b2], [b2, a, c], [b2, c, a], [c, a, b2], [c, b2, a]]
    oldtxt = '−'.join(f"{u}番{byu[u]['name']}" for u in cur); newtxt = '−'.join(f"{u}番{byu[u]['name']}" for u in new)
    t = r['selection_comment']; assert oldtxt in t, (rid, oldtxt)
    r['selection_comment'] = t.replace(oldtxt, newtxt) + f" 【雨帯合議BOX】朝の水分{b['moisture_pct']}%が雨帯のため、BOXを合議BOX（本番アプリと再建モデルの順位の和）の{'・'.join(f'{u}番' for u in new)}に差し替え（本番アプリのBOXは{'・'.join(f'{u}番' for u in cur)}）。自信度・推奨・軸は本番アプリの値。"
    changes.append({'race_id': rid, 'old': cur, 'new': new})
preds = {rid: r['predictions'] for rid, r in byid.items()}
for rid, r in byid.items(): modify(r, preds[rid])
assert [c['race_id'][-3:] for c in changes] == ['R03', 'R04', 'R06', 'R07', 'R09', 'R11'], changes
new_by = {rid: r for rid, r in byid.items()}
meta = snap['meta']
engine_files = ['feedback.js','learnScore.js','learnCore.js','moisture.js','memrobo.js','trio.js','selectionReason.js','calculateSnapshot.js','snapshotPolicy.js','confidenceTable.js','boxSelection.js','cardScoreAge4.js','ySignalsScore.js','ySignalsGate.js']
h = hashlib.sha256()
for n in engine_files: h.update((F / 'src' / n).read_bytes())
engine = h.hexdigest(); assert engine == meta['engine'], 'engine changed'
all_rows = [new_by.get(r['race_id'], r) if r['race_date'] == D else r for r in snap['races']]
hash_rows = [dict(r) for r in all_rows]
for r in hash_rows: r.pop('snapshot_version', None)
payload = {'generated': generated, 'weather': meta['weather'], 'models': meta['models'], 'engine': engine, 'rows': hash_rows}
js = "const c=require('crypto');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const v=JSON.parse(s);const b=Buffer.from(JSON.stringify(v,null,1)+'\\n');process.stdout.write(c.createHash('sha256').update(b).digest('hex'))})"
digest = subprocess.check_output(['node', '-e', js], input=json.dumps(payload, ensure_ascii=False).encode()).decode()
version = f"pred-{generated.replace('-', '').replace(':', '').replace('+0900', 'JST')}-{digest[:12]}"
for r in all_rows: r['snapshot_version'] = version
note = (f" {generated} 2027-01-02 の12Rを雨帯合議で作り直し（2027年1月1日 19:37 ユーザー承認「本番に反映して」）。重賞以外で水分が雨帯（1.8以上3.0未満）のレースは"
        "合議BOX R1（本番アプリの順位＋再建 NP_blend の順位の和、同点は本番順位・馬番）。水分は前日時点予測 2.7〜2.8%で全レース雨帯。BOX変更は3R・4R・6R・7R・9R・11R、"
        "重賞8Rは再建P4＋固定馬ガードのまま、1R・2R・5R・10R・12Rは合議でも同じBOX。自信度・推奨・軸・スコアは本番のまま。コラムはBOXが替わった6Rを書き直し。"
        f"前版 {prev_version} は prediction-history に保存。learned_model*.json・水分ログ不変。")
meta_new = dict(meta, version=version, generated_at_asia_tokyo=generated, snapshot_saved_at=generated, previous_snapshot_version=prev_version,
                append_note=meta.get('append_note', '') + note)
meta_new['consensus_rain_20270102'] = {'boxes_file': str(BOXES), 'boxes_file_sha256': boxsha, 'changed': changes, 'supersedes_version': prev_version,
                                       'config': 'ops/prod/consensus_rain_prod.json', 'report': 'validations/consensus_rain_prod_20270101/report.md'}
snap_bytes = dump({'schema_version': snap['schema_version'], 'meta': meta_new, 'races': all_rows}, 1)
def redo(name):
    o = load(F / 'public' / name); rows = []
    for r in o['races']:
        r = dict(r, snapshot_version=version)
        if r['race_date'] == D:
            n = new_by[r['race_id']]
            for k in ('selection_meta', 'tickets', 'selection_comment'): r[k] = n[k]
        rows.append(r)
    out = dict(o, meta=meta_new, races=rows); return out
rec_out = redo('recommendations.json'); conf_out = redo('confidence-results.json')
ver = load(F / 'public/prediction-version.json')
ver_new = dict(ver, version=version, generated_at_asia_tokyo=generated, previous_snapshot_version=prev_version, snapshot_sha256=sha(snap_bytes), engine=engine)
ver_new['consensus_rain_20270102'] = meta_new['consensus_rain_20270102']
for p in [F / 'public/prediction-snapshot.json', F / 'src/data/prediction_snapshot.json']: p.write_bytes(snap_bytes)
for p in [F / 'public/recommendations.json', F / 'src/data/recommendations.json']: p.write_bytes(dump(rec_out, 1))
for p in [F / 'public/confidence-results.json', F / 'src/data/confidence-results.json']: p.write_bytes(dump(conf_out, 1))
for p in [F / 'public/prediction-version.json', F / 'src/data/prediction_version.json']: p.write_bytes(dump(ver_new, 1))
ed_p = F / 'src/data/editorial_comments.json'; ed = load(ed_p); add = load(COMMENTS)
old = {k: ed.get(k) for k in add}; assert all(old.values())
(W / 'editorial_comments_20270102_before.json').write_text(json.dumps(old, ensure_ascii=False, indent=2) + '\n') if not (W / 'editorial_comments_20270102_before.json').exists() else None
ed.update(add); ed_p.write_text(json.dumps(ed, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'version': version, 'generated': generated, 'changes': changes, 'snapshot_sha256': sha(snap_bytes)}, ensure_ascii=False))
