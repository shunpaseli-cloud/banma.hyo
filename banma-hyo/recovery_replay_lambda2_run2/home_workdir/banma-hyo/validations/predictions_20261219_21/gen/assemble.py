import json, hashlib, os, shutil
W='/home/workdir/banma-hyo/validations/predictions_20261219_21'
R='/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend'
OUT=W+'/assembled'; os.makedirs(OUT,exist_ok=True)
def sha(b): return hashlib.sha256(b).hexdigest()
def dump1(o): return (json.dumps(o,ensure_ascii=False,indent=1)+'\n').encode()
def dump2(o): return (json.dumps(o,ensure_ascii=False,indent=2)+'\n').encode()
rd=lambda p: json.load(open(p))
gen=rd(W+'/gen/rows_prevday19.json')
rows=gen['rows']; now=gen['now']
assert len(rows)==36 and all(r['prediction_status']=='available' for r in rows)
old=rd(R+'/src/data/prediction_snapshot.json'); ptr=rd(R+'/src/data/prediction_version.json')
assert not any(r['race_date']>='2026-12-19' for r in old['races'])
# races_from_pdf
base=rd(R+'/src/data/races_from_pdf.json')
add=[]
for d in ('2026-12-19','2026-12-20','2026-12-21'): add+=rd(W+f'/cards/races_entries_{d}.json')
newraces=base+add
races_bytes=dump2(newraces)
# weather
raw=rd(W+'/gen/weather_1219_prevday.json')
od=old['meta']['weather']['raw']['daily']
weather=dict(old['meta']['weather'])
weather.update(retrieved_at=now, raw=raw, raw_sha256=sha(dump1(raw)),
  note=(old['meta']['weather'].get('note') or '')+' 12/20-21 予想用に Open-Meteo forecast（2026-12-20 04:21 JST 取得、past_days=8, forecast_days=3）の 12/16 以降を追加。12/19 は前日発行予報（previous-runs previous_day1）で置換。12/15 以前は旧保存版の値を保持。')
models=dict(old['meta']['models'])
version='pred-'+now.replace('-','').replace(':','').replace('+09:00','JST')+'-'+sha(dump1(dict(now=now,rows=[r['race_id'] for r in rows if r['race_date']>='2026-12-20'])))[:12]
new20=[r for r in rows if r['race_date'] in ('2026-12-20','2026-12-21')]
for r in new20: assert r['snapshot_timing']=='prestart', r['race_id']
new20=[dict(r, snapshot_version=version) for r in new20]
allrows=[dict(r, snapshot_version=version) for r in old['races']]+new20
bands=rd(W+'/band/bands_final.json')
meta=dict(old['meta'])
meta.update(version=version, generated_at_asia_tokyo=now, snapshot_saved_at=now, previous_snapshot_version=old['meta']['version'], source_races_sha256=sha(races_bytes), weather=weather,
  append_note=(old['meta'].get('append_note') or '')+f' {now} 12/20-21 発走前予想 24R を追加（SEL_PICK: ≥4歳平場は 2026-12-19 から age4-elo-r5-h50。ただし同梱履歴 2026-11-30 以降の出走による age4_elo_history_gap で ≥4歳平場は 29特徴へフォールバック）。12/19 は発走前保存が無いため事後生成として posthoc/posthoc_2026-12-19.json に別保存。既存 {len(old["races"])} 行は再生成せず不変（snapshot_version のみ更新）。',
  band_prevday_1219_21={d:{k:bands[d].get(k) for k in ('L','L_date','P0_mm','yhat','band','status','reason')} for d in bands})
snap=dict(schema_version=old['schema_version'], meta=meta, races=allrows)
snap_bytes=dump1(snap)
recs=dict(meta=meta, races=[{k:v for k,v in r.items() if k!='predictions'} for r in allrows])
# confidence projection
ver=rd(W+'/results/verified_results_after.json')
def projection(snapshot, results):
    out=[]
    for row in snapshot['races']:
        res=results['races'].get(row['race_id']) or {'status':'missing','finishes':[]}
        # settlement
        hit=None
        if res.get('status')=='final' and res.get('payouts',{}).get('trifecta'):
            tk={tuple(t) for t in row['tickets']}
            hit=any(tuple(p['combo']) in tk for p in res['payouts']['trifecta'])
        o=dict(row); o['result']=res
        o['hit']=hit if (row['snapshot_timing']=='prestart' and row['recommended']) else None
        o['reference_box_hit']=hit if (row['snapshot_timing']!='prestart' or not row['recommended']) else None
        o['evaluation_status']='postrace_reference' if row['snapshot_timing']!='prestart' else ('nonrecommended_reference' if not row['recommended'] else ('pending' if hit is None else 'evaluated'))
        out.append(o)
    return dict(schema_version=2, meta=snapshot['meta'], races=out)
# verify projection reproduces existing confidence-results for old rows when old verified used
oldconf=rd(R+'/public/confidence-results.json')
oldver=rd(R+'/src/data/verified_results.json')
chk=projection(old, oldver)
mism=[(a['race_id'],k) for a,b in zip(chk['races'],oldconf['races']) for k in ('result','hit','reference_box_hit','evaluation_status') if a.get(k)!=b.get(k)]
print('projection check mismatches', len(mism), mism[:5], 'meta eq', chk['meta']==oldconf['meta'], len(oldconf['races']))
conf=projection(snap, ver)
pointer=dict(ptr); pointer.update(version=version, generated_at_asia_tokyo=now, previous_snapshot_version=old['meta']['version'], snapshot_sha256=sha(snap_bytes))
# posthoc 12/19
ph_rows=[r for r in rows if r['race_date']=='2026-12-19']
phv='posthoc-20261219-'+sha(json.dumps([dict(id=r['race_id'],top3=r['selection_meta'].get('top3'),c=r['confidence'],rec=r['recommended']) for r in ph_rows]).encode()).slice(0,12) if hasattr(str,'slice') else None
