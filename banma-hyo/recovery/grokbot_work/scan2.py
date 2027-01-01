import json,sys,re
files=sys.argv[1:]
for fn in files:
    L=open('../transcripts/grokbot/'+fn).read().split('\n')
    print('#####', fn, len(L))
    for ln,line in enumerate(L,1):
        line=line.strip()
        if not line.startswith('{'): continue
        try: m=json.loads(line)
        except: continue
        msg=m.get('message') or {}
        for c in msg.get('content') or []:
            if c.get('type')!='tool_use': continue
            inp=c.get('input') or {}
            blob=json.dumps(inp, ensure_ascii=False)
            keys=('writeFile','open(','sed ','cp ','tee ','cat >','to_csv','json.dump','.write(','replace(','mv ')
            if any(k in blob for k in keys) or 'home/workdir/banma-hyo' in blob:
                # short summary
                code=inp.get('code') or inp.get('command') or inp.get('contents') or ''
                if not isinstance(code,str): code=json.dumps(code,ensure_ascii=False)
                paths=sorted(set(re.findall(r'(?:/home/workdir|/workspace)[^\s"\'`,)]+', blob)))
                flags=[k for k in keys if k in blob]
                print(f'L{ln} {c.get("name")} flags={flags} paths={paths[:8]} len={len(code)}')
