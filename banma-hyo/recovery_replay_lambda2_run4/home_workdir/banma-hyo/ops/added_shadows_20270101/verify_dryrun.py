import sys, json, pathlib, subprocess, os, hashlib, math, copy, tempfile
sys.dont_write_bytecode=True
import pandas as pd, numpy as np
ROOT=pathlib.Path('/home/workdir/banma-hyo')
sys.path.insert(0,str(ROOT/'ops/prod'))
import added_shadows_save as S
import added_shadows_settle as T
R=ROOT/'shadow_records/_dryrun/added_shadows_20270101'
checks={}

# 検証データ106重賞で、同じz変換と判定を再現する
m=pd.read_pickle(ROOT/'validations/dug_data_effect_20270101/horse_features.pkl')
c=S.Ctx(); c.D='2023-01-02'; c.races=[]; c.horses={}
expected={}
for rid,d in m[m.layer=='重賞'].groupby('rid'):
 d=d.sort_values('model_rank')
 bx=S.bstr(int(x) for x in d.loc[d.in_box==1,'umaban'])
 c.races.append(dict(race_id=rid,race_no=int(rid[-2:]),post_time='12:00',race_name='',layer='重賞',box=bx,moisture_model_pct=''))
 c.horses[rid]=[dict(umaban=int(h.umaban),score=str(h.score),pred_rank=int(h.model_rank),in_box=str(int(h.in_box))) for h in d.itertuples()]
 s=d.score; z=(s-s.mean())/s.std()
 expected[rid]=(float(z.iloc[2]-z.iloc[3]),int(not(float(z.iloc[2]-z.iloc[3])<.2)))
got=S.graded_rows(c)
c2=got
assert all(abs(float(r['score_gap_z'])-expected[r['race_id']][0])<1e-10 and r['buy']==expected[r['race_id']][1] for r in got)
checks['validation_graded_reproduced']={'races':len(got),'bought':sum(r['buy'] for r in got),'skipped':sum(1-r['buy'] for r in got)}

# 境界値と架空の精算（同着・4頭目的中・見送り）
o=T.official_map({'races':[
 {'race_no':1,'status':'確定','top3':[{'馬番':1},{'馬番':2},{'馬番':4}],'三連単':[{'組合せ':'1-2-4','払戻円':10000}]},
 {'race_no':2,'status':'未確定','三連単':None},
 {'race_no':3,'status':'確定','top3':[{'馬番':1},{'馬番':2},{'馬番':3},{'馬番':4}],'三連単':[{'組合せ':'1-2-3','払戻円':1000},{'組合せ':'1-2-4','払戻円':2000}]}
]},'20270102')
def rr(n,b,st,dec):
 return dict(race_id=f'20270102-R{n:02d}',layer='重賞',decision=dec,box=b,prod_box='1-2-3',stake_yen=str(st),score_gap_raw='0',score_gap_z='0',slow='0',add4='1',add_umaban='4',moisture_band='雨')
rows,p=T.settle_day('2027-01-02','rain_slow_4box',[rr(1,'1-2-3-4',2400,'4頭BOX'),rr(2,'1-2-3',600,'本番3頭BOX'),rr(3,'1-2-3-4',2400,'4頭BOX'),rr(1,'',0,'見送り')],o)
assert p==['20270102-R02']
assert (rows[0]['hit'],rows[0]['pay'],rows[0]['stake_yen'])==(1,10000,2400)
assert rows[1]['pay']==3000
assert (rows[2]['hit'],rows[2]['pay'],rows[2]['stake_yen'],rows[2]['zero'])==(0,0,0,0)
checks['synthetic_settlement']='pass'

# 再実行で保存・精算が重複しない
def hashes():
 return {str(p):S.sha(p) for p in R.glob('*/*/[0-9]*/*') if p.is_file() and p.parts[-3] in S.LAYERS+['graded_conf_filter','rain_slow_4box']} 
before=hashes()
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
q=subprocess.run([sys.executable,str(ROOT/'ops/prod/added_shadows_save.py'),'--date','2026-12-29','--mode','dryrun','--prod-dir',str(ROOT/'shadow_records/prod_backfill_20261228_30/days/20261229/prod'),'--out-root',str(R/'backfill')],capture_output=True,text=True,env=env)
assert q.returncode==0,q.stderr
j=json.loads(q.stdout)
assert all(j[k]['status']=='already_saved' for k in T.KINDS)
assert before==hashes()
led=R/'backfill/settle/ledger.csv'
lh=S.sha(led)
q=subprocess.run([sys.executable,str(ROOT/'ops/prod/added_shadows_settle.py'),'--date','2026-12-29','--root',str(R/'backfill'),'--results',str(next((ROOT/'shadow_records/_dryrun/settle/20261229').glob('official_results_*.json')))],capture_output=True,text=True,env=env)
assert q.returncode==0,q.stderr
assert lh==S.sha(led)
checks['idempotency']='pass'

