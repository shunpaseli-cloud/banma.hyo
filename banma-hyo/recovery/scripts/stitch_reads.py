import json,glob,re,os,sys
os.makedirs('patches/stitched',exist_ok=True)
def body(s):
    s=re.sub(r'^<cursor_untrusted_data_\w+ source="[^"]*">\n','',s)
    s=re.sub(r'\n?</cursor_untrusted_data_\w+>\s*$','',s)
    s=re.sub(r'\n\[kept\][^\n]*\n\[cells\[[^\]]*\]\]\s*$','',s)
    return s
for f in sorted(glob.glob('patches/reads/*.json')):
    d=json.load(open(f))
    lines={}
    plains=[]
    for x in d:
        t=body(x['text'])
        if x['kind'] in ('Read',) or re.search(r'^\s*\d+\|', t, re.M):
            got=0
            for ln in t.split('\n'):
                m=re.match(r'^\s*(\d+)\|(.*)$', ln)
                if m:
                    lines[int(m.group(1))]=m.group(2); got+=1
            if got: continue
        plains.append((x,t))
    name=os.path.basename(f)[len('validations__'):-len('.json')]
    info=[]
    if lines:
        mx=max(lines)
        miss=[i for i in range(1,mx+1) if i not in lines]
        txt='\n'.join(lines.get(i, f'［復旧メモ: 記録に表示のない {i} 行目］') for i in range(1,mx+1))+'\n'
        open(f'patches/stitched/{name}.numbered.md','w').write(txt)
        info.append(f'numbered 1-{mx} missing={len(miss)} {miss[:10]}')
    for k,(x,t) in enumerate(plains):
        open(f'patches/stitched/{name}.plain{k}.md','w').write(t)
        info.append(f'plain{k} {x["file"]}:{x["line"]} off={x["offset"]} lim={x["limit"]} chars={len(t)} start={t[:30]!r}')
    print(name, info)
