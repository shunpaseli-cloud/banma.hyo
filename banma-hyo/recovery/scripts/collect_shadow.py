import json,glob,os,re,collections
files=sorted(glob.glob('transcripts/**/*.txt',recursive=True))
out=collections.defaultdict(list)
for f in files:
    lines=open(f,errors='replace').read().splitlines()
    pend={}
    for i,line in enumerate(lines,1):
        try:o=json.loads(line)
        except: continue
        if not isinstance(o,dict): continue
        m=o.get('message')
        if not isinstance(m,dict): continue
        for c in m.get('content',[]):
            if not isinstance(c,dict): continue
            if c.get('type')=='tool_use':
                inp=c.get('input')
                if not isinstance(inp,dict): continue
                s=json.dumps(inp,ensure_ascii=False)
                mm=re.findall(r'shadow_records/[\w./-]+\.(?:csv|json|md)', s)
                if mm and re.search(r'cat |head|read\(|Read|tail', s):
                    pend[c.get('id')]=(sorted(set(mm)), os.path.basename(f), i, s[:300])
            elif c.get('type')=='tool_result' and c.get('tool_use_id') in pend:
                paths,fn,ln,cmd=pend.pop(c.get('tool_use_id'))
                res=c.get('result'); s=res if isinstance(res,str) else json.dumps(res,ensure_ascii=False)
                out['|'.join(paths)].append(dict(file=fn,line=ln,cmd=cmd,text=s))
json.dump(out, open('patches/shadow/reads.json','w'), ensure_ascii=False)
for k,v in sorted(out.items()):
    for x in v:
        t=x['text']
        print(k, x['file'], x['line'], len(t), 'TRUNC' if 'chars —' in t else '', repr(t[:90]))
