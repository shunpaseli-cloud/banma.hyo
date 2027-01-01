import json, sys, re
P=json.load(open('/home/workdir/banma-hyo/ops/comments/packs/20270102/material_pack.json'))
print(type(P), list(P.keys())[:5] if isinstance(P,dict) else len(P))
