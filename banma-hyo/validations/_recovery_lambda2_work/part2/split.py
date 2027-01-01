import json,os,sys
F='/workspace/banma-hyo/recovery_lambda2/executor_transcript_full.txt'
W='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'; os.makedirs(W,exist_ok=True)
n=0;bad=0;idx=[]
for ln,l in enumerate(open(F,encoding='utf-8')):
    if not l.startswith('{'): continue
    try: m=json.loads(l)
    except Exception: bad+=1; continue
    msg=m.get('message',m); ts=m.get('started_at')
    for c in msg.get('content',[]) or []:
        if c.get('type')=='tool_use':
            n+=1; inp=c.get('input',{})
            body=inp.get('code') or inp.get('command') or json.dumps(inp,ensure_ascii=False)
            p=f'{W}/{n:05d}_{c.get("name")}.txt'; open(p,'w').write(body); idx.append((n,ln,c.get('name'),len(body)))
        elif c.get('type')=='tool_result':
            r=c.get('result'); r=r if isinstance(r,str) else json.dumps(r,ensure_ascii=False)
            open(f'{W}/{n:05d}_result.txt','a').write((c.get('started_at') or '')+'\n'+r+'\n')
json.dump(idx,open('/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/index.json','w'))
print('calls',n,'bad',bad)
