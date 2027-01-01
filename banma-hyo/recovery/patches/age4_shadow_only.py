import json
from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')
data=json.loads((root/'added_shadows_age4_wtdiff30_20270101/changes.json').read_text())
rel='run_shadow_settle.sh'
p=root/rel;s=p.read_text()
for old,n in data[rel]:
 assert s.count(old)==1,(rel,old,s.count(old))
 s=s.replace(old,n)
p.write_text(s); print('patched',rel,len(s.encode()))
