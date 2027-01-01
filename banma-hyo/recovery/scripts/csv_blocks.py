import json,glob,os,re,collections,hashlib
files=sorted(glob.glob('transcripts/**/*.txt',recursive=True))
blocks={}
cmds={}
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
            if c.get('type')=='tool_use' and isinstance(c.get('input'),dict):
                pend[c.get('id')]=json.dumps(c['input'],ensure_ascii=False)
            elif c.get('type')=='tool_result':
                res=c.get('result'); s=res if isinstance(res,str) else json.dumps(res,ensure_ascii=False)
                s=s.replace('\\r','')
                L=s.split('\n')
                j=0
                while j < len(L):
                    h=L[j].lstrip('\ufeff')
                    if h.count(',')>=3 and not h.startswith(' ') and re.match(r'^[\w\u3000-\u9fff\ufeff]', L[j]) and '=' not in h.split(',')[0]:
                        ncol=h.count(',')+1
                        k=j+1; rows=[]
                        while k<len(L) and L[k].count(',')>=ncol-2 and L[k].strip() and not L[k].startswith('[') and 'chars —' not in L[k]:
                            rows.append(L[k]); k+=1
                        if len(rows)>=3:
                            txt='\n'.join([h]+rows)+'\n'
                            key=hashlib.sha1(txt.encode()).hexdigest()[:12]
                            if key not in blocks:
                                blocks[key]=dict(header=h,rows=len(rows),text=txt,where=[],cmds=[])
                            blocks[key]['where'].append(f'{os.path.basename(f)}:{i}')
                            blocks[key]['cmds'].append(pend.get(c.get('tool_use_id'),'')[:600])
                        j=k
                    else: j+=1
json.dump(blocks, open('patches/csvblocks/blocks.json','w'), ensure_ascii=False)
for key,b in sorted(blocks.items(), key=lambda kv:-kv[1]['rows']):
    paths=set()
    for cmd in b['cmds']:
        for p in re.findall(r'[\w./-]+\.(?:csv)', cmd): paths.add(p)
    print(key, b['rows'], b['header'][:90], '|', b['where'][:3], '|', sorted(paths)[:4])
