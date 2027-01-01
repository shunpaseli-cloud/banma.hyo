
import json, collections, os, re
W='/workspace/banma-v2-rebuild/_recover_work/'
P=json.load(open(W+'parsed3.json'))
STAGE=W+'stage3/'
OLD='/home/workdir/banma-v2-rebuild'
UNK=object()

def tostage(p):
    if p.startswith(OLD+'/'): return STAGE+p[len(OLD)+1:]
    return None

def ev(n, env):
    if n is None: return UNK
    t=n['t']
    if t=='lit': return n['v']
    if t=='id': return env.get(n['v'], UNK)
    if t=='tpl':
        s=''
        for p in n['parts']:
            if 's' in p: s+=p['s'] if p['s'] is not None else p['r']
            else:
                v=ev(p['e'],env)
                if not isinstance(v,(str,int,float)) or isinstance(v,bool): return UNK
                s+=str(v)
        return s
    if t=='tagged':
        if n['tag'].replace(' ','')=='String.raw':
            s=''
            for p in n['tpl']['parts']:
                if 's' in p: s+=p['r']
                else:
                    v=ev(p['e'],env)
                    if not isinstance(v,str): return UNK
                    s+=v
            return s
        return UNK
    if t=='bin' and n['op']=='+':
        a=ev(n['l'],env); b=ev(n['r'],env)
        if isinstance(a,str) and isinstance(b,str): return a+b
        if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool): return a+b
        return UNK
    if t=='await':
        a=n['a']
        if a['t']=='call' and a['callee'].get('name')=='read':
            a0=a['args'][0]
            if a0 and a0['t']=='obj':
                p=ev(a0['props'].get('path'),env)
                if isinstance(p,str):
                    sp=tostage(p)
                    if sp and os.path.exists(sp) and 'limit' not in a0['props'] and 'offset' not in a0['props']:
                        return {'content': open(sp,encoding='utf-8').read()}
            return UNK
        return ev(a,env)
    if t=='member':
        obj=ev(n['obj'],env)
        if n.get('idx') is not None:
            i=ev(n['idx'],env)
            if isinstance(obj,(list,str)) and isinstance(i,int): return obj[i]
            return UNK
        if isinstance(obj,dict) and n['prop'] in obj: return obj[n['prop']]
        if isinstance(obj,str) and n['prop']=='length': return len(obj)
        return UNK
    if t=='call':
        c=n['callee']
        if 'name' in c:
            if c['name']=='read':
                a0=n['args'][0]
                if a0 and a0['t']=='obj':
                    p=ev(a0['props'].get('path'),env)
                    if isinstance(p,str):
                        sp=tostage(p)
                        if sp and os.path.exists(sp) and 'limit' not in a0['props'] and 'offset' not in a0['props']:
                            return {'content': open(sp,encoding='utf-8').read()}
                return UNK
            return UNK
        obj=ev(c['obj'],env); prop=c['prop']
        args=[ev(a,env) for a in n['args']]
        if isinstance(obj,str):
            if prop=='replace' and len(args)>=2 and isinstance(args[1],str):
                a0=n['args'][0]
                if isinstance(args[0],str):
                    return obj.replace(args[0],args[1],1)
                if a0.get('t')=='lit' and a0.get('re'):
                    flags=re.M if 'm' in (a0.get('flags') or '') else 0
                    cnt=0 if 'g' in (a0.get('flags') or '') else 1
                    try:
                        return re.sub(a0['re'], lambda m: args[1], obj, count=cnt, flags=flags)
                    except re.error:
                        return UNK
            if prop=='replaceAll' and len(args)>=2 and isinstance(args[0],str) and isinstance(args[1],str):
                return obj.replace(args[0],args[1])
            if prop=='slice':
                a=args[0] if len(args)>0 else None; b=args[1] if len(args)>1 else None
                if b is UNK: return UNK
                return obj[a:b]
            if prop=='split' and len(args)>=1 and isinstance(args[0],str): return obj.split(args[0])
            if prop=='slice' and False: pass
            if prop=='indexOf' and args and isinstance(args[0],str): return obj.find(args[0])
            if prop=='trim': return obj.strip()
        if isinstance(obj,list) and prop=='join':
            sep=args[0] if args else ','
            if isinstance(sep,str) and all(isinstance(x,str) for x in obj): return sep.join(obj)
        return UNK
    return UNK

byfile=collections.defaultdict(list)
for rec in P: byfile[rec['f']].append(rec)
resolved=[]
for f,recs in byfile.items():
    recs.sort(key=lambda r:r['pos'])
    env={}
    for rec in recs:
        if rec['kind']!='ts': continue
        for e in rec['evs']:
            k=e['kind']
            if k=='decl':
                env[e['var']]=ev(e['init'],env)
            elif k=='assign':
                v=ev(e['init'],env)
                if e['op']=='=': env[e['var']]=v
                elif e['op']=='+=':
                    pv=env.get(e['var'],UNK)
                    env[e['var']]=pv+v if isinstance(pv,str) and isinstance(v,str) else UNK
                else: env[e['var']]=UNK
            elif k=='call' and e['callee']=='writeFile':
                p=ev(e['props'].get('path'),env); ct=ev(e['props'].get('contents'),env)
                if isinstance(p,str) and p.startswith(OLD+'/'):
                    rel=p[len(OLD)+1:]
                    if isinstance(ct,str):
                        resolved.append((f,rec['pos'],rel,len(ct)))
                        fp=STAGE+rel
                        os.makedirs(os.path.dirname(fp),exist_ok=True)
                        open(fp,'w',encoding='utf-8').write(ct)
                    else:
                        resolved.append((f,rec['pos'],rel,None))
for x in resolved:
    if x[3] is None: print('STILL', x)
print('resolved writes', sum(1 for x in resolved if x[3] is not None), 'of', len(resolved))
