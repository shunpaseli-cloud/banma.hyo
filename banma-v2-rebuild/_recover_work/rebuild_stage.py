
import json,re,os,posixpath,shutil,subprocess,collections,sys
W='/workspace/banma-v2-rebuild/_recover_work/'
STAGE=W+'stage2/'
OLD='/home/workdir/banma-v2-rebuild'
ev=json.load(open(W+'events.json'))
if os.path.exists(STAGE): shutil.rmtree(STAGE)
os.makedirs(STAGE)

def cds_in(text):
    res=[]
    for m in re.finditer(r'(?:^|[;&|({\n]|\bdo\b)\s*cd\s+([^\s;&|)]+)', text):
        res.append(m.group(1).strip('\'"'))
    return res

def apply_cds(cwd, text):
    for d in cds_in(text):
        if d.startswith('/'): cwd=d
        elif cwd and not d.startswith('$') and d!='-': cwd=posixpath.normpath(posixpath.join(cwd,d))
        else: cwd=None
    return cwd

def norm_target(p, cwd):
    if p is None: return None
    p=p.strip()
    if (p.startswith('"') and p.endswith('"')) or (p.startswith("'") and p.endswith("'")): p=p[1:-1]
    if not p or p.startswith('$'): return None
    if not p.startswith('/'):
        if not cwd: return None
        p=posixpath.join(cwd,p)
    p=posixpath.normpath(p)
    if p.startswith(OLD+'/'): return p[len(OLD)+1:]
    return None

versions=collections.defaultdict(list)
notes=[]
written_by_us=set()

def put(rel, content, e, note, append=False):
    fp=STAGE+rel
    os.makedirs(os.path.dirname(fp) or STAGE, exist_ok=True)
    if append and os.path.exists(fp):
        content=open(fp,encoding='utf-8',errors='surrogateescape').read()+content
    elif append:
        notes.append(('append to missing',rel,e['f'],e['pos']))
    open(fp,'w',encoding='utf-8',errors='surrogateescape').write(content)
    versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':note,'len':len(content)})
    written_by_us.add(rel)

def snapshot():
    st={}
    for root,ds,fs in os.walk(STAGE):
        for fn in fs:
            fp=os.path.join(root,fn)
            st[os.path.relpath(fp,STAGE)]=open(fp,'rb').read()
    return st

def record_diff(before,e,note):
    after=snapshot()
    changed=[]
    for rel,b in after.items():
        if rel not in before or before[rel]!=b:
            versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':note,'len':len(b)})
            changed.append(rel)
    return changed

# cwd tracking across events within same command: events of one command share (f,pos).
# For heredoc, prefix includes cd on same line. For shelltext, cwd stored is AFTER its cds? check.
# We'll compute cwd ourselves sequentially per command.
groups=collections.OrderedDict()
for i,e in enumerate(ev):
    groups.setdefault((e['f'],e['pos']),[]).append(e)

# order commands by time then file then pos, preserving event order inside
cmds=sorted(groups.values(), key=lambda g:(g[0]['t'], g[0]['f'], g[0]['pos']))

