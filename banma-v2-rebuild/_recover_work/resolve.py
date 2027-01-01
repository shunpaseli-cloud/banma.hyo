
import json, re, os, collections
ROOT_OLD='/home/workdir/banma-v2-rebuild'
ROOT_NEW='/workspace/banma-v2-rebuild'
parsed=json.load(open('/workspace/banma-v2-rebuild/_recover_work/parsed.json'))
calls=json.load(open('/workspace/banma-v2-rebuild/_recover_work/calls.json'))

# order: by file then pos. Cross-file chronology unknown except timestamps; keep per-file order and record timestamps later.
def ev(node, env, raw=False):
    if node is None: return None, False
    t=node['t']
    if t=='lit':
        return (node['v'] if isinstance(node['v'],str) else str(node['v'])), True
    if t=='id':
        if node['v'] in env: return env[node['v']]
        return None, False
    if t=='tagged':
        tag=node['tag'].replace(' ','')
        if tag=='String.raw':
            return ev(node['tpl'], env, raw=True)
        s,ok=ev(node['tpl'],env); return s, False
    if t=='tpl':
        s=''; ok=True
        for p in node['parts']:
            if 's' in p: s+= (p['r'] if raw else p['s'])
            else:
                v,o=ev(p['e'],env)
                if o: s+=v
                else: ok=False; s+='\x00UNK\x00'
        return s, ok
    if t=='add':
        a,oa=ev(node['l'],env); b,ob=ev(node['r'],env)
        if oa and ob: return a+b, True
        return (a or '')+(b or ''), False
    return None, False

writes=[]  # dicts
shells=[]
for rec in parsed:
    f,pos=rec['f'],rec['pos']
    if rec['kind']=='shell':
        shells.append({'f':f,'pos':pos,'cmd':rec['command'],'src':'Shell'})
        continue
    if rec['kind']=='parsefail':
        shells.append({'f':f,'pos':pos,'cmd':rec['code'],'src':'TS-parsefail'})
        continue
    env={}
    for e in rec['events']:
        if e['kind'] in ('decl','assign'):
            v,ok=ev(e['init'],env)
            if e['kind']=='assign' and e.get('op')=='+=':
                pv,pok=env.get(e['var'],(None,False))
                if pok and ok: env[e['var']]=(pv+v,True)
                else: env[e['var']]=(None,False)
            else:
                env[e['var']]=(v,ok)
            # also record declaration source for computed contents
            if e['init'] and e['init']['t']=='other':
                env.setdefault('_src',{})
        elif e['kind']=='call':
            if e['callee']=='writeFile':
                p,pok=ev(e['args'].get('path'),env)
                c,cok=ev(e['args'].get('contents'),env)
                enc,_=ev(e['args'].get('encoding'),env) if 'encoding' in e['args'] else (None,True)
                writes.append({'f':f,'pos':pos,'path':p,'path_ok':pok,'contents':c,'contents_ok':cok,'enc':enc,
                               'contents_src': json.dumps(e['args'].get('contents'),ensure_ascii=False)[:300]})
            elif e['callee']=='shell':
                cm=e['args'].get('command') or e['args'].get('_arg')
                v,ok=ev(cm,env)
                wd,_=ev(e['args'].get('working_directory'),env) if 'working_directory' in e['args'] else (None,True)
                shells.append({'f':f,'pos':pos,'cmd':v if v is not None else '', 'cmd_ok':ok,'src':'TS','cwd':wd})
json.dump(writes,open('/workspace/banma-v2-rebuild/_recover_work/writes.json','w'),ensure_ascii=False)
json.dump(shells,open('/workspace/banma-v2-rebuild/_recover_work/shells.json','w'),ensure_ascii=False)
print('writes',len(writes),'shells',len(shells))
c=collections.Counter()
for w in writes:
    p=w['path'] or ''
    loc='old' if p.startswith(ROOT_OLD) else ('new' if p.startswith(ROOT_NEW) else ('unk' if '\x00' in p or not p else 'other'))
    c[(loc,w['contents_ok'])]+=1
print(c)
for w in writes:
    if not w['contents_ok']:
        print('UNRESOLVED',w['f'],w['pos'],w['path'],w['contents_src'][:200])
