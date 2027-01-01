#!/usr/bin/env python3
# 前任の作業記録(JSONL)から tool_use と tool_result を順番どおりに取り出す（読み取りのみ）
import json,sys,os
T='/workspace/banma-hyo/recovery_lambda2/executor_transcript_full.txt'
OUT='/workspace/banma-hyo/recovery_replay_lambda2_run2/calls3'; os.makedirs(OUT,exist_ok=True)
uses=[]; res={}
bad=0
for ln,line in enumerate(open(T,encoding='utf-8')):
    line=line.strip()
    if not line: continue
    try: o=json.loads(line)
    except Exception: bad+=1; continue
    m=o.get('message') or {}
    c=m.get('content')
    if not isinstance(c,list): continue
    for b in c:
        if not isinstance(b,dict): continue
        if b.get('type')=='tool_use': uses.append((ln,b.get('id'),b.get('name'),b.get('input')))
        elif b.get('type')=='tool_result':
            rc=b.get('content'); 
            if isinstance(rc,list): rc='\n'.join(x.get('text','') for x in rc if isinstance(x,dict))
            res[b.get('tool_use_id')]=str(rc)
print('lines bad',bad,'uses',len(uses),'results',len(res))
from collections import Counter; print(Counter(u[2] for u in uses))
idx=[]
for i,(ln,id_,nm,inp) in enumerate(uses,1):
    code = inp.get('code') if isinstance(inp,dict) and 'code' in inp else (inp.get('command') if isinstance(inp,dict) and 'command' in inp else json.dumps(inp,ensure_ascii=False))
    fn=f'{i:05d}_{nm}.txt'; open(f'{OUT}/{fn}','w').write(code or '')
    r=res.get(id_,'<<NO RESULT>>'); open(f'{OUT}/{i:05d}_result.txt','w').write(r)
    idx.append(dict(i=i,line=ln,name=nm,len=len(code or ''),typeerr=('error TS' in r or 'type check' in r.lower()),noresult=id_ not in res))
json.dump(idx,open(f'{OUT}/_index.json','w'),ensure_ascii=False)
