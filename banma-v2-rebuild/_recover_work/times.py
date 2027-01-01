
import json,glob,os
T='/workspace/banma-v2-rebuild/_transcripts/'
times={}
results=[]
for f in sorted(os.listdir(T)):
    if not f.endswith('.txt'): continue
    pos=0
    pending=[]
    for line in open(T+f):
        try:o=json.loads(line)
        except:
            pos+=1; continue
        c=o['message'].get('content')
        if isinstance(c,list):
            for b in c:
                if isinstance(b,dict) and b.get('type')=='tool_result':
                    results.append({'f':f,'id':b.get('tool_use_id'),'name':b.get('name'),'started_at':b.get('started_at'),'result':b.get('result')})
                if isinstance(b,dict) and b.get('type')=='tool_use':
                    times.setdefault((f,pos),[]).append(b['id'])
        pos+=1
json.dump(results,open('/workspace/banma-v2-rebuild/_recover_work/results.json','w'),ensure_ascii=False)
# map id -> time
idtime={}
for r in results:
    idtime.setdefault(r['id'], r['started_at'])
posmap={}
for (f,pos),ids in times.items():
    ts=[idtime.get(i) for i in ids if idtime.get(i)]
    posmap[f+'|'+str(pos)]=min(ts) if ts else None
json.dump(posmap,open('/workspace/banma-v2-rebuild/_recover_work/posmap.json','w'))
print(len(results), len(posmap), sum(1 for v in posmap.values() if v is None))
