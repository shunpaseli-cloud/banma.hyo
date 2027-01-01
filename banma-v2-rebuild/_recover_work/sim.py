
import json, collections
P=json.load(open('/workspace/banma-v2-rebuild/_recover_work/parsed2.json'))
UNK=object()
class S(str): pass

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
                if v is UNK: return UNK
                s+= v if isinstance(v,str) else str(v)
        return s
    if t=='tagged':
        if n['tag'].replace(' ','')=='String.raw':
            s=''
            for p in n['tpl']['parts']:
                if 's' in p: s+=p['r']
                else:
                    v=ev(p['e'],env)
                    if v is UNK: return UNK
                    s+=str(v)
            return s
        return UNK
    if t=='bin':
        a=ev(n['l'],env); b=ev(n['r'],env)
        if n['op']=='+' and a is not UNK and b is not UNK:
            if isinstance(a,str) or isinstance(b,str): return str(a)+str(b)
            try: return a+b
            except: return UNK
        return UNK
    if t=='await': return ev(n['a'],env)
    if t=='call':
        c=n['callee']
        if 'obj' in c:
            obj=ev(c['obj'],env); prop=c['prop']
            args=[ev(a,env) for a in n['args']]
            if isinstance(obj,str):
                if prop=='replace' and len(args)==2 and all(isinstance(x,str) for x in args):
                    return obj.replace(args[0],args[1],1)
                if prop=='replaceAll' and len(args)==2 and all(isinstance(x,str) for x in args):
                    return obj.replace(args[0],args[1])
                if prop=='trim': return obj.strip()
                if prop=='concat' and all(isinstance(x,str) for x in args): return obj+''.join(args)
            if c['obj'].get('t')=='id' and c['obj']['v']=='String' and prop=='raw':
                return UNK
            return UNK
        return UNK
    if t=='member':
        return UNK
    return UNK

writes=[]; shells=[]
byfile=collections.defaultdict(list)
for rec in P: byfile[rec['f']].append(rec)
for f,recs in byfile.items():
    recs.sort(key=lambda r:r['pos'])
    env={}
    for rec in recs:
        if rec['kind']!='ts':
            if rec['kind']=='shell': shells.append({'f':f,'pos':rec['pos'],'cmd':rec['command'],'src':'Shell'})
            else: shells.append({'f':f,'pos':rec['pos'],'cmd':rec['code'],'src':'parsefail'})
            continue
        for st in rec['stmts']:
            k=st['kind']
            if k in ('const','let','var'):
                env[st['var']]=ev(st['init'],env)
            elif k=='assign':
                v=ev(st['init'],env)
                if st['op']=='=': env[st['var']]=v
                elif st['op']=='+=':
                    pv=env.get(st['var'],UNK)
                    env[st['var']]= (pv+v) if (pv is not UNK and v is not UNK) else UNK
                else: env[st['var']]=UNK
            elif k=='expr':
                c=st['call']
                nm=c['callee'].get('name')
                if nm=='writeFile':
                    props=c['args'][0]['props'] if c['args'] and c['args'][0]['t']=='obj' else {}
                    p=ev(props.get('path'),env); ct=ev(props.get('contents'),env)
                    writes.append({'f':f,'pos':rec['pos'],'path':p if p is not UNK else None,'contents':ct if ct is not UNK else None,
                                   'enc': (lambda e: e if e is not UNK else None)(ev(props.get('encoding'),env)) if 'encoding' in props else None,
                                   'src': json.dumps(props.get('contents'),ensure_ascii=False)[:200]})
                elif nm=='shell':
                    props=c['args'][0]['props'] if c['args'] and c['args'][0]['t']=='obj' else {}
                    cm=ev(props.get('command'),env); wd=ev(props.get('working_directory'),env) if 'working_directory' in props else None
                    shells.append({'f':f,'pos':rec['pos'],'cmd':cm if cm is not UNK else None,'cwd': wd if wd is not UNK else None,'src':'TS'})
                else:
                    # other calls may mutate variables? ignore
                    pass
json.dump(writes,open('/workspace/banma-v2-rebuild/_recover_work/writes2.json','w'),ensure_ascii=False)
json.dump(shells,open('/workspace/banma-v2-rebuild/_recover_work/shells2.json','w'),ensure_ascii=False)
c=collections.Counter()
for w in writes:
    p=w['path'] or ''
    loc='old' if p.startswith('/home/workdir/banma-v2-rebuild') else ('new' if p.startswith('/workspace/banma-v2-rebuild') else 'other')
    c[(loc, w['contents'] is not None)]+=1
print(len(writes), c)
for w in writes:
    if w['contents'] is None:
        print('UNRES',w['f'][:14],w['pos'],w['path'],w['src'][:150])
