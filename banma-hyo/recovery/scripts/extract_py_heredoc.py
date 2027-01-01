import json,sys,re
fn,n,out=sys.argv[1],int(sys.argv[2]),sys.argv[3]
lines=open(fn,errors='replace').read().split('\n')
m=json.loads(lines[n-1])
for x in m['message']['content']:
    if x.get('type')=='tool_use':
        inp=x['input']; c=inp.get('code') or inp.get('command') or ''
        parts=[]
        for mm in re.finditer(r'\bpython3?\b[^\n]*<<-?\s*([\'\"]?)([A-Za-z_]\w*)\1[^\n]*\n', c):
            tag=mm.group(2)
            e=re.compile(r'^[\t]*'+re.escape(tag)+r'[ \t]*$', re.M).search(c, mm.end())
            if e: parts.append(c[mm.end():e.start()])
        open(out,'w').write('\n'.join(parts))
        print(len(parts), sum(len(p) for p in parts))
