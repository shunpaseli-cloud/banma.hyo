import sys, os, json, subprocess, pathlib, shutil, traceback
sys.dont_write_bytecode=True
R=pathlib.Path('/home/workdir/banma-hyo')
O=R/'ops/added_shadows_h2lam1_20270101'
DROOT=R/'shadow_records/_dryrun/added_shadows_h2lam1_20270101'
DROOT.mkdir(exist_ok=False)
sys.path.insert(0,str(R/'ops/prod'))
import added_shadows_settle as T
from added_shadows_save import rcsv, sha, wjson
K='h2_lam1_s050'
DEFAULT=['rain_slow_4box','h2_penalty_s050','h2_penalty_s025',K]
DATES=['20261228','20261229','20261230']
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TZ='Asia/Tokyo',BANMA_PUBLISH='0')
logs=[]; save_rc=[]
def call(args):
 p=subprocess.run([sys.executable]+[str(a) for a in args],env=env,capture_output=True,text=True)
 try: data=json.loads(p.stdout.strip().splitlines()[-1])
 except Exception: data=None
 logs.append({'args':[str(a) for a in args],'rc':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
 print(p.returncode,p.stdout.strip(),p.stderr[-1500:],flush=True)
 return p,data
def saved_snap():
 out={}
 for k in DEFAULT:
  for d in DATES:
   folder=DROOT/k/d
   if folder.exists():
    for p in folder.rglob('*'):
     if p.is_file(): out[str(p.relative_to(DROOT))]=sha(p)
 return out
def ledgers():
 out={}
 paths=[DROOT/'settle/ledger.csv',DROOT/'settle/h2_layer_ledger.csv']+[DROOT/k/'settle_ledger.csv' for k in DEFAULT]
 for p in paths:
  if p.exists():out[str(p.relative_to(DROOT))]=sha(p)
 return out
try:
 # Seed a new dryrun ledger with previous dryrun settlements to verify appending preserves existing rows.
 prev=R/'shadow_records/_dryrun/added_shadows_h2_20270101/backfill/settle'
 (DROOT/'settle').mkdir()
 for name in ['ledger.csv','h2_layer_ledger.csv']:
  with open(DROOT/'settle'/name,'xb') as f:f.write((prev/name).read_bytes())
 seed={name:(DROOT/'settle'/name).read_bytes() for name in ['ledger.csv','h2_layer_ledger.csv']}
 for d in DATES:
  D=f'{d[:4]}-{d[4:6]}-{d[6:]}'
  p,_=call([R/'ops/prod/added_shadows_save.py','--date',D,'--mode','dryrun','--prod-dir',R/'shadow_records/prod_backfill_20261228_30/days'/d/'prod','--out-root',DROOT])
  save_rc.append(p.returncode)
 s1=saved_snap()
 for d in DATES:
  D=f'{d[:4]}-{d[4:6]}-{d[6:]}'
  p,_=call([R/'ops/prod/added_shadows_save.py','--date',D,'--mode','dryrun','--prod-dir',R/'shadow_records/prod_backfill_20261228_30/days'/d/'prod','--out-root',DROOT])
 assert s1==saved_snap(),'saved files changed on rerun'
for_else=None
except Exception:
 traceback.print_exc()
 wjson(O/'dryrun_failed_save.json',logs)
 raise

try:
 expected={'20261228-R11':'2-4-10','20261229-R09':'6-7-9','20261230-R08':'2-5-6'}
 changed={};allrows=[];notrep=[]
 for d in DATES:
  folder=DROOT/K/d
  m=json.loads((folder/'manifest.json').read_text())
  assert m['kind']==K and m['mode']=='dryrun' and float(m['lam'])==1 and float(m['strength'])==0.5
  rows=rcsv(folder/'races.csv');assert len(rows)==12
  allrows+=rows
  ref=R/'validations/baseline_backfill_2019_2022_lambda2/h2_lam1_shadow/shadow_out_v2'/d/'s0.5'
  for name in ['boxes.csv','horses.csv']:
   assert rcsv(folder/name)==rcsv(ref/name),(d,name)
  for r in rows:
   assert r['points']=='6' and r['stake_yen']=='600'
   if r['changed']=='1':changed[r['race_id']]=r['box']
   if str(r['reproduced_at_s0'])!='1':notrep.append(r['race_id'])
  for k in ['h2_penalty_s050','h2_penalty_s025']:
   old=R/'shadow_records/_dryrun/added_shadows_h2_20270101/backfill'/k/d/'boxes.csv'
   assert rcsv(DROOT/k/d/'boxes.csv')==rcsv(old),(k,d)
 assert changed==expected,changed
 assert not any((DROOT/k).exists() for k in ['graded_conf_filter','age4_wtdiff30_skip'])

 def settle():
  for d in DATES:
   D=f'{d[:4]}-{d[4:6]}-{d[6:]}'
   src=list((R/'shadow_records/_dryrun/settle'/d).glob('official_results_*.json'))
   assert len(src)==1
   p,data=call([R/'ops/prod/added_shadows_settle.py','--date',D,'--root',DROOT,'--results',src[0]])
   assert p.returncode==0
   assert K in data['systems']
   assert data['systems'][K]['pending']==0
 settle()
 l1=ledgers()
 settle()
 assert l1==ledgers(),'ledger changed on rerun'
 for name,b in seed.items():
  assert (DROOT/'settle'/name).read_bytes().startswith(b)
 common=rcsv(DROOT/'settle/ledger.csv')
 detail=rcsv(DROOT/K/'settle_ledger.csv')
 layers=rcsv(DROOT/'settle/h2_layer_ledger.csv')
 cnew=[r for r in common if r['system']=='shadow_'+K]
 lnew=[r for r in layers if r['system']=='shadow_'+K]
 assert len(cnew)==len(detail)==36
 assert len(lnew)==12 and all(r['revision']=='1' for r in lnew)
 for rows in [common,detail]:
  assert len({(r['date'],r['system'],r['race_id']) for r in rows})==len(rows)
 assert len({(r['date'],r['system'],r['layer'],r['revision']) for r in layers})==len(layers)
 cm={r['race_id']:r for r in cnew}
 for r in detail:
  for f in T.LEDGER:assert str(r[f])==str(cm[r['race_id']][f]),(f,r)
 prevdetail={r['race_id']:r for r in rcsv(R/'shadow_records/_dryrun/added_shadows_h2_20270101/backfill/h2_penalty_s050/settle_ledger.csv')}
 for r in detail:
  p=prevdetail[r['race_id']]
  for f in ['hit','pay','zero']:
   assert r['prod_'+f]==p['prod_'+f],(f,r)
   if r['changed']=='0':assert r[f]==r['prod_'+f]

 comparison={}
 oldrows=list(prevdetail.values())
 old025=rcsv(R/'shadow_records/_dryrun/added_shadows_h2_20270101/backfill/h2_penalty_s025/settle_ledger.csv')
 summary=T.summarize(detail)
 for l in ['total']+T.LAYERS:
  comparison[l]={}
  for name,rs in [('h2_penalty_s050',oldrows),('h2_penalty_s025',old025)]:
   comparison[l][name]=T.agg([r for r in rs if l=='total' or r['layer']==l])
 result={'time':T.iso(),'root':str(DROOT),'default_kinds':DEFAULT,'save_returncodes':save_rc,'changed':changed,
  'not_reproduced':notrep,'saved_races':len(allrows),'rerun_saved_files_unchanged':True,'rerun_ledgers_unchanged':True,
  'seeded_ledgers_preserved':True,'common_ledger_rows':len(common),'new_common_rows':len(cnew),'new_layer_rows':len(lnew),
  'summary':summary,'comparison_previous_existing_shadows':comparison,
  'changed_results':[{f:r[f] for f in ['race_id','layer','prod_box','box','hit','pay','zero','prod_hit','prod_pay','prod_zero']} for r in detail if r['changed']=='1'],
  'directories':sorted(p.name for p in DROOT.iterdir())}
 wjson(O/'verification.json',result)
 wjson(O/'dryrun_log.json',logs)
 print('ALL CHECKS PASSED')
except Exception:
 traceback.print_exc()
 wjson(O/'dryrun_failed_check.json',logs)
 raise
