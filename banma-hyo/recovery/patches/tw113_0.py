from pathlib import Path
p=Path('ops/prod/three_way_settle.py')
s=p.read_text()
a='    if a.create_reference: return create_reference()\n    D = norm(a.date)'
assert s.count(a)==1
s=s.replace(a,"    if a.create_reference: return create_reference()\n    if not a.date: ap.error('--date が必要')\n    D = norm(a.date)")
p.write_text(s)
compile(s,str(p),'exec')
