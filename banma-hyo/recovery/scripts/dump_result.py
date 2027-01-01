import json,sys,glob
# usage: dump_result.py file line out
fn,ln,out=sys.argv[1],int(sys.argv[2]),sys.argv[3]
cands=glob.glob('transcripts/**/'+fn,recursive=True)
lines=open(cands[0]).read().splitlines()
o=json.loads(lines[ln-1])
parts=[]
for c in o['message']['content']:
    if c.get('type')=='tool_result':
        s=c['result'] if isinstance(c['result'],str) else json.dumps(c['result'],ensure_ascii=False)
        parts.append(s.replace('\\n','\n').replace('\\t','\t'))
open(out,'w').write('\n'.join(parts))
print(out, sum(len(p) for p in parts))