pyruns=[]
shellruns=[]
for g in cmds:
    g=sorted(g,key=lambda e:e.get('order',-1))
    cwd=None
    for e in g:
        if e['op']=='writeFile':
            rel=norm_target(e['path'], None)
            if rel is None: continue
            if e['contents'] is None:
                versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':'writeFile(内容未解決)','unresolved':True})
                continue
            put(rel,e['contents'],e,'writeFile')
        elif e['op']=='shelltext':
            cwd=apply_cds(cwd, e['text'])
            shellruns.append((e,cwd))
        elif e['op']=='heredoc':
            cwd2=apply_cds(cwd, e['prefix'])
            m=re.search(r'\bcat\s*(>>?)\s*([^\s;&|<>]+)', e['prefix'])
            if m:
                tgt=m.group(2)
                if tgt=='$f':
                    # loop: for f in A B; do cat >> $f
                    mm=re.search(r'for\s+f\s+in\s+([^;]+);\s*do\s*cat\s*>>\s*\$f', e['prefix'])
                    if mm and e['closed']:
                        for t in mm.group(1).split():
                            rel=norm_target(t,cwd2)
                            if rel: put(rel,e['body'],e,'cat >> (loop)',append=True)
                    else:
                        notes.append(('loop unresolved',e['prefix'][-200:],e['f'],e['pos']))
                else:
                    rel=norm_target(tgt,cwd2)
                    if rel and e['closed']:
                        put(rel,e['body'],e,'cat '+m.group(1),append=(m.group(1)=='>>'))
                    elif rel and not e['closed']:
                        notes.append(('heredoc open',rel,e['f'],e['pos']))
                    elif tgt.startswith('/tmp'):
                        pass
                    else:
                        notes.append(('cat target unresolved',tgt,cwd2,e['f'],e['pos']))
            else:
                body=e['body']
                if e['closed'] and re.search(r"open\(|write_text|to_csv|to_pickle|json\.dump|savefig|save_model|\.write\(", body):
                    pyruns.append((e,cwd2))
            cwd=cwd2

# Execute python heredocs and shell edits in chronological order, sandboxed by path rewrite.
ops=[(e['t'],e['f'],e['pos'],e.get('order',0),'py',e,cwd) for e,cwd in pyruns]+[(e['t'],e['f'],e['pos'],e.get('order',0),'sh',e,cwd) for e,cwd in shellruns]
ops.sort(key=lambda x:(x[0],x[1],x[2],x[3]))
exec_log=[]
for t,f,pos,order,kind,e,cwd in ops:
    if kind=='sh':
        text=e['text']
        if not re.search(r'sed -i|\bcp\b|\bmv\b|(^|[^0-9<>])>>?\s*[^&\s(]|\btee\b', text):
            continue
        # strip execution of python scripts? keep, timeout handles
        scwd = STAGE+cwd[len(OLD)+1:] if cwd and cwd.startswith(OLD) else STAGE
        os.makedirs(scwd,exist_ok=True)
        cmd=text.replace(OLD, STAGE.rstrip('/'))
        # neutralize network
        if re.search(r'\b(curl|wget)\b', cmd): continue
        before=snapshot()
        try:
            pr=subprocess.run(['timeout','-k','2','6','bash','-c',cmd],cwd=scwd,capture_output=True,text=True,timeout=15,stdin=subprocess.DEVNULL)
            rc=pr.returncode
        except Exception as ex:
            rc='exc'
        ch=record_diff(before,e,'shell rc=%s'%rc)
        if ch: exec_log.append((f[:14],pos,'sh',rc,ch))
    else:
        body=e['body']
        scwd = STAGE+cwd[len(OLD)+1:] if cwd and cwd.startswith(OLD) else STAGE
        os.makedirs(scwd,exist_ok=True)
        code=body.replace(OLD, STAGE.rstrip('/'))
        if re.search(r'urlopen|requests|urllib', code): 
            continue
        before=snapshot()
        try:
            pr=subprocess.run(['timeout','-k','2','15',sys.executable,'-'],input=code,cwd=scwd,capture_output=True,text=True,timeout=25)
            rc=pr.returncode
        except Exception:
            rc='exc'
        ch=record_diff(before,e,'python rc=%s'%rc)
        if ch: exec_log.append((f[:14],pos,'py',rc,ch))

json.dump(versions,open(W+'versions2.json','w'),ensure_ascii=False,indent=1)
json.dump(notes,open(W+'notes2.json','w'),ensure_ascii=False,indent=1)
json.dump(exec_log,open(W+'execlog2.json','w'),ensure_ascii=False,indent=1)
print('versions',len(versions),'notes',len(notes))
for n in notes: print('NOTE',n)
