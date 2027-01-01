import sys, os, json, csv, subprocess, hashlib, pathlib, datetime, copy
sys.dont_write_bytecode=True
P=pathlib.Path
R=P('/home/workdir/banma-hyo'); O=R/'ops'
sys.path.insert(0,str(O/'prod'))
import added_shadows_save as S
import added_shadows_settle as T
import h2_shadows as H
B=R/'shadow_records/_dryrun/added_shadows_h2_20270101'
T0=B/'backfill'
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TZ='Asia/Tokyo')
report={}

def call(args,e=env,ok=(0,)):
 p=subprocess.run([str(x) for x in args],env=e,capture_output=True,text=True,cwd='/tmp')
 if p.returncode not in ok: raise RuntimeError((args,p.returncode,p.stdout,p.stderr))
 return p

# 既存の単独実行結果、既存本番精算との照合
for d in ['20261228','20261229','20261230']:
 prod=R/'shadow_records/prod_backfill_20261228_30/days'/d/'prod'
 for k,s in [('h2_penalty_s050','s0.5'),('h2_penalty_s025','s0.25')]:
  dest=T0/k/d
  ref=R/'validations/h2_penalty_frozen_20270101_grokbot/shadow_out'/d/s
  assert S.rcsv(dest/'boxes.csv')==S.rcsv(ref/'boxes.csv')
  assert S.rcsv(dest/'horses.csv')==S.rcsv(ref/'horses.csv')
  m=json.loads((dest/'manifest.json').read_text())
  assert m['based_on_prod']==str(prod)
  assert m['not_reproduced']==0

led=S.rcsv(T0/'settle/ledger.csv')
assert len(led)==72
assert len({(r['date'],r['system'],r['race_id']) for r in led})==72
layers=S.rcsv(T0/'settle/h2_layer_ledger.csv')
assert len(layers)==24
old={r['race_id']:r for r in S.rcsv(R/'shadow_records/_dryrun/settle/ledger.csv') if r['system']=='prod_H_prev_all3'}

# 公式結果から独立に再計算
summary={}
for k in H.H2KINDS:
 summary[k]={}
 detail=S.rcsv(T0/k/'settle_ledger.csv')
 assert len(detail)==36
 for r in detail:
  p=old[r['race_id']]
  assert S.box(r['prod_box'])==S.box(p['box'])
  for f in ['hit','pay','zero','n_in_top3']:
   assert int(r['prod_'+f])==int(p[f]),(r,p,f)
 for layer in ['total']+S.LAYERS:
  x=[r for r in detail if layer=='total' or r['layer']==layer]
  def calc(prefix):
   n=len(x); h=sum(int(r[prefix+'hit']) for r in x)
   pay=sum(int(r[prefix+'pay']) for r in x); st=sum(int(r[prefix+'stake_yen']) for r in x)
   return dict(races=n,hits=h,hit_rate_pct=round(100*h/n,2) if n else None,
               stake_yen=st,return_yen=pay,roi_pct=round(100*pay/st,2) if st else None,
               zero=sum(int(r[prefix+'zero']) for r in x),
               zero_including_deadheat=sum(int(r[prefix+'zero_including_deadheat']) for r in x))
  summary[k][layer]={'shadow':calc(''),'prod':calc('prod_')}
  name=T.label(layer)
  daylayers=[r for r in layers if r['system']==T.KINDS[k] and r['layer']==name]
  for f in ['races','hits','stake_yen','return_yen','zero']:
   assert sum(int(r[f]) for r in daylayers)==summary[k][layer]['shadow'][f],(k,layer,f)

summary['moisture']={}
for k in H.H2KINDS:
 detail=S.rcsv(T0/k/'settle_ledger.csv')
 summary['moisture'][k]={b:T.summarize([dict(r) for r in detail if r['moisture_band']==b])['moisture_bands'][b]
                         for b in sorted({r['moisture_band'] for r in detail})}
 report_changes=[{'race_id':r['race_id'],'layer':r['layer'],'prod_box':r['prod_box'],'box':r['box'],
                  'hit':r['hit'],'pay':r['pay'],'prod_hit':r['prod_hit'],'prod_pay':r['prod_pay']}
                 for r in detail if r['changed']=='1']
 report[k+'_changes']=report_changes

# 朝のラッパーの確認。本番予想の生成だけを置き換え、他の保存処理は試運転先へ向ける。
W=O/'added_shadows_h2_20270101/wrapper_test'
W.mkdir(exist_ok=False)
(W/'ops/prod').mkdir(parents=True)
for n in ['added_shadows_save.py','added_shadows_settle.py','h2_shadows.py']:
 os.symlink(O/'prod'/n,W/'ops/prod'/n)
SR=W/'shadow_records'
d='20270102'; D='2027-01-02'
(SR/'prod').mkdir(parents=True)
os.symlink(R/'shadow_records/_dryrun/live_test_20270101/prod'/d,SR/'prod'/d)
prod=SR/'prod'/d
WT=B/'morning_wrapper_test'
stub=W/'ops/prod/prod_predict.py'
stub.write_text("import json,os\nprint(json.dumps({'status':'saved','dir':os.environ.get('TEST_DIR',"+repr(str(prod))+")}))\n")

