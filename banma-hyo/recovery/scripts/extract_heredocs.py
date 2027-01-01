#!/usr/bin/env python3
"""Extract heredoc-written files from shell command texts."""
import re, os

HD = re.compile(r"""(?P<redir>>>?)\s*(?P<target>"[^"\n]+"|'[^'\n]+'|[^\s;|&<>()]+)\s*<<-?\s*(?P<q>['"]?)(?P<tag>[A-Za-z_][A-Za-z0-9_]*)(?P=q)[^\n]*\n""")
HD2 = re.compile(r"""<<-?\s*(?P<q>['"]?)(?P<tag>[A-Za-z_][A-Za-z0-9_]*)(?P=q)\s*(?P<redir>>>?)\s*(?P<target>"[^"\n]+"|'[^'\n]+'|[^\s;|&<>()]+)[^\n]*\n""")
TEE = re.compile(r"""\btee\s+(?P<app>-a\s+)?(?P<target>"[^"\n]+"|'[^'\n]+'|[^\s;|&<>()]+)\s*<<-?\s*(?P<q>['"]?)(?P<tag>[A-Za-z_][A-Za-z0-9_]*)(?P=q)[^\n]*\n""")

def unq(t):
    t = t.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in '"\'':
        t = t[1:-1]
    return t

def heredocs(cmd):
    """Yield dict(target, append, body, complete, start) for heredocs that write to a file."""
    out = []
    spans = []
    for rx, kind in ((HD, 'redir'), (HD2, 'redir2'), (TEE, 'tee')):
        for m in rx.finditer(cmd):
            if any(a <= m.start() < b for a, b in spans):
                continue
            # skip heredocs fed to interpreters (python3 - <<EOF) : those have no redir before <<
            tgt = unq(m.group('target'))
            tag = m.group('tag')
            start = m.end()
            # body ends at line that is exactly tag (optionally leading tabs)
            end_rx = re.compile(r'^[\t]*' + re.escape(tag) + r'[ \t]*$', re.M)
            e = end_rx.search(cmd, start)
            if e:
                body = cmd[start:e.start()]
                complete = True
                spans.append((m.start(), e.end()))
            else:
                body = cmd[start:]
                complete = False
                spans.append((m.start(), len(cmd)))
            append = (m.group('redir') == '>>') if kind != 'tee' else bool(m.group('app'))
            out.append(dict(target=tgt, append=append, body=body, complete=complete, start=m.start()))
    out.sort(key=lambda d: d['start'])
    return out

def cwd_of(cmd, default=None):
    m = re.search(r'(?:^|[;&\n]\s*)cd\s+("[^"]+"|\'[^\']+\'|[^\s;&|]+)', cmd)
    return unq(m.group(1)) if m else default

def resolve(target, cwd):
    if target.startswith('/'):
        return os.path.normpath(target)
    if cwd:
        return os.path.normpath(os.path.join(cwd, target))
    return None
