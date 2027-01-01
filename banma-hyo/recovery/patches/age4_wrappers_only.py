import json
from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')
data=json.loads((root/'added_shadows_age4_wtdiff30_20270101/changes.json').read_text())
for rel,changes in data.items():
 if rel not in ('run_prod_prediction_save.sh','run_shadow_settle.sh'):
  p=root/rel;s=p.read_text(); print(rel, [s.count(o) for o,n in changes]); continue
 p=root/rel;s=p.read_text()
 for old,n in changes:
  assert s.count(old)==1,(rel,old,s.count(old))
  s=s.replace(old,n)
 p.write_text(s); print('patched',rel,len(s.encode()))
