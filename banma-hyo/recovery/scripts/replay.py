#!/usr/bin/env python3
"""Chronological replay of recorded file operations into a virtual filesystem (recovery/vfs)."""
import json, re, os, sys, glob, subprocess, hashlib, shutil, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_heredocs import heredocs, cwd_of, resolve
from static_vars import static_writefiles, literal_assignments

REC = '/workspace/banma-hyo/recovery'
ML = REC + '/transcripts/main_lambda'
VFS = REC + '/vfs'
PREFIX = '/home/workdir/banma-hyo/'
if os.path.exists(VFS):
    shutil.rmtree(VFS)  # our own scratch dir from this script only
os.makedirs(VFS + '/home/workdir/banma-hyo')

def vpath(p):
    return VFS + p

def norm_abs(path, cwd=None):
    if not isinstance(path, str) or not path or '$' in path: return None
    path = path.strip().strip('"\'')
    if not path.startswith('/'):
        if cwd: path = os.path.join(cwd, path)
        else: return None
    return os.path.normpath(path)

def under(p):
    return p and (p.startswith('/home/workdir/banma-hyo/') or p.startswith('/workspace/'))

log = []
history = {}  # abs path -> list of (seq, source, kind)
seq = 0

def record(p, source, kind):
    history.setdefault(p, []).append((seq, source, kind))

def vread(p):
    vp = vpath(p)
    if os.path.isfile(vp):
        return open(vp, encoding='utf-8', errors='surrogateescape').read()
    return None

def vwrite(p, content, source, kind, append=False):
    global seq
    if not under(p) or content is None: return
    if os.path.basename(p) in ('learned_model.json', 'learned_model_y_signals_p9.json', 'learned_model_rain.json'): return
    vp = vpath(p)
    try:
        os.makedirs(os.path.dirname(vp), exist_ok=True)
    except OSError:
        return
    if os.path.isdir(vp):
        return
    if append and os.path.exists(vp):
        old = open(vp, encoding='utf-8', errors='surrogateescape').read()
        content = old + content
    with open(vp, 'w', encoding='utf-8', errors='surrogateescape') as fh:
        fh.write(content)
    seq += 1
    record(p, source, kind)

# ---------- seed from earlier recovery (verbatim originals) ----------
import csv
seeded = 0
for r in csv.DictReader(open(REC + '/MANIFEST.csv')):
    op = r['original_path']; vp = r['verbatim_path']
    if r['status'] != 'full': continue
    if os.path.exists(vp):
        dst = vpath(op)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(vp, dst)
        record(op, 'earlier recovery verbatim: ' + r['source'], 'seed')
        seeded += 1
print('seeded', seeded)

# ---------- collect events ----------
def session_time(fn):
    for l in open(fn, errors='replace'):
        m = re.search(r'"started_at":"([^"]+)"', l)
        if m: return m.group(1)
    return '9999'

sessions = []
for fn in sorted(glob.glob(ML + '/subagents/*.txt')):
    sessions.append((session_time(fn), fn, 'sub_' + os.path.basename(fn)[:-4]))
sessions.sort()

def iter_calls(fn):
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
                yield i, inp

PY_MARK = re.compile(r'write_text|\.write\(|writelines|open\([^)]*[\'"](w|a|x)[\'"]|sed -i|\.replace\(')

def py_scripts_from_shell(cmd):
    """Return python heredoc bodies fed to python interpreter."""
    out = []
    for m in re.finditer(r'\bpython3?\b[^\n]*<<-?\s*([\'\"]?)([A-Za-z_]\w*)\1[^\n]*\n', cmd):
        tag = m.group(2)
        e = re.compile(r'^[\t]*' + re.escape(tag) + r'[ \t]*$', re.M).search(cmd, m.end())
        if e: out.append(cmd[m.end():e.start()])
    for m in re.finditer(r'\bpython3?\s+-c\s+(\'([^\']*)\'|"((?:[^"\\\\]|\\\\.)*)")', cmd):
        out.append(m.group(2) if m.group(2) is not None else m.group(3).encode().decode('unicode_escape'))
    return out

def cp_ops(cmd):
    """Detect cp/mv of files: cp [-opts] SRC DST"""
    ops = []
    for m in re.finditer(r'(?:^|[;&|(\n]\s*)(cp|mv)\s+((?:-[A-Za-z]+\s+)*)([^\s;&|]+)\s+([^\s;&|]+)', cmd):
        ops.append((m.group(1), m.group(3), m.group(4)))
    return ops

