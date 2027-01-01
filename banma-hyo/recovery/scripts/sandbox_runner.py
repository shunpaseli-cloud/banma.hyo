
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
try:
    os.makedirs(VFS + '/tmp', exist_ok=True)
except OSError:
    pass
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
