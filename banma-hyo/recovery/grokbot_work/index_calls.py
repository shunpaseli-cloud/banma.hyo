import json,sys,re
for fn in sys.argv[1:]:
    print('#####',fn)
    for ln,line in enumerate(open(fn,encoding='utf-8'),1):
        line=line.strip()
        if not line.startswith('{'): continue
        try: m=json.loads(line)
        except Exception as e:
            print('bad',ln,e); continue
        msg=m.get('message',m)
        for c in msg.get('content',[]):
            if c.get('type')!='tool_use': continue
            inp=c.get('input')
            s=json.dumps(inp,ensure_ascii=False)
            keys=list(inp.keys()) if isinstance(inp,dict) else []
            summ=''
            if isinstance(inp,dict):
                summ=(inp.get('command') or inp.get('code') or inp.get('path') or '')
            paths=sorted(set(re.findall(r'/home/workdir/banma-hyo/[^\s\'"`;)|]+',s)))
            print(ln, m.get('position'), c.get('name'), keys, len(s), 'heredoc' if '<<' in s else '', repr(summ[:140]), paths[:6])