SANDBOX = r'''
import sys, os, builtins, io, pathlib, json
VFS0 = sys.argv[1]
def _mp0(p):
    try: q = os.fspath(p)
    except TypeError: return p
    if isinstance(q, str) and (q.startswith('/home/workdir') or q.startswith('/workspace') or q.startswith('/tmp/')): return VFS0 + q
    return p
for _n in ['stat','lstat','access','getsize','getmtime']:
    if hasattr(os, _n):
        _f = getattr(os, _n)
        def _mk(f):
            def g(p, *a, **k):
                try: return f(_mp0(p), *a, **k)
                except TypeError: return f(p, *a, **k)
            return g
        setattr(os, _n, _mk(_f))
_rl = os.readlink
os.readlink = lambda p, *a, **k: _rl(_mp0(p), *a, **k)
VFS = sys.argv[1]
_real_open = builtins.open
def mp(p):
    try: p = os.fspath(p)
    except TypeError: return p
    if isinstance(p, bytes): return p
    if p.startswith('/home/workdir') or p.startswith('/workspace') or p.startswith('/tmp/'):
        return VFS + p
    return p
os.makedirs(VFS + '/tmp', exist_ok=True)
def _open(file, mode='r', *a, **k):
    return _real_open(mp(file), mode, *a, **k)
builtins.open = _open
io.open = _open
_orig = {}
for name in ['exists', 'isfile', 'isdir']: 
    f = getattr(os.path, name); _orig[name] = f
    setattr(os.path, name, (lambda f: lambda p: f(mp(p)))(f))
for name in ['makedirs', 'mkdir', 'remove', 'unlink', 'listdir', 'stat', 'replace']:
    pass
sys.path.insert(0, VFS + '/home/workdir/banma-hyo/ops/prod')
sys.dont_write_bytecode = True
code = _real_open(sys.argv[2]).read()
os.chdir(VFS + '/home/workdir/banma-hyo')
exec(compile(code, '<recorded>', 'exec'), {'__name__': '__main__'})
'''
open('/workspace/banma-hyo/recovery/scripts/sandbox_runner.py', 'w').write(SANDBOX)

def snapshot():
    snap = {}
    for base in [VFS + '/home/workdir', VFS + '/workspace', VFS + '/tmp']:
        for dp, dn, fns in os.walk(base):
            for f in fns:
                p = os.path.join(dp, f)
                try: snap[p] = (os.path.getmtime(p), os.path.getsize(p))
                except OSError: pass
    return snap

patched = 0
def run_py(code, source):
    global patched
    if not PY_MARK.search(code): return
    if len(code) > 200000: return
    before = snapshot()
    sp = '/workspace/banma-hyo/recovery/scripts/_snippet.py'
    open(sp, 'w').write(code)
    try:
        subprocess.run(['python3', '/workspace/banma-hyo/recovery/scripts/sandbox_runner.py', VFS, sp], capture_output=True, timeout=20, cwd='/workspace/banma-hyo/recovery/scripts')
    except Exception:
        return
    after = snapshot()
    global seq
    for p, v in after.items():
        if before.get(p) != v:
            ap = p[len(VFS):]
            seq += 1
            record(ap, source, 'py-patch')
            patched += 1

def handle_shell(cmd, source, default_cwd=None):
    cwd = cwd_of(cmd, default_cwd)
    for h in heredocs(cmd):
        p = norm_abs(h['target'], cwd)
        if p and h['complete']:
            vwrite(p, h['body'], source, 'heredoc-append' if h['append'] else 'heredoc', append=h['append'])
    for kind, src, dst in cp_ops(cmd):
        s = norm_abs(src, cwd); d = norm_abs(dst, cwd)
        if not s or not d: continue
        if d.endswith('/') or os.path.isdir(vpath(d)):
            d = os.path.join(d, os.path.basename(s))
        c = vread(s)
        if c is not None and under(d) and not os.path.exists(vpath(d)) or (c is not None and under(d) and kind == 'mv'):
            vwrite(d, c, source + f' ({kind} {src})', kind)
    for ps in py_scripts_from_shell(cmd):
        run_py(ps, source)
    for m in re.finditer(r'\bpython3?\s+(?:-[A-Za-z]+\s+)*(?!-)([^\s;&|<>]+\.py)', cmd):
        p = norm_abs(m.group(1), cwd_of(cmd, default_cwd))
        if p and under(p) and os.path.isfile(vpath(p)) and p.startswith('/home/workdir/banma-hyo/'):
            try:
                code = open(vpath(p), encoding='utf-8', errors='surrogateescape').read()
            except Exception:
                continue
            if re.search(r'write_text|\.write\(|writelines', code):
                run_py(code, source + ' (runs ' + p.replace('/home/workdir/banma-hyo/', '') + ')')

# seed main session shell commands interleaved? main session commands are executed by time too; approximate by line order within main, placed by timestamps if present.
# Simpler: process main session first only for heredocs that create files, then subagents chronologically, then... main overlaps.
# Use timestamps in main session text lines if available.

