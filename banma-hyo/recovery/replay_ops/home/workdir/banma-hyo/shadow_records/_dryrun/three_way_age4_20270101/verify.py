import csv,json,pathlib,subprocess,sys,hashlib,shutil
P=pathlib.Path
B=P('/home/workdir/banma-hyo')
O=B/'shadow_records/_dryrun/three_way_20270101'
T=B/'shadow_records/_dryrun/three_way_age4_20270101'
S=B/'ops/prod/three_way_settle.py'
REF=B/'shadow_records/three_way/reference_20270101.csv'
def r(p):
 with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def h(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def latest(d):return sorted(P(d).glob('daily_20261230/run_*'))[-1]
new=latest(T/'full');old=latest(O/'full')
refhash=h(REF);refstat=REF.stat().st_mtime_ns
for fn in ['races.csv','daily_summary.csv','cumulative_summary.csv','daily_history.csv','cumulative_races.csv']:
 assert (new/fn).read_bytes()==(old/fn).read_bytes(),fn
for p in (O/'share').rglob('*'):
 if p.is_file():assert (T/'share'/p.relative_to(O/'share')).read_bytes()==p.read_bytes(),p
md=(new/'comparison.md').read_text()
assert md.index('## ≥4歳平場：再建P4（影・並走中）') < md.index('## レースごと')
tail=md[md.index('## 過去の参考成績（固定）'):]
assert '朝の水分の版は、2024〜2026年で349的中・86.76%です。' in tail
assert tail.count('\n| 全体 |')==5

# 元の過去データを開けない状態でも、保存済み参考表だけで出力できることを確認。
wrapper=T/'run_without_history.py'
wrapper.write_text("""import sys,runpy
def hook(event,args):
 if event=='open' and args and isinstance(args[0],(str,bytes)):
  p=str(args[0])
  if p.endswith('race_level_consensus.csv') or p.endswith('T1_main_layers.csv'):
   raise RuntimeError('過去の元データを再読込: '+p)
sys.addaudithook(hook)
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
""")
args=[sys.executable,str(wrapper),str(S),'--date','2026-12-30','--start','2026-12-28','--dry-run']
def run(root,out,share):
 p=subprocess.run(args+['--root',str(root),'--rebuild-root',str(O/'rebuild_input'),'--out',str(out),'--share-out',str(share)],capture_output=True,text=True)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return json.loads(p.stdout)
again=run(O/'input',T/'full',T/'share')
assert again['status']=='three_way_unchanged'
original=run(B/'shadow_records/_dryrun',T/'original',T/'original_share')

# 基準の保存がある場合の確認用。既存の影BOXを仮想の基準として複製しただけの合成データ。
inp=T/'synthetic_base_input'
shutil.copytree(O/'input',inp)
shutil.copytree(inp/'shadow_current_prod',inp/'shadow_H_prev_all3')
run(inp,T/'synthetic_base',T/'synthetic_base_share')
syn=r(latest(T/'synthetic_base')/'age4_cumulative.csv')
base=next(x for x in syn if x['comparison']=='all_available' and x['system']=='base')
sh=next(x for x in syn if x['comparison']=='all_available' and x['system']=='shadow')
assert all(base[k]==sh[k] for k in ['races','hits','return_yen','zero'])

p=subprocess.run([sys.executable,str(S),'--create-reference'],capture_output=True,text=True,check=True)
assert json.loads(p.stdout)['status']=='reference_exists'
assert h(REF)==refhash and REF.stat().st_mtime_ns==refstat
assert sorted(p.name for p in REF.parent.iterdir())==['reference_20270101.csv']
res={'status':'passed','new':str(new),'reference_sha256':refhash,'original':original}
with open(T/'verification.json','x',encoding='utf-8') as f:json.dump(res,f,ensure_ascii=False,indent=1)
print(json.dumps(res,ensure_ascii=False))
lines=md.splitlines()
print('\n'.join(lines[:lines.index('## レースごと')]))
print(tail)
