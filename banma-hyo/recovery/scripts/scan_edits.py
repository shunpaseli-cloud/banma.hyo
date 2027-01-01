import json,glob,os,re,sys
ML='transcripts/main_lambda'
targets=sys.argv[1:]
def calls(fn):
    for i,l in enumerate(open(fn,errors='replace'),1):
        if not l.startswith('{'): continue
        try: m=json.loads(l)
        except: continue
        cont=m.get('message',m).get('content')
        if not isinstance(cont,list): continue
        res=None
        for x in cont:
            if x.get('type')=='tool_result': res=x
        uses=[x for x in cont if x.get('type')=='tool_use']
        for x in uses:
            yield i,x,res
files=sorted(glob.glob(ML+'/subagents/*.txt'))+[ML+'/main_session_full.txt']
for fn in files:
    sid=os.path.basename(fn)[:-4]
    lines=None
    for i,x,res in calls(fn):
        inp=x.get('input') or {}
        if not isinstance(inp, dict): inp={'command': inp}
        c=inp.get('code') or inp.get('command') or ''
        if not isinstance(c,str): continue
        hit=[t for t in targets if t in c]
        if not hit: continue
        if not re.search(r'write_text|writeFile|write_bytes|sed -i|>>|cat >|\bcp\b|\bmv\b|shutil\.copy|\.replace\(|\.write\(', c): continue
        # result status
        st=''
        if lines is None: lines=open(fn,errors='replace').read().split('\n')
        for j in range(i, min(i+3,len(lines))):
            if '"tool_result"' in lines[j]:
                rr=lines[j]
                st=('ERR ' if re.search(r'Exit code: [1-9]|Error|Traceback|error TS', rr) else 'ok')
                t=re.search(r'"started_at":"([^"]+)"', rr)
                st+=' '+(t.group(1)[11:16] if t else '')
                break
        print(sid, i, ','.join(hit), len(c), st, c[:80].replace('\n',' | '))
