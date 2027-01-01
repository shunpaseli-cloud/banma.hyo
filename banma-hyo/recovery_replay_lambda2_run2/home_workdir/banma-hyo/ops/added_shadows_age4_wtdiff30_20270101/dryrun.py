import subprocess,os,json,sys,csv,shutil,copy,pathlib
sys.dont_write_bytecode=True
P=pathlib.Path
R=P('/home/workdir/banma-hyo');O=R/'ops'
sys.path.insert(0,str(O/'prod'))
import added_shadows_save as S
import added_shadows_settle as T
import age4_wtdiff30_shadow as W
B=R/'shadow_records/_dryrun/added_shadows_age4_wtdiff30_20270101'
B.mkdir(exist_ok=False)
DROOT=B/'backfill'
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TZ='Asia/Tokyo')
logs=[]
def call(args):
 p=subprocess.run([str(x) for x in args],env=env,capture_output=True,text=True,cwd='/tmp')
 logs.append({'cmd':[str(x) for x in args],'rc':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
 if p.returncode or p.stderr: raise RuntimeError(logs[-1])
 return json.loads(p.stdout.splitlines()[-1])

try:
 for attempt in [1,2]:
  for d in ['20261228','20261229','20261230']:
   D=f'{d[:4]}-{d[4:6]}-{d[6:]}'
   prod=R/'shadow_records/prod_backfill_20261228_30/days'/d/'prod'
   args=['python3',O/'prod/added_shadows_save.py','--date',D,'--mode','dryrun','--prod-dir',prod,'--out-root',DROOT]
   if d!='20261228': args+=['--only','wtdiff']
   saved=call(args)
   expected=['graded_conf_filter','rain_slow_4box','h2_penalty_s050','h2_penalty_s025',W.KIND] if d=='20261228' else [W.KIND]
   for k in expected:
    assert saved[k]['status']==('saved' if attempt==1 else 'already_saved'),saved
   prodrows={r['race_id']:r for r in S.rcsv(prod/'races.csv')}
   card={r['race_id']:r for r in json.loads((prod/'inputs/races.json').read_text())}
   rows=S.rcsv(DROOT/W.KIND/d/'races.csv')
   assert len(rows)==12
   for r in rows:
    p=prodrows[r['race_id']]
    vals=[float(e['sled_weight']) for e in card[r['race_id']]['entries']]
    diff=max(vals)-min(vals)
    assert r['layer']==p['layer'] and float(r['sled_spread_kg'])==diff
    skip=p['layer']=='≥4歳平場' and diff>30
    assert int(r['stake_yen'])==(0 if skip else 600)
    assert r['box']==('' if skip else p['box'])
   src=sorted((R/'shadow_records/_dryrun/settle'/d).glob('official_results_*.json'))[-1]
   settled=call(['python3',O/'prod/added_shadows_settle.py','--date',D,'--root',DROOT,'--results',src])
   for k,v in settled['systems'].items():
    assert v['pending']==0
    assert v['ledger_appended']==(12 if attempt==1 else 0),(k,v)

 jan=B/'jan02'
 prod=R/'shadow_records/_dryrun/live_test_20270101/prod/20270102'
 out=call(['python3',O/'prod/added_shadows_save.py','--date','2027-01-02','--mode','dryrun','--prod-dir',prod,'--out-root',jan,'--only','wtdiff'])
 print('jan02',out)
 jr=S.rcsv(jan/W.KIND/'20270102/races.csv')
 skipped=[r for r in jr if r['decision']=='見送り']
 assert [r['race_id'] for r in skipped]==['20270102-R09']
 assert skipped[0]['stake_yen']=='0' and skipped[0]['box']==''

 # 1月2日は未開催。見送り精算の経路だけを、架空の結果を使ってメモリ内で確認する。
 official={}
 for r in jr:
  b=S.box(r['prod_box'])
  official[r['race_id']]={'pays':[(b,1000)],'top3':b,'deadheat':False}
 testrows,pending=T.settle_day('2027-01-02',W.KIND,jr,official)
 for r in testrows:
  if r['race_id']=='20270102-R09':
   assert (r['stake_yen'],r['hit'],r['pay'],r['zero'],r['prod_hit'],r['prod_pay'])==(0,0,0,0,1,1000),r
  else:
   assert (r['stake_yen'],r['hit'],r['pay'])==(600,1,1000),r

 # 境界値と層の確認（メモリ内のみ）
 c=S.Ctx();c.D='2027-01-02';c.prod=prod
 c.races=S.rcsv(prod/'races.csv');c.horses={}
 for h in S.rcsv(prod/'horses.csv'):c.horses.setdefault(h['race_id'],[]).append(h)
 wr,_=W.weight_rows(c)
 equal=[r for r in wr if r['layer']=='≥4歳平場' and r['sled_spread_kg']==30]
 assert equal and all(r['buy']==1 for r in equal)

 # 出力した精算の確認
 ledger=S.rcsv(DROOT/'settle/ledger.csv')
 assert len(ledger)==48+36
 assert len({(r['date'],r['system'],r['race_id']) for r in ledger})==len(ledger)
 ll=S.rcsv(DROOT/'settle/age4_wtdiff30_skip_layer_ledger.csv')
 assert len(ll)==12
 detail=S.rcsv(DROOT/W.KIND/'settle_ledger.csv')
 assert len(detail)==36
 old={r['race_id']:r for r in S.rcsv(R/'shadow_records/_dryrun/settle/ledger.csv') if r['system']=='prod_H_prev_all3'}
 for r in detail:
  p=old[r['race_id']]
  if r['decision']!='見送り':
   for f in ['hit','pay','zero']:assert int(r[f])==int(p[f])
 summary={}
 for layer in ['total']+S.LAYERS:
  x=detail if layer=='total' else [r for r in detail if r['layer']==layer]
  summary[layer]={'shadow':T.agg(x),'prod':T.agg(x,'prod_')}
  print(layer, {k:summary[layer]['shadow'][k] for k in ['races','bet_races','skipped_races','hits','hit_rate_pct','stake_yen','return_yen','roi_pct','zero']})
 moisture={b:T.agg([r for r in detail if r['moisture_band']==b]) for b in sorted({r['moisture_band'] for r in detail})}
 print('moisture',moisture)
 # 参考：12月28〜30日のバックフィルを使い、見送り結算を実際の結果でメモリ内検証。
 # 実際には≥4歳平場で30kg超がないため、別層の参考レースをテスト内だけで変更する。
 prod28=R/'shadow_records/prod_backfill_20261228_30/days/20261229/prod'
 rr=S.rcsv(DROOT/W.KIND/'20261229/races.csv')
 for r in rr:
  if r['race_id'] in ('20261229-R07','20261229-R12'):
   assert float(r['sled_spread_kg'])>30 and r['layer']!='≥4歳平場' and r['stake_yen']=='600'
 S.wjson(O/'added_shadows_age4_wtdiff30_20270101/verification.json',
         {'summary':summary,'moisture':moisture,'jan02':out,'synthetic_skip_settlement_check':'passed','logs':logs})
 print('all checks passed')
finally:
 if not (O/'added_shadows_age4_wtdiff30_20270101/verification.json').exists():
  S.wjson(O/'added_shadows_age4_wtdiff30_20270101/failed_run_log.json',logs)
