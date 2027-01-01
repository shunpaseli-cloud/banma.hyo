
import json, collections
P=json.load(open('/workspace/banma-v2-rebuild/_recover_work/parsed3.json'))
UNK=object()

def ev(n, env, fs):
    if n is None: return UNK
    t=n['t']
    if t=='lit': return n['v']
    if t=='id': return env.get(n['v'], UNK)
    if t=='tpl':
        s=''
        for p in n['parts']:
            if 's' in p: s+=p['s'] if p['s'] is not None else p['r']
            else:
                v=ev(p['e'],env,fs)
                if v is UNK or v is None: return UNK
                s+= v if isinstance(v,str) else (str(v) if isinstance(v,(int,float)) else '\x00')
                if s.endswith('\x00'): return UNK
        return s
    if t=='tagged':
        if n['tag'].replace(' ','')=='String.raw':
            s=''
            for p in n['tpl']['parts']:
                if 's' in p: s+=p['r']
                else:
                    v=ev(p['e'],env,fs)
                    if not isinstance(v,str): return UNK
                    s+=v
            return s
        return UNK
    if t=='bin' and n['op']=='+':
        a=ev(n['l'],env,fs); b=ev(n['r'],env,fs)
        if a is UNK or b is UNK: return UNK
        if isinstance(a,str) or isinstance(b,str):
            if isinstance(a,(str,int,float)) and isinstance(b,(str,int,float)): return str(a)+str(b)
            return UNK
        try: return a+b
        except: return UNK
    if t=='await': return ev(n['a'],env,fs)
    if t=='member':
        obj=ev(n['obj'],env,fs)
        if isinstance(obj,dict) and n['prop'] in obj: return obj[n['prop']]
        return UNK
    if t=='arr':
        els=[ev(e,env,fs) for e in n['els']]
        return els
    if t=='call':
        c=n['callee']
        args=[ev(a,env,fs) for a in n['args']]
        if 'name' in c:
            if c['name']=='read':
                a0=n['args'][0]
                if a0 and a0['t']=='obj':
                    p=ev(a0['props'].get('path'),env,fs)
                    lim = 'limit' in a0['props']
                    if isinstance(p,str) and p in fs and not lim:
                        return {'content': fs[p], 'path': p}
                return UNK
            return UNK
        obj=ev(c['obj'],env,fs); prop=c['prop']
        if isinstance(obj,str):
            if prop=='replace' and len(args)>=2 and isinstance(args[0],str) and isinstance(args[1],str):
                return obj.replace(args[0],args[1],1)
            if prop=='replaceAll' and len(args)>=2 and isinstance(args[0],str) and isinstance(args[1],str):
                return obj.replace(args[0],args[1])
            if prop=='slice':
                a=args[0] if len(args)>0 else None; b=args[1] if len(args)>1 else None
                if (a is None or isinstance(a,int)) and (b is None or isinstance(b,int) or b is UNK):
                    if b is UNK: return UNK
                    return obj[a:b]
            if prop=='indexOf' and args and isinstance(args[0],str):
                return obj.find(args[0])
            if prop=='trim': return obj.strip()
            if prop=='concat' and all(isinstance(x,str) for x in args): return obj+''.join(args)
            if prop=='split' and args and isinstance(args[0],str): return obj.split(args[0])
        if isinstance(obj,list):
            if prop=='join':
                sep=args[0] if args else ','
                if isinstance(sep,str) and all(isinstance(x,str) for x in obj): return sep.join(obj)
        return UNK
    return UNK

writes=[]; shells=[]
byfile=collections.defaultdict(list)
for rec in P: byfile[rec['f']].append(rec)
for f,recs in byfile.items():
    recs.sort(key=lambda r:r['pos'])
    env={}; fs={}
    for rec in recs:
        if rec['kind']!='ts':
            shells.append({'f':f,'pos':rec['pos'],'cmd':rec.get('command') or rec.get('code'),'src':rec['kind']})
            continue
        for e in rec['evs']:
            k=e['kind']
            if k=='decl':
                env[e['var']]=ev(e['init'],env,fs)
            elif k=='assign':
                v=ev(e['init'],env,fs)
                if e['op']=='=': env[e['var']]=v
                elif e['op']=='+=':
                    pv=env.get(e['var'],UNK)
                    env[e['var']] = pv+v if isinstance(pv,str) and isinstance(v,str) else UNK
                else: env[e['var']]=UNK
            elif k=='call' and e['callee']=='writeFile':
                p=ev(e['props'].get('path'),env,fs); ct=ev(e['props'].get('contents'),env,fs)
                enc=ev(e['props'].get('encoding'),env,fs) if 'encoding' in e['props'] else None
                ok = isinstance(ct,str)
                writes.append({'f':f,'pos':rec['pos'],'path':p if isinstance(p,str) else None,'contents':ct if ok else None,'enc':enc if isinstance(enc,str) else None})
                if isinstance(p,str) and ok and enc!='base64':
                    fs[p]=ct
            elif k=='call' and e['callee']=='shell':
                cm=ev(e['props'].get('command'),env,fs)
                shells.append({'f':f,'pos':rec['pos'],'cmd':cm if isinstance(cm,str) else None,'src':'TS',
                               'cwd': (lambda x: x if isinstance(x,str) else None)(ev(e['props'].get('working_directory'),env,fs)) if 'working_directory' in e['props'] else None})
json.dump(writes,open('/workspace/banma-v2-rebuild/_recover_work/writes3.json','w'),ensure_ascii=False)
json.dump(shells,open('/workspace/banma-v2-rebuild/_recover_work/shells3.json','w'),ensure_ascii=False)
c=collections.Counter()
for w in writes:
    p=w['path'] or ''
    loc='old' if p.startswith('/home/workdir/banma-v2-rebuild') else ('new' if p.startswith('/workspace/banma-v2-rebuild') else 'other')
    c[(loc, w['contents'] is not None)]+=1
print(len(writes), c)
for w in writes:
    if w['contents'] is None:
        print('UNRES',w['f'][:14],w['pos'],w['path'])
print('shells',len(shells), 'none cmd', sum(1 for s in shells if s['cmd'] is None))