# テストではラッパーのコピー内のパスだけを差し替える。本体は変更済みのコピーを使う。
morning=(O/'run_prod_prediction_save.sh').read_text()
morning=morning.replace('OPS=/home/workdir/banma-hyo/ops','OPS='+str(W/'ops'))
morning=morning.replace('/home/workdir/banma-hyo/shadow_records/prod/',str(SR/'prod')+'/')
# 実際の実行はdryrunとして隔離。H2だけの保存を試す。
morning=morning.replace('--mode live --prod-dir','--mode dryrun --only h2 --out-root '+str(WT)+' --prod-dir')
mp=W/'morning.sh'; mp.write_text(morning)
me=dict(env,BANMA_ALLOW_OTHER_DATE='1')
runs=[]
for label,args_env in [
 ('first',me),('rerun',me),
 ('no_shadows',dict(me,BANMA_PROD_EXTRA='--no-shadows')),
 ('mismatch',dict(me,TEST_DIR=str(R/'shadow_records/_dryrun/prod/20261228')))
]:
 p=call(['bash',mp,D],args_env,ok=(10,) if label=='mismatch' else (0,))
 runs.append({'test':label,'rc':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
for k,s in [('h2_penalty_s050','s0.5'),('h2_penalty_s025','s0.25')]:
 assert S.rcsv(WT/k/d/'boxes.csv')==S.rcsv(R/'validations/h2_penalty_frozen_20270101_grokbot/shadow_out'/d/s/'boxes.csv')
report['morning_wrapper']=runs

# live判定の発走前後。実際の時刻関数をテスト内だけで置き換える。
liveT=B/'live_cutoff_test'
c=S.Ctx();c.D=D;c.DN=d;c.mode='live';c.out=liveT
c.prod=R/'shadow_records/_dryrun/live_test_20270101/prod'/d
c.pm=json.loads((c.prod/'manifest.json').read_text())
c.races=S.rcsv(c.prod/'races.csv');c.horses={}
for h in S.rcsv(c.prod/'horses.csv'):c.horses.setdefault(h['race_id'],[]).append(h)
liveT.mkdir(parents=True,exist_ok=False)
original_now=S.now
try:
 cutoff=S.start(D,c.races[1])
 H.now=lambda:cutoff
 S.now=lambda:cutoff
 partial=H.save_h2(c,'h2_penalty_s050')
 saved=S.rcsv(liveT/'h2_penalty_s050'/d/'races.csv')
 assert {r['race_id'] for r in saved}=={r['race_id'] for r in c.races[2:]}
 assert {r['race_id'] for r in S.rcsv(liveT/'h2_penalty_s050'/d/'boxes.csv')}=={r['race_id'] for r in saved}
 late=S.start(D,c.races[-1])+datetime.timedelta(minutes=1)
 H.now=lambda:late;S.now=lambda:late
 allstarted=H.save_h2(c,'h2_penalty_s025')
 assert allstarted['status']=='all_started_no_save'
 assert not (liveT/'h2_penalty_s025'/d).exists()
finally:
 H.now=original_now;S.now=original_now
report['cutoff']={'partial':partial,'all_started':allstarted}

# 夜のラッパー。既存の本番精算だけを置き換え、未確定→確定→再実行を確認。
NT=B/'night_wrapper_test'
NT.mkdir(exist_ok=False)
import shutil
for k in H.H2KINDS:
 shutil.copytree(T0/k/'20261228',NT/k/'20261228')
respath=next((R/'shadow_records/_dryrun/settle/20261228').glob('official_results_*.json'))
res=json.loads(respath.read_text())
partialres=copy.deepcopy(res)
partialres['races'][0]['status']='未確定'
pfile=W/'partial_results.json';pfile.write_text(json.dumps(partialres,ensure_ascii=False))
(W/'ops/lib').mkdir()
(W/'ops/lib/nar_schedule.py').write_text('import sys\nsys.exit(0)\n')
(W/'ops/prod/settle.py').write_text("print('{\"status\":\"stub\"}')\n")
night=(O/'run_shadow_settle.sh').read_text().replace('OPS=/home/workdir/banma-hyo/ops','OPS='+str(W/'ops'))
np=W/'night.sh';np.write_text(night)
night_runs=[]
for label,rf in [('partial',pfile),('complete',respath),('rerun',respath)]:
 ne=dict(env,BANMA_SETTLE_EXTRA=f'--root {NT} --results {rf}')
 p=call(['bash',np,'2026-12-28'],ne)
 night_runs.append({'test':label,'rc':p.returncode,'common_rows':len(S.rcsv(NT/'settle/ledger.csv')),
                    'layer_rows':len(S.rcsv(NT/'settle/h2_layer_ledger.csv')),'output':p.stdout})
assert [(x['common_rows'],x['layer_rows']) for x in night_runs]==[(22,8),(24,16),(24,16)],night_runs
report['night_wrapper']=night_runs
S.wjson(O/'added_shadows_h2_20270101/verification.json',{'summary':summary,**report})
for k in H.H2KINDS:
 for l,v in summary[k].items():
  print(k,l,'shadow',v['shadow'],'prod',v['prod'])
 print(k,'moisture', {b:(v['shadow']['races'],v['shadow']['hits'],v['shadow']['roi_pct'],v['shadow']['zero']) for b,v in summary['moisture'][k].items()})
 print(k,'changes',report[k+'_changes'])
print('all checks passed')