def main_events():
    ev = []
    cur_t = ''
    fn = ML + '/main_session_full.txt'
    with open(fn, errors='replace') as fh:
        for i, l in enumerate(fh, 1):
            for m in re.finditer(r'<timestamp>([^<]+)</timestamp>', l):
                cur_t = m.group(1)
            if not l.startswith('{'): continue
            try: m = json.loads(l)
            except Exception: continue
            cont = m.get('message', m).get('content')
            if not isinstance(cont, list): continue
            for x in cont:
                if x.get('type') != 'tool_use': continue
                inp = x.get('input')
                if isinstance(inp, dict) and isinstance(inp.get('command'), str):
                    ev.append((cur_t, i, inp['command'], inp.get('working_directory')))
    return ev

def parse_ts(s):
    # 'Friday, Jan 1, 2027, 10:14 PM (UTC+9)' or ISO
    if not s: return None
    try:
        return datetime.datetime.fromisoformat(s).timestamp()
    except Exception: pass
    m = re.match(r'\w+, (\w+) (\d+), (\d+), (\d+):(\d+) ([AP]M)', s)
    if not m: return None
    mon = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'].index(m.group(1)) + 1
    h = int(m.group(4)) % 12 + (12 if m.group(6) == 'PM' else 0)
    return datetime.datetime(int(m.group(3)), mon, int(m.group(2)), h, int(m.group(5))).timestamp()

mev = main_events()
print('main shell cmds', len(mev), 'with ts', sum(1 for e in mev if e[0]))

# Build merged timeline: list of (time, tiebreak, kind, payload)
timeline = []
for t, i, cmd, wd in mev:
    tt = parse_ts(t)
    timeline.append((tt if tt is not None else 0, 0, i, 'main', cmd, wd))
for st, fn, name in sessions:
    tt = parse_ts(st) or 0
    timeline.append((tt, 1, 0, name, fn, None))
timeline.sort(key=lambda e: (e[0], e[1], e[2]))

def do_session(fn, name):
    jobs = []
    order = []
    for i, inp in iter_calls(fn):
        if isinstance(inp.get('code'), str):
            jobs.append(dict(id=i, code=inp['code']))
            order.append(('ts', i))
        elif isinstance(inp.get('command'), str):
            order.append(('sh', i, inp['command'], inp.get('working_directory')))
    results = {}
    if jobs:
        p = subprocess.run(['node', REC + '/scripts/fs_eval.mjs'], input='\n'.join(json.dumps(j) for j in jobs), capture_output=True, text=True, errors='replace', timeout=1800)
        for line in p.stdout.split('\n'):
            if line.startswith('{'):
                try: o = json.loads(line)
                except Exception: continue
                if 'id' in o: results[o['id']] = o
    codes = {j['id']: j['code'] for j in jobs}
    for ev in order:
        if ev[0] == 'sh':
            handle_shell(ev[2], f'{name} line {ev[1]}', ev[3])
            continue
        i = ev[1]
        source = f'{name} line {i}'
        o = results.get(i)
        code = codes[i]
        wrote = set()
        if o:
            for c in o['captured']:
                if c['kind'] == 'writeFile' and c.get('contents') is not None:
                    p = norm_abs(c['path'])
                    if p:
                        # ignore empty writes produced from missing reads
                        if c['contents'] == '' and vread(p) is not None: continue
                        vwrite(p, c['contents'], source, 'writeFile')
                        wrote.add(p)
                elif c['kind'] == 'shell':
                    handle_shell(c['command'], source, c.get('cwd'))
        # static fallback for writes the evaluator missed (failed/timeout cells)
        for path, content in static_writefiles(code):
            p = norm_abs(path) if path and not path.startswith('$') else None
            if p is None and path and path.startswith('$'):
                # resolve ${VAR}/x or VAR + ... not handled; try template ${OPS}/...
                continue
            if p and p not in wrote and under(p):
                vwrite(p, content, source + ' (static literal)', 'writeFile-static')
        # template path like `${OPS}/run_moisture_night.sh`
        lits = None
        for m in re.finditer(r'\bwriteFile\s*\(\s*\{\s*path:\s*`([^`]*)`\s*,\s*contents:\s*([A-Za-z_$][\w$]*)', code):
            tpl, var = m.group(1), m.group(2)
            lits = lits or literal_assignments(code)
            if var not in lits: continue
            def rep(mm):
                e = mm.group(1).strip()
                binds = dict(re.findall(r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*[\'\"]([^\'\"]*)[\'\"]', code))
                return binds.get(e, '\x00')
            path = re.sub(r'\$\{([^}]+)\}', rep, tpl)
            p = norm_abs(path)
            if p and '\x00' not in path and p not in wrote and under(p):
                vwrite(p, lits[var], source + ' (static literal)', 'writeFile-static')
        # python heredocs inside TS code not passed through shell(): scan code text itself
        for ps in py_scripts_from_shell(code):
            run_py(ps, source)

for e in timeline:
    if e[3] == 'main':
        handle_shell(e[4], f'main_lambda line {e[2]}', e[5])
    else:
        do_session(e[4], e[3])
        print('done', e[3], flush=True)

json.dump(history, open(REC + '/new_extract/vfs_history.json', 'w'), ensure_ascii=False)
print('patched writes', patched, 'tracked paths', len(history))
