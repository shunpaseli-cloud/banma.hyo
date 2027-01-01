
import json, sys
f=sys.argv[1]
lines=open(f,encoding='utf-8',errors='replace').read().split('\n')
for i,line in enumerate(lines):
    if 'Read-only dump of production box scores' not in line: continue
    try: o=json.loads(line)
    except Exception: o=None
    strs=[]
    def walk(x):
        if isinstance(x, dict):
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
        elif isinstance(x, str) and 'Read-only dump' in x:
            strs.append(x)
    if o is not None: walk(o)
    else: strs.append(line)
    for s in strs:
        j=s.find('// Read-only dump')
        k=s.find('server.close', j)
        print('LINE', i+1, o.get('role') if o else '')
        print(s[j:(k+200) if k>0 else j+7000])
        print('=====')
