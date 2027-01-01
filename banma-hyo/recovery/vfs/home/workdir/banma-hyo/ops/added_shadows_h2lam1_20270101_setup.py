import pathlib, hashlib, json, shutil, subprocess, datetime
R=pathlib.Path('/home/workdir/banma-hyo')
O=R/'ops/added_shadows_h2lam1_20270101'
O.mkdir(exist_ok=False)
(O/'originals/prod').mkdir(parents=True)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
files=['h2_shadows.py','added_shadows_save.py','added_shadows_settle.py']
for f in files:
 src=R/'ops/prod'/f
 dst=O/'originals/prod'/f
 shutil.copy2(src,dst)
 assert sha(src)==sha(dst)
snap={}
for base in [R/'ops',R/'shadow_records']:
 for p in base.rglob('*'):
  if p.is_file() and O not in p.parents and 'work' not in p.relative_to(R).parts[1:2]:
   snap[str(p.relative_to(R))]=sha(p)
with open(O/'before_snapshot.json','x') as f: json.dump(snap,f,ensure_ascii=False,indent=1)
prot=[]
for line in (R/'ops/protected_before.sha256').read_text().splitlines():
 if not line.strip(): continue
 h,p=line.split(None,1); p=p.lstrip('* ')
 path=pathlib.Path(p)
 now=sha(path) if path.is_file() else None
 prot.append({'path':p,'original':h,'before':now})
with open(O/'protected_before.json','x') as f: json.dump(prot,f,ensure_ascii=False,indent=1)
print('snapshot',len(snap),'protected',len(prot),'mismatch',[x for x in prot if x['original']!=x['before']])
