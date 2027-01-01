
import json,re,os,collections,posixpath
W='/workspace/banma-v2-rebuild/_recover_work/'
writes=json.load(open(W+'writes3.json'))
cmds=json.load(open(W+'cmds.json'))
posmap=json.load(open(W+'posmap.json'))
OLD='/home/workdir/banma-v2-rebuild'
NEW='/workspace/banma-v2-rebuild'

def ts(f,pos): return posmap.get(f+'|'+str(pos)) or ''

events=[]  # chronological operations
for w in writes:
    events.append({'t':ts(w['f'],w['pos']),'f':w['f'],'pos':w['pos'],'op':'writeFile','path':w['path'],'contents':w['contents'],'enc':w['enc']})

HD=re.compile(r'<<-?\s*(?:\'(\w+)\'|"(\w+)"|(\\?\w+))')

def split_segments(cmd):
    # split by heredocs, return list of ('text', s) and ('hd', prefix_line, body, closed)
    out=[]; i=0; start=0
    while True:
        m=HD.search(cmd,i)
        if not m:
            out.append(('text',cmd[start:])); break
        tag=m.group(1) or m.group(2) or m.group(3)
        nl=cmd.find('\n', m.end())
        if nl<0:
            out.append(('text',cmd[start:])); break
        endm=re.search(r'^\t*'+re.escape(tag.lstrip('\\\\'))+r'\s*$', cmd[nl+1:], re.M)
        if not endm:
            body=cmd[nl+1:]; endpos=len(cmd); closed=False
        else:
            body=cmd[nl+1:nl+1+endm.start()]; endpos=nl+1+endm.end(); closed=True
        ls=cmd.rfind('\n',0,m.start())+1
        out.append(('text',cmd[start:ls]))
        out.append(('hd',cmd[ls:m.start()],body,closed,cmd[m.end():nl]))
        start=endpos; i=endpos
    return out

def resolve(path, cwd):
    path=path.strip().strip('\'"')
    if not path: return None
    if path.startswith('/'): return posixpath.normpath(path)
    if cwd: return posixpath.normpath(posixpath.join(cwd,path))
    return path  # relative unknown

for x in cmds:
    cmd=x['cmd'] or ''
    cwd=x.get('cwd')
    segs=split_segments(cmd)
    for si,seg in enumerate(segs):
        if seg[0]=='text':
            text=seg[1]
            # track cd
            for m in re.finditer(r'(?:^|[;&|({\n]|\bdo\b)\s*cd\s+([^\s;&|)]+)', text):
                d=m.group(1).strip('\'"')
                if d.startswith('/'): cwd=d
                elif cwd: cwd=posixpath.normpath(posixpath.join(cwd,d))
                else: cwd=None if d.startswith('$') else d
            events.append({'t':ts(x['f'],x['pos']),'f':x['f'],'pos':x['pos'],'op':'shelltext','text':text,'cwd':cwd,'order':si})
        else:
            _,prefix,body,closed,rest=seg
            events.append({'t':ts(x['f'],x['pos']),'f':x['f'],'pos':x['pos'],'op':'heredoc','prefix':prefix,'body':body,'closed':closed,'cwd':cwd,'order':si,'rest':rest})

# stable sort by time, then file, pos, order
events.sort(key=lambda e:(e['t'], e['f'], e['pos'], e.get('order',-1)))
json.dump(events,open(W+'events.json','w'),ensure_ascii=False)
print(len(events), collections.Counter(e['op'] for e in events))
# heredoc cat targets
for e in events:
    if e['op']=='heredoc' and re.search(r'\bcat\s*>>?', e['prefix']):
        m=re.search(r'\bcat\s*(>>?)\s*([^\s;&|]+)', e['prefix'])
        tgt=m.group(2) if m else '?'
        rp=resolve(tgt, e['cwd'])
        print(e['t'][:16], e['f'][:14], e['pos'], m.group(1) if m else '?', rp, 'closed' if e['closed'] else 'OPEN', len(e['body']))
