import json
from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')
src=(root/'added_shadows_h2_20270101/patch_save.py').read_text()
ns={}
exec(src.split('\nfor rel')[0], ns)
data=ns['data']
print('keys', list(data))
for rel, changes in data.items():
 if rel not in ('run_prod_prediction_save.sh','run_shadow_settle.sh'): continue
 p=root/rel
 s=p.read_text()
 for old,new in changes:
  if s.count(old)!=1: raise SystemExit(rel+': expected one occurrence: '+repr(old))
  s=s.replace(old,new)
 p.write_text(s)
 print('patched', rel, len(s.encode()))
