
import json,re,os,posixpath,shutil,subprocess,collections,sys
W='/workspace/banma-v2-rebuild/_recover_work/'
STAGE=W+'stage/'
OLD='/home/workdir/banma-v2-rebuild'
ev=json.load(open(W+'events.json'))
if os.path.exists(STAGE): shutil.rmtree(STAGE)
os.makedirs(STAGE)

def norm_target(p, cwd):
    if p is None: return None
    p=p.strip()
    if (p.startswith('"') and p.endswith('"')) or (p.startswith("'") and p.endswith("'")): p=p[1:-1]
    if not p or p.startswith('$') or p in ('/dev/null',): return None
    if not p.startswith('/'):
        if not cwd: return None
        p=posixpath.join(cwd,p)
    p=posixpath.normpath(p)
    if p==OLD or p.startswith(OLD+'/'):
        return p[len(OLD)+1:]
    return None

versions=collections.defaultdict(list)  # rel -> list of (time, source, note)
log=[]
unknown_ops=[]

def cur(rel):
    fp=STAGE+rel
    if os.path.exists(fp):
        return open(fp,encoding='utf-8',errors='surrogateescape').read()
    return None

def put(rel, content, e, note, append=False):
    fp=STAGE+rel
    os.makedirs(os.path.dirname(fp) or STAGE, exist_ok=True)
    if append and os.path.exists(fp):
        old=open(fp,encoding='utf-8',errors='surrogateescape').read()
        content=old+content
    with open(fp,'w',encoding='utf-8',errors='surrogateescape') as fh: fh.write(content)
    versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':note,'len':len(content)})

def snapshot():
    st={}
    for root,ds,fs in os.walk(STAGE):
        for fn in fs:
            fp=os.path.join(root,fn)
            st[os.path.relpath(fp,STAGE)]=open(fp,'rb').read()
    return st

def record_diff(before, e, note):
    after=snapshot()
    for rel,b in after.items():
        if rel not in before or before[rel]!=b:
            try: txt=b.decode('utf-8')
            except: txt=None
            versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':note,'len':len(b)})
    for rel in before:
        if rel not in after:
            versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':note+' (deleted)','len':0,'deleted':True})

for e in ev:
    if e['op']=='writeFile':
        rel=norm_target(e['path'], None)
        if rel is None:
            continue
        if e['contents'] is None:
            unknown_ops.append({'rel':rel,'t':e['t'],'f':e['f'],'pos':e['pos'],'why':'writeFile contents unresolved'})
            versions[rel].append({'t':e['t'],'f':e['f'],'pos':e['pos'],'note':'writeFile(内容未解決)','unresolved':True})
            continue
        if e.get('enc')=='base64':
            unknown_ops.append({'rel':rel,'why':'base64'}); continue
        put(rel, e['contents'], e, 'writeFile')
    elif e['op']=='heredoc':
        m=re.search(r'\bcat\s*(>>?)\s*([^\s;&|<>]+)', e['prefix'])
        if m:
            rel=norm_target(m.group(2), e['cwd'])
            if rel is None:
                if m.group(2)=='$f':
                    # loop over files; handle specially later
                    unknown_ops.append({'rel':'$f','t':e['t'],'f':e['f'],'pos':e['pos'],'why':'loop var','prefix':e['prefix'][-200:],'body':e['body']})
                continue
            if not e['closed']:
                unknown_ops.append({'rel':rel,'t':e['t'],'f':e['f'],'pos':e['pos'],'why':'heredoc not closed (parsefail?)'})
                continue
            put(rel, e['body'], e, 'cat '+m.group(1), append=(m.group(1)=='>>'))
        elif re.search(r'python', e['prefix']) or True:
            # python heredoc or other: execute in stage if it writes
            body=e['body']
            if not re.search(r"open\(|write_text|to_csv|to_pickle|json\.dump|savefig|save_model|\.write\(", body):
                continue
            if not e['closed']:
                continue
            cwd=e['cwd'] or '/workspace'
            if cwd.startswith(OLD):
                scwd=STAGE+cwd[len(OLD)+1:]
            else:
                scwd=STAGE
            os.makedirs(scwd, exist_ok=True)
            code=body.replace(OLD, STAGE.rstrip('/'))
            before=snapshot()
            try:
                pr=subprocess.run(['timeout','-k','2','20',sys.executable,'-'], input=code, cwd=scwd, capture_output=True, text=True, timeout=30)
                rc=pr.returncode
            except Exception as ex:
                rc='exc '+str(ex)
            record_diff(before, e, 'python heredoc rc=%s'%rc)
            if rc!=0:
                log.append({'t':e['t'],'f':e['f'],'pos':e['pos'],'rc':rc,'err':(pr.stderr[-300:] if isinstance(rc,int) else ''),'prefix':e['prefix'][-120:]})
    elif e['op']=='shelltext':
        text=e['text']
        if not re.search(r'sed -i|\bcp\b|\bmv\b|>>?\s*[^&\s]|\btee\b', text):
            continue
        # execute shell text in stage with paths rewritten, but skip if it runs python training? It may run python scripts that exist only if recovered.
        cwd=e['cwd']
        if cwd and cwd.startswith(OLD):
            scwd=STAGE+cwd[len(OLD)+1:]
        elif cwd is None:
            scwd=STAGE
        else:
            scwd=STAGE
        os.makedirs(scwd, exist_ok=True)
        cmd=text.replace(OLD, STAGE.rstrip('/'))
        # avoid long running: skip commands that launch training? they are harmless if script missing
        before=snapshot()
        try:
            pr=subprocess.run(['timeout','-k','2','8','bash','-c',cmd], cwd=scwd, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
            rc=pr.returncode
        except Exception as ex:
            rc='exc'
        record_diff(before, e, 'shell rc=%s'%rc)

json.dump(versions,open(W+'versions.json','w'),ensure_ascii=False,indent=1)
json.dump(unknown_ops,open(W+'unknown_ops.json','w'),ensure_ascii=False,indent=1)
json.dump(log,open(W+'pyfail.json','w'),ensure_ascii=False,indent=1)
print('files',len(versions),'unknown',len(unknown_ops),'pyfail',len(log))
for rel in sorted(versions):
    vs=versions[rel]
    print(rel, len(vs), vs[-1]['note'], vs[-1]['len'], 'UNRES' if any(v.get('unresolved') for v in vs) else '')
