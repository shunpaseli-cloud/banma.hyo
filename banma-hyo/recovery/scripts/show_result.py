import json,sys
src=sys.argv[1]; want=set(int(a) for a in sys.argv[2:])
lines=open(src).read().split('\n')
for n in sorted(want):
    l=lines[n-1]
    if not l.startswith('{'): print('not json', n); continue
    m=json.loads(l)
    for x in m['message']['content']:
        if x.get('type')=='tool_result':
            r=x.get('result','')
            print(f'===== line {n} len {len(r)}')
            print(r)
