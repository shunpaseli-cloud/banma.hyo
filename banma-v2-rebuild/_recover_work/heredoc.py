
import json,re,collections,os
calls=json.load(open('/workspace/banma-v2-rebuild/_recover_work/calls.json'))
S=json.load(open('/workspace/banma-v2-rebuild/_recover_work/shells3.json'))
# fix shell tool commands
cmdmap={}
for f,pos,name,inp in calls:
    if name=='Shell': cmdmap.setdefault((f,pos),[]).append(inp.get('command'))
cmds=[]
for x in S:
    if x['src']=='shell':
        if x['cmd'] is None:
            lst=cmdmap.get((x['f'],x['pos']))
            if lst:
                x=dict(x); x['cmd']=lst.pop(0)
            else:
                continue
    cmds.append(x)
json.dump(cmds,open('/workspace/banma-v2-rebuild/_recover_work/cmds.json','w'),ensure_ascii=False)
print('cmds',len(cmds),'none',sum(1 for c in cmds if not c['cmd']))

HD=re.compile(r'<<-?\s*(?:\'(\w+)\'|"(\w+)"|(\\?\w+))')
writes=[]
for x in cmds:
    cmd=x['cmd'] or ''
    # find heredocs
    i=0
    while True:
        m=HD.search(cmd,i)
        if not m: break
        tag=m.group(1) or m.group(2) or m.group(3)
        # body starts after newline
        nl=cmd.find('\n', m.end())
        if nl<0: break
        endm=re.search(r'^\t*'+re.escape(tag)+r'\s*$', cmd[nl+1:], re.M)
        if not endm:
            body=cmd[nl+1:]; endpos=len(cmd); closed=False
        else:
            body=cmd[nl+1:nl+1+endm.start()]; endpos=nl+1+endm.end(); closed=True
        line_start=cmd.rfind('\n',0,m.start())+1
        prefix=cmd[line_start:m.start()]
        writes.append({'f':x['f'],'pos':x['pos'],'prefix':prefix,'tag':tag,'body':body,'closed':closed,'quoted':bool(m.group(1) or m.group(2) or (m.group(3) or '').startswith('\\\\'))})
        i=endpos
print('heredocs',len(writes))
c=collections.Counter()
for w in writes:
    p=w['prefix']
    if re.search(r'\bcat\s*>>?',p): c['cat']+=1
    elif re.search(r'python',p): c['py']+=1
    else: c['other']+=1
print(c)
for w in writes:
    p=w['prefix']
    if re.search(r'\bcat\s*>>?',p):
        print(w['f'][:14],w['pos'],'closed' if w['closed'] else 'OPEN', len(w['body']), p.strip()[-110:])
json.dump(writes,open('/workspace/banma-v2-rebuild/_recover_work/heredocs.json','w'),ensure_ascii=False)
