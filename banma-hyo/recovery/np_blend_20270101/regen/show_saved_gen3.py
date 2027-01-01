
import json, sys
f=sys.argv[1]
lines=open(f,encoding='utf-8',errors='replace').read().split('\n')
for i,line in enumerate(lines):
    if 'Read-only dump of production box scores' not in line: continue
    try: o=json.loads(line)
    except Exception: continue
    msg=o.get('message',{})
    for c in msg.get('content',[]):
        if c.get('type')=='tool_use':
            inp=c.get('input',{})
            txt=inp.get('code') or inp.get('command') or json.dumps(inp,ensure_ascii=False)
            if 'Read-only dump' in txt:
                j=txt.find('// Read-only dump')
                print('LINE',i+1, c.get('name'))
                print(txt[j:j+7000])
                sys.exit(0)
