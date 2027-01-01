import json,re,sys
src=sys.argv[1]
lines=open(src).read().split('\n')
msgs=[]
for i,l in enumerate(lines):
    if l.startswith('{'): msgs.append((i+1,json.loads(l)))
uses={}
for ln,m in msgs:
    for x in m['message']['content']:
        if x.get('type')=='tool_use': uses[x.get('id')]=(ln,x)
for ln,m in msgs:
    for x in m['message']['content']:
        if x.get('type')=='tool_result':
            u=uses.get(x.get('tool_use_id'))
            if not u: continue
            inp=u[1].get('input') or {}
            cmd=inp.get('code') or json.dumps(inp,ensure_ascii=False)
            if re.search(r'\b(cat|sed -n|head|tail|nl)\b', cmd):
                res=x.get('result','')
                tr = 'TRUNC' if 'full output in outputs' in res else ''
                print(f"--- use@{u[0]} res@{ln} reslen={len(res)} {tr}")
                print('   CMD:', cmd.replace('\n',' | ')[:500])
