#!/usr/bin/env python3
"""Extract file writes (writeFile via node eval, heredocs, python literal writes) from main_lambda transcripts. Streams one file at a time."""
import json, re, os, sys, glob, subprocess, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_heredocs import heredocs, cwd_of, resolve

ML = '/workspace/banma-hyo/recovery/transcripts/main_lambda'
OUT = '/workspace/banma-hyo/recovery/new_extract'
os.makedirs(OUT + '/blobs', exist_ok=True)
PREFIX = '/home/workdir/banma-hyo/'

def norm_rel(path, cwd=None):
    if not isinstance(path, str) or not path: return None
    path = path.strip()
    if '$' in path: return None
    if not path.startswith('/'):
        if cwd: path = os.path.join(cwd, path)
        else: return None
    path = os.path.normpath(path)
    # also accept restored copies under /workspace/banma-hyo? no, originals only
    if not path.startswith(PREFIX): return None
    rel = path[len(PREFIX):]
    if not rel or rel.endswith('/'): return None
    return rel

def ts_of(x):
    return x.get('started_at') or ''

records = []
def save_blob(content):
    b = content.encode('utf-8', 'surrogatepass') if isinstance(content, str) else content
    h = hashlib.sha256(b).hexdigest()
    p = os.path.join(OUT, 'blobs', h)
    if not os.path.exists(p):
        with open(p, 'wb') as fh: fh.write(b)
    return h, len(b)

def add(rel, content, source, kind, status='full', note='', order=0):
    if rel is None or content is None: return
    h, n = save_blob(content)
    records.append(dict(rel=rel, sha=h, bytes=n, source=source, kind=kind, status=status, note=note, order=order))

PY_WRITE = re.compile(r"""(?:open\(\s*(['\"])([^'\"]+)\1\s*,\s*(['\"])(w|a)\3[^)]*\)\s*\.write\(|(?:pathlib\.)?Path\(\s*(['\"])([^'\"]+)\5\s*\)\s*\.write_text\(|([A-Za-z_]\w*)\.write_text\()""")

def py_literal_writes(text, cwd):
    """Find open('p','w').write('''...''') and Path('p').write_text('''...''') with triple-quoted literal."""
    out = []
    for m in PY_WRITE.finditer(text):
        path = m.group(2) or m.group(6)
        j = m.end()
        mm = re.compile(r"\s*([rRfFbBuU]{0,2})('''|\"\"\"|'|\")").match(text, j)
        if not mm: continue
        q = mm.group(2); start = mm.end()
        e = text.find(q, start)
        if e < 0: continue
        body = text[start:e]
        if '\\' in body and 'r' not in mm.group(1).lower():
            try: body = body.encode().decode('unicode_escape').encode('latin-1').decode('utf-8')
            except Exception: pass
        mode = m.group(4) or 'w'
        out.append((path, body, mode))
    return out

def scan_shell_text(cmd, source, order, default_cwd=None):
    cwd = cwd_of(cmd, default_cwd)
    for h in heredocs(cmd):
        rel = norm_rel(h['target'], cwd)
        if rel is None: continue
        st = 'full' if h['complete'] else 'partial'
        add(rel, h['body'], source, 'heredoc-append' if h['append'] else 'heredoc', st, order=order)
    for path, body, mode in py_literal_writes(cmd, cwd):
        rel = norm_rel(path, cwd)
        if rel: add(rel, body, source, 'pywrite-append' if mode == 'a' else 'pywrite', order=order)

files = [ML + '/main_session_full.txt'] + sorted(glob.glob(ML + '/subagents/*.txt'))
stats = dict(cells=0, eval_err=0, writes=0)
for fn in files:
    base = os.path.basename(fn)
    name = 'main_lambda' if base == 'main_session_full.txt' else 'sub_' + base[:-4]
    jobs = []
    cmds = []
    times = {}
    with open(fn, errors='replace') as fh:
        for i, l in enumerate(fh, 1):
            if not l.startswith('{'): continue
            try: m = json.loads(l)
            except Exception: continue
            cont = m.get('message', m).get('content')
            if not isinstance(cont, list): continue
            for x in cont:
                if x.get('type') != 'tool_use': continue
                inp = x.get('input')
                if not isinstance(inp, dict): continue
                times[i] = x.get('started_at') or ''
                if isinstance(inp.get('code'), str):
                    jobs.append(dict(id=i, code=inp['code']))
                if isinstance(inp.get('command'), str):
                    cmds.append((i, inp['command'], inp.get('working_directory')))
                # nested dynamic tool args
                args = inp.get('arguments')
                if isinstance(args, dict) and isinstance(args.get('command'), str):
                    cmds.append((i, args['command'], args.get('working_directory')))
    for i, cmd, wd in cmds:
        scan_shell_text(cmd, f'{name} line {i}', i, wd)
    if jobs:
        inp = '\n'.join(json.dumps(j) for j in jobs)
        p = subprocess.run(['node', '/workspace/banma-hyo/recovery/scripts/session_eval.mjs'], input=inp, capture_output=True, text=True, errors='replace', timeout=1800)
        stats['cells'] += len(jobs)
        for line in p.stdout.split('\n'):
            if not line.startswith('{'): continue
            try: o = json.loads(line)
            except Exception:
                stats['badline'] = stats.get('badline', 0) + 1
                continue
            i = o['id']
            if o.get('err'): stats['eval_err'] += 1
            for c in o['captured']:
                if c['kind'] == 'writeFile':
                    rel = norm_rel(c.get('path'))
                    if rel and c.get('contents') is not None:
                        add(rel, c['contents'], f'{name} line {i}', 'writeFile', order=i)
                        stats['writes'] += 1
                elif c['kind'] == 'shell':
                    scan_shell_text(c['command'], f'{name} line {i}', i, c.get('cwd'))
            # fallback: if eval failed, static heredocs in code
            if o.get('err'):
                code = next(j['code'] for j in jobs if j['id'] == i)
                scan_shell_text(code, f'{name} line {i} (eval failed: {o["err"][:60]})', i)
    # also static heredocs inside TS code even when eval succeeded? eval captures shell commands, so covered.
    print(base, 'jobs', len(jobs), 'cmds', len(cmds), 'records', len(records), flush=True)
    del jobs, cmds

with open(OUT + '/writes.jsonl', 'w') as fh:
    for r in records: fh.write(json.dumps(r, ensure_ascii=False) + '\n')
print(stats, 'records', len(records), 'distinct paths', len({r['rel'] for r in records}))
