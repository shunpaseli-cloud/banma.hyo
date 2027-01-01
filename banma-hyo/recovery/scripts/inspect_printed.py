import json, re, sys
sys.path.insert(0, '/workspace/banma-hyo/recovery/scripts')
from jsparse import P, collect_bindings
SRC = '/workspace/banma-hyo/t211_transcript.txt'
lines = open(SRC).read().split('\n')
msgs = []
for i, l in enumerate(lines):
    if l.startswith('{'):
        msgs.append((i + 1, json.loads(l)))
uses = {}
env = {}
for ln, m in msgs:
    for x in m['message']['content']:
        if x.get('type') == 'tool_use':
            uses[x.get('id')] = (ln, x)
            inp = x.get('input')
            if isinstance(inp, dict) and isinstance(inp.get('code'), str):
                collect_bindings(inp['code'], env)
print('env', {k: v for k, v in env.items() if isinstance(v, str) and v.startswith('/')})
for ln, m in msgs:
    for x in m['message']['content']:
        if x.get('type') != 'tool_result': continue
        u = uses.get(x.get('tool_use_id'))
        if not u: continue
        inp = u[1].get('input') or {}
        code = inp.get('code') if isinstance(inp, dict) else None
        if not code: continue
        cmds = []
        for mm in re.finditer(r'command:\s*', code):
            p = P(code, env); p.i = mm.end()
            try:
                v, ok = p.value()
            except Exception:
                continue
            if isinstance(v, str): cmds.append(v)
        reads = []
        for mm in re.finditer(r'read\(\{\s*path:\s*', code):
            p = P(code, env); p.i = mm.end()
            try:
                v, ok = p.value()
            except Exception:
                continue
            reads.append(v)
        allc = ' ; '.join(cmds)
        if not re.search(r'\b(cat|sed -n|head|tail|nl)\b', allc) and not reads: continue
        res = x.get('result', '')
        body = res
        tr = 'TRUNC' if 'full output in outputs' in res else ''
        print(f"--- use@{u[0]} res@{ln} len={len(res)} {tr} reads={reads}")
        print('   CMD:', allc.replace('\n', ' | ')[:700])
