import json,hashlib,shutil,os,datetime
from pathlib import Path
W=Path('/home/workdir/banma-hyo/validations/history_refresh_20261220')
FE=Path('/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend')
B=W/'backup_before'
sha=lambda b: hashlib.sha256(b).hexdigest()
dumps=lambda o:(json.dumps(o,ensure_ascii=False,indent=1)+'\n').encode()
now=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S+09:00')
S=json.loads((B/'src_prediction_snapshot.json').read_text())
old_version=S['meta']['version']; assert old_version=='pred-20261220T064937JST-a24ce6764b09'
N={r['race_id']:r for r in json.loads((W/'refreshed_rows_20_21.json').read_text())['rows']}
assert len(N)==24
# history hashes
models=dict(S['meta']['models'])
for n in ['results_from_pdf.json','y_signals_history.json']:
    models[n]=sha((FE/'src/data'/n).read_bytes())
rows=[]; changed=[]
for r in S['races']:
    rid=r['race_id']
    if rid in N:
        n=dict(N[rid]); n['snapshot_saved_at']=now
        if n.get('snapshot_timing')!='prestart': raise SystemExit('not prestart '+rid)
        ob=(r['selection_meta'].get('box_horses'),r['recommended']); nb=(n['selection_meta'].get('box_horses'),n['recommended'])
        changed.append(rid)
        rows.append(n)
    else:
        rows.append(dict(r))
version='pred-'+now.replace('-','').replace(':','')[:15].replace('T','T')+'JST-'+sha(dumps({'generated':now,'models':models,'rows':rows})).slice if False else None
vid=now[:19].replace('-','').replace(':','')
version='pred-'+vid+'JST-'+sha(dumps({'generated':now,'weather':S['meta']['weather'],'models':models,'engine':S['meta']['engine'],'rows':rows}))[:12]
rows=[{**r,'snapshot_version':version} for r in rows]
note=(f" {now} ≤3歳向け履歴を2026-12-19まで復旧（results_from_pdf.json: 2026-11-01 R11〜2026-12-19 R12 の242R追加, y_signals_history.json: through 2026-12-19, past/races_1775〜1793.json: 2026-11-06〜12-19の出走表追加）し、"
      "12/20-21発走前予想24Rを再生成（≤3歳12RでBOX更新、≥4歳平場11RはBOX不変だが29特徴軸のpast_form変化により推奨/見送りが変わるRあり、12/21 12R重賞はBOX不変）。"
      "履歴は2026-12-19まで（12/20当日の結果・オッズ・人気は不使用）。既存保存行（〜12/14）および12/19事後生成・確定結果は不変（snapshot_versionのみ更新）。前版 "+old_version+" は prediction-history に保存済み。learned_model*.json 不変。")
meta=dict(S['meta']); meta.update({'version':version,'generated_at_asia_tokyo':now,'snapshot_saved_at':now,'models':models,'previous_snapshot_version':old_version,'append_note':S['meta'].get('append_note','')+note})
meta['history_refresh_le3']={'results_from_pdf_through':'2026-12-19','y_signals_history_through':'2026-12-19','past_cards_through':'2026-12-19','refreshed_at_asia_tokyo':now,'point_in_time':'history <= 2026-12-19 only'}
S2={'schema_version':S['schema_version'],'meta':meta,'races':rows}
snap_b=dumps(S2)
rec={'meta':meta,'races':[{k:v for k,v in r.items() if k!='predictions'} for r in rows]}
# confidence projection: recompute settlement fields for replaced rows (same rule as generate_prediction_snapshot.mjs)
C=json.loads((B/'src_confidence-results.json').read_text())
crows=[]
newmap={r['race_id']:r for r in rows}
for c in C['races']:
    rid=c['race_id']
    nr=newmap[rid]
    base={k:v for k,v in c.items() if k in ('result','hit','reference_box_hit','evaluation_status')}
    row={**nr,**base}
    if rid in N:
        res=c['result']
        if res.get('status') not in (None,'missing'): raise SystemExit('unexpected result '+rid)
        hit=None
        row['hit']=hit if (nr['snapshot_timing']=='prestart' and nr['recommended']) else None
        row['reference_box_hit']=hit if (nr['snapshot_timing']!='prestart' or not nr['recommended']) else None
        row['evaluation_status']='postrace_reference' if nr['snapshot_timing']!='prestart' else ('nonrecommended_reference' if not nr['recommended'] else 'pending')
        # keep key order similar to original
        row={k:row[k] for k in c.keys()}
    else:
        row={k:row[k] for k in c.keys()}
    crows.append(row)
cmeta=dict(C['meta']); 
for k in meta: cmeta[k]=meta[k]
C2={**C,'meta':cmeta,'races':crows}
V=json.loads((B/'src_prediction_version.json').read_text())
V2=dict(V); V2.update({'version':version,'generated_at_asia_tokyo':now,'models':models,'previous_snapshot_version':old_version,'snapshot_sha256':sha(snap_b)})
V2['revisions']=list(V.get('revisions',[]))+[{'race_id':rid,'kind':'history_refresh_le3_reprediction','saved_at':now,'version':version,'supersedes_version':old_version} for rid in sorted(N)]
V2['history_refresh_le3']=meta['history_refresh_le3']
out=W/'assembled'; out.mkdir(exist_ok=True)
(out/'prediction-snapshot.json').write_bytes(snap_b)
(out/'recommendations.json').write_bytes(dumps(rec))
(out/'confidence-results.json').write_bytes(dumps(C2))
(out/'prediction-version.json').write_bytes(dumps(V2))
print(version, now, len(rows))
