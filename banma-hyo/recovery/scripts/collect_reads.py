import json,glob,os,re,collections,sys
targets=sys.argv[1:]
files=sorted(glob.glob('transcripts/**/*.txt',recursive=True)+glob.glob('transcripts/**/*.jsonl',recursive=True))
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
                p=inp.get('path')
                code=inp.get('code') or ''
                for t in targets:
                    if isinstance(p,str) and p.endswith(t) and c.get('name')=='Read':
                        pend[c.get('id')]=(t,'Read',inp.get('offset'),inp.get('limit'))
                    elif isinstance(code,str) and t in code and re.search(r'\bread\(', code) and 'writeFile' not in code:
                        # single read?
                        mm=re.search(r'offset:\s*(\d+)', code); ll=re.search(r'limit:\s*(\d+)', code)
                        nreads=len(re.findall(r'\bread\(', code))
                        pend[c.get('id')]=(t,'TSread' if nreads==1 else 'multi', int(mm.group(1)) if mm else None, int(ll.group(1)) if ll else None)
                    elif isinstance(code,str) and t in code and re.search(r'\bcat\b|sed -n', code):
                        pend[c.get('id')]=(t,'shell',None,None)
            elif c.get('type')=='tool_result':
                k=c.get('tool_use_id')
                if k in pend:
                    t,kind,off,lim=pend.pop(k)
                    res=c.get('result')
                    s=res if isinstance(res,str) else json.dumps(res,ensure_ascii=False)
                    out[t].append(dict(file=os.path.basename(f),line=i,kind=kind,offset=off,limit=lim,text=s))
for t in targets:
    name=t.replace('/', '__')
    json.dump(out[t], open(f'patches/reads/{name}.json','w'), ensure_ascii=False)
    print(t, [(x['file'],x['line'],x['kind'],x['offset'],x['limit'],len(x['text'])) for x in out[t]])
