import json
from pathlib import Path
root=Path('ops')
data=json.loads((root/'added_shadows_age4_wtdiff30_20270101/changes.json').read_text())
new={}
for rel,changes in data.items():
 p=root/rel;s=p.read_text()
 for old,n in changes:
  assert s.count(old)==1,(rel,old,s.count(old))
  s=s.replace(old,n)
 if p.suffix=='.py':compile(s,str(p),'exec')
 new[p]=s
for p,s in new.items():p.write_text(s)