# 発走後のlive保存をしないことを、隔離した試運転先で確認
c=S.Ctx(); c.D='2026-12-29';c.DN='20261229';c.mode='live';c.out=R/'live_guard_test'
c.prod=ROOT/'shadow_records/prod_backfill_20261228_30/days/20261229/prod'
c.pm=json.loads((c.prod/'manifest.json').read_text());c.races=S.rcsv(c.prod/'races.csv');c.horses={}
for k in T.KINDS:
 res=S.run(c,k)
 assert res['status']=='all_started_no_save',res
assert not c.out.exists()
checks['live_after_start_guard']='pass'

# 本番との一致・追加成績の日付
prod_led=[r for r in S.rcsv(ROOT/'shadow_records/_dryrun/settle/ledger.csv') if r['system']=='prod_H_prev_all3']
prod={(r['date'],r['race_id']):r for r in prod_led}
for k in T.KINDS:
 rows=S.rcsv(R/'backfill'/k/'settle_ledger.csv')
 assert len(rows)==36
 for r in rows:
  p=prod[(r['date'],r['race_id'])]
  assert r['layer']==p['layer']
  assert S.box(r['prod_box'])==S.box(p['box'])
  assert (int(r['prod_hit']),int(r['prod_pay']),int(r['prod_zero']))==(int(p['hit']),int(p['pay']),int(p['zero']))
for p in R.glob('*/rain_slow_4box/[0-9]*/manifest.json'):
 m=json.loads(p.read_text())
 ep=p.parent/'extra_results.csv'
 if ep.exists(): assert all(r['date']<m['date'] for r in S.rcsv(ep))
checks['baseline_production_comparison']='pass'

# 朝のラッパーは、既存本番処理を模擬した隔離コピーで確認
test=R/'morning_wrapper_test'
test.mkdir(exist_ok=False)
(test/'ops/prod').mkdir(parents=True);(test/'ops/locks').mkdir();(test/'ops/runs/prod').mkdir(parents=True)
for day in ['20270102']:
 d=test/'shadow_records/prod'/day;d.mkdir(parents=True);(d/'races.csv').write_text('placeholder')
(test/'ops/prod/prod_predict.py').write_text('import os,sys,json\nprint(json.dumps({"status":"already_saved"}))\nsys.exit(int(os.environ.get("MOCK_PROD_RC","0")))\n')
(test/'ops/prod/added_shadows_save.py').write_text('import os,sys,json\nprint(json.dumps({"mock_added":sys.argv[1:]}))\nsys.exit(int(os.environ.get("MOCK_ADD_RC","0")))\n')
w=(ROOT/'ops/run_prod_prediction_save.sh').read_text()
w=w.replace('OPS=/home/workdir/banma-hyo/ops',f'OPS={test}/ops').replace('/home/workdir/banma-hyo/shadow_records',f'{test}/shadow_records')
wp=test/'wrapper.sh';wp.write_text(w)
wrapper=[]
for name,extra in [
 ('normal',{}),
 ('added_failure',{'MOCK_ADD_RC':'10'}),
 ('prod_failure',{'MOCK_PROD_RC':'10'}),
 ('no_shadows',{'BANMA_PROD_EXTRA':'--no-shadows'})]:
 e=dict(env,BANMA_ALLOW_OTHER_DATE='1',**extra)
 q=subprocess.run(['bash',str(wp),'2027-01-02'],capture_output=True,text=True,env=e)
 wrapper.append(dict(name=name,rc=q.returncode,called='mock_added' in q.stdout))
assert wrapper==[
 dict(name='normal',rc=0,called=True),dict(name='added_failure',rc=10,called=True),
 dict(name='prod_failure',rc=10,called=True),dict(name='no_shadows',rc=0,called=False)],wrapper
q=subprocess.run(['bash',str(wp),'2027-01-02'],capture_output=True,text=True,env=env)
assert q.returncode==12 and 'mock_added' not in q.stdout
checks['morning_wrapper_mock']=wrapper

S.wjson(R/'verification.json',checks)
print(json.dumps(checks,ensure_ascii=False,indent=1))

# 集計表示
last=sorted((R/'backfill/settle/20261230/added_shadows').glob('settle_*.json'))
doc=json.loads(last[-1].read_text())
if not doc.get('systems'): doc=json.loads(last[0].read_text())
final=json.loads(sorted((R/'backfill/settle/20261230/added_shadows').glob('settle_*.json'))[-1].read_text())
for k,s in final['cumulative_through_date'].items():
 print('===',k)
 for section in ['layers','moisture_bands','changed_or_skipped']:
  for l,g in s[section].items():
   a=g['shadow'];b=g['prod_same_races']
   fmt=lambda x:f"{x['bet_races']}/{x['races']}R {x['hits']}的中 {x['hit_rate_pct']}% stake{x['stake_yen']} ROI{x['roi_pct']}% zero{x['zero']}"
   print(section,l,'|',fmt(a),'| 本番',fmt(b))
for k in T.KINDS:
 for r in S.rcsv(R/'backfill'/k/'settle_ledger.csv'):
  if r['decision'] in ('見送り','4頭BOX'):
   print(k,r['race_id'],r['decision'],r['box'],r['stake_yen'],'hit',r['hit'],'pay',r['pay'],'zero',r['zero'],'prod',r['prod_hit'],r['prod_pay'],r['prod_zero'])
