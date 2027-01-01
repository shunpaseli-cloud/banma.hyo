import json,hashlib,datetime,shutil
from pathlib import Path
W=Path('/home/workdir/banma-hyo/validations/moisture_latest_20261221')
FE=Path('/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend')
B=W/'backup_before'
sha=lambda b: hashlib.sha256(b).hexdigest()
dumps=lambda o:(json.dumps(o,ensure_ascii=False,indent=1)+'\n').encode()
now=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S+09:00')
S=json.loads((B/'public_prediction-snapshot.json').read_text())
assert dumps(S)==(B/'public_prediction-snapshot.json').read_bytes(), 'serialization differs'
old_version=S['meta']['version']; assert old_version=='pred-20261220T204124JST-0557f7fed39e'
log=json.loads((W/'moisture_log_copy.json').read_text())
assert sha((W/'moisture_log_copy.json').read_bytes()).startswith('43005057')
N={r['race_id']:r for r in json.loads((W/'recalc_variants.json').read_text())['v2_1221only'] if r['race_date']=='2026-12-21'}
assert len(N)==12
for rid,n in N.items():
    e=log['races'][rid]['v2']['effective']
    assert n['moisture']['source']=='moisture_v2' and n['moisture']['v2']['value']==e['value'] and n['moisture']['model_selection_pct']==e['value'], rid
    assert n['scheduled_start_at']>now, 'already started '+rid
models=dict(S['meta']['models'])
rows=[]
for r in S['races']:
    rid=r['race_id']
    if rid in N:
        n=dict(N[rid]); n['snapshot_saved_at']=now
        assert n['snapshot_timing']=='prestart'
        rows.append(n)
    else:
        rows.append(dict(r))
vid=now[:19].replace('-','').replace(':','')
version='pred-'+vid+'JST-'+sha(dumps({'generated':now,'weather':S['meta']['weather'],'models':models,'engine':S['meta']['engine'],'rows':rows}))[:12]
rows=[{**r,'snapshot_version':version} for r in rows]
note=(f" {now} 12/21 の未発走12Rのみ、今朝08:54 JST保存の水分ログ v2 effective（stage1: 1〜6R 2.3%, 7〜12R 2.2%）で再判定。"
      "水分値: 1〜6R 2.2%→2.3%、7〜12R 2.2%のまま（source captured_weather→moisture_v2）。BOX・推奨（2R, 8R, 12R）・本番スコア・自信度は全12R不変。"
      "前日帯ゲート band_prevday（yhat=1.84472, rain）は据え置き。12/20以前の保存行は内容不変（snapshot_version のみ更新）。前版 "+old_version+" は prediction-history に保存。learned_model*.json・水分ログ不変。")
meta=dict(S['meta']); meta.update({'version':version,'generated_at_asia_tokyo':now,'snapshot_saved_at':now,'previous_snapshot_version':old_version,'append_note':S['meta'].get('append_note','')+note})
meta['moisture_latest_1221']={'moisture_log_sha256':sha((W/'moisture_log_copy.json').read_bytes()),'source':'moisture_prediction_log.json races[*].v2.effective (stage1, saved 2026-12-21T08:54:11+09:00)','values':{rid:N[rid]['moisture']['model_selection_pct'] for rid in sorted(N)},'band_gate':'band_prevday unchanged (yhat=1.84472 rain)','replaced_rows':'2026-12-21 only (all prestart at '+now+')','refreshed_at_asia_tokyo':now}
S2={'schema_version':S['schema_version'],'meta':meta,'races':rows}
snap_b=dumps(S2)
rec={'meta':meta,'races':[{k:v for k,v in r.items() if k!='predictions'} for r in rows]}
R0=json.loads((B/'public_recommendations.json').read_text()); assert dumps(R0)==(B/'public_recommendations.json').read_bytes()
C=json.loads((B/'public_confidence-results.json').read_text()); assert dumps(C)==(B/'public_confidence-results.json').read_bytes()
newmap={r['race_id']:r for r in rows}
crows=[]
for c in C['races']:
    rid=c['race_id']
    if rid in N:
        nr=newmap[rid]
        base={k:c[k] for k in ('result','hit','reference_box_hit','evaluation_status')}
        assert c['result'].get('status') in (None,'missing'), rid
        row={**nr,**base}
        row['hit']=None; row['reference_box_hit']=None
        row['evaluation_status']='nonrecommended_reference' if not nr['recommended'] else 'pending'
        row={k:row[k] for k in c.keys()}
        crows.append(row)
    else:
        crows.append({**c,'snapshot_version':version})
cmeta=dict(C['meta'])
for k in meta: cmeta[k]=meta[k]
C2={**C,'meta':cmeta,'races':crows}
V=json.loads((B/'public_prediction-version.json').read_text()); assert dumps(V)==(B/'public_prediction-version.json').read_bytes()
V2=dict(V); V2.update({'version':version,'generated_at_asia_tokyo':now,'previous_snapshot_version':old_version,'snapshot_sha256':sha(snap_b)})
V2['revisions']=list(V.get('revisions',[]))+[{'race_id':rid,'kind':'moisture_latest_1221_reprediction','saved_at':now,'version':version,'supersedes_version':old_version} for rid in sorted(N)]
V2['moisture_latest_1221']=meta['moisture_latest_1221']
out=W/'assembled'; out.mkdir(exist_ok=True)
(out/'prediction-snapshot.json').write_bytes(snap_b)
(out/'recommendations.json').write_bytes(dumps(rec))
(out/'confidence-results.json').write_bytes(dumps(C2))
(out/'prediction-version.json').write_bytes(dumps(V2))
# archive of previous version
A=W/'archive'/old_version; A.mkdir(parents=True,exist_ok=True)
for f in ['confidence-results.json','feedback-inputs.json','prediction-snapshot.json','prediction-version.json','recommendations.json','results.json','verified-results.json']:
    shutil.copy2(B/('public_'+f), A/f)
print(version, now)
