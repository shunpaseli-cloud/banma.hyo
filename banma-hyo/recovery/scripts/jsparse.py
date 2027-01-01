#!/usr/bin/env python3
"""Minimal JS literal parser: evaluates string/template literals and object literals with constant string bindings."""
import re

class P:
    def __init__(self, s, env=None):
        self.s = s; self.i = 0; self.env = env if env is not None else {}

    def ws(self):
        s = self.s
        while self.i < len(s):
            c = s[self.i]
            if c in ' \t\r\n': self.i += 1
            elif s.startswith('//', self.i):
                j = s.find('\n', self.i); self.i = len(s) if j < 0 else j
            elif s.startswith('/*', self.i):
                j = s.find('*/', self.i); self.i = len(s) if j < 0 else j + 2
            else: break

    def string(self, q):
        s = self.s; self.i += 1; out = []
        while self.i < len(s):
            c = s[self.i]
            if c == '\\':
                out.append(self.escape()); continue
            if c == q:
                self.i += 1; return ''.join(out)
            out.append(c); self.i += 1
        raise ValueError('unterminated string')

    def escape(self):
        s = self.s; c = s[self.i + 1]
        m = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"', '`': '`', '$': '$', '0': '\0', 'b': '\b', 'f': '\f', 'v': '\v'}
        if c == 'u':
            if s[self.i + 2] == '{':
                j = s.find('}', self.i + 3); v = chr(int(s[self.i + 3:j], 16)); self.i = j + 1; return v
            v = chr(int(s[self.i + 2:self.i + 6], 16)); self.i += 6; return v
        if c == 'x':
            v = chr(int(s[self.i + 2:self.i + 4], 16)); self.i += 4; return v
        if c == '\n':
            self.i += 2; return ''
        self.i += 2
        return m.get(c, c)

    def template(self):
        s = self.s; self.i += 1; out = []; unknown = False
        while self.i < len(s):
            c = s[self.i]
            if c == '\\':
                out.append(self.escape()); continue
            if c == '`':
                self.i += 1; return ''.join(out), unknown
            if s.startswith('${', self.i):
                self.i += 2; depth = 1; j = self.i
                while j < len(s) and depth:
                    if s[j] == '{': depth += 1
                    elif s[j] == '}': depth -= 1
                    elif s[j] in '"\'`':
                        q = s[j]; j += 1
                        while j < len(s) and s[j] != q:
                            if s[j] == '\\': j += 1
                            j += 1
                    j += 1
                expr = s[self.i:j - 1].strip()
                self.i = j
                v = self.eval_expr(expr)
                if v is None:
                    unknown = True; out.append('${' + expr + '}')
                else:
                    out.append(v)
                continue
            out.append(c); self.i += 1
        raise ValueError('unterminated template')

    def eval_expr(self, e):
        e = e.strip()
        if re.fullmatch(r'[A-Za-z_$][\w$]*', e):
            return self.env.get(e)
        # simple concatenation of strings and vars
        parts = re.split(r'\s*\+\s*', e)
        if len(parts) > 1:
            vals = []
            for p in parts:
                v = self.eval_expr(p)
                if v is None: return None
                vals.append(v)
            return ''.join(vals)
        if len(e) >= 2 and e[0] == e[-1] and e[0] in '"\'':
            try: return P(e, self.env).string(e[0])
            except Exception: return None
        if len(e) >= 2 and e[0] == '`' and e[-1] == '`':
            try:
                v, u = P(e, self.env).template()
                return None if u else v
            except Exception: return None
        return None

    def value(self):
        """Parse a literal value at current pos. Returns (value, ok). Non-literals are skipped and return (None, False)."""
        self.ws(); s = self.s
        if self.i >= len(s): return None, False
        c = s[self.i]
        if c in '"\'':
            return self.string(c), True
        if c == '`':
            v, u = self.template()
            return v, (not u)
        if c == '{':
            return self.obj()
        if c == '[':
            return self.arr()
        # identifier / expression: read until , or closing bracket at depth 0
        j = self.i; depth = 0
        while j < len(s):
            ch = s[j]
            if ch in '([{': depth += 1
            elif ch in ')]}':
                if depth == 0: break
                depth -= 1
            elif ch == ',' and depth == 0: break
            elif ch in '"\'`':
                q = ch; j += 1
                while j < len(s) and s[j] != q:
                    if s[j] == '\\': j += 1
                    j += 1
            j += 1
        expr = s[self.i:j].strip(); self.i = j
        v = self.eval_expr(expr)
        return v, v is not None

    def obj(self):
        s = self.s; self.i += 1; d = {}; ok = True
        while True:
            self.ws()
            if self.i >= len(s): return d, False
            if s[self.i] == '}': self.i += 1; return d, ok
            if s[self.i] == ',': self.i += 1; continue
            if s.startswith('...', self.i):
                # skip spread
                self.i += 3; self.value(); continue
            if s[self.i] in '"\'':
                k = self.string(s[self.i])
            else:
                j = self.i
                while j < len(s) and (s[j].isalnum() or s[j] in '_$'): j += 1
                k = s[self.i:j]; self.i = j
            self.ws()
            if self.i < len(s) and s[self.i] == ':':
                self.i += 1
                v, vok = self.value()
                d[k] = v
            else:
                d[k] = self.env.get(k)

    def arr(self):
        s = self.s; self.i += 1; a = []
        while True:
            self.ws()
            if self.i >= len(s): return a, False
            if s[self.i] == ']': self.i += 1; return a, True
            if s[self.i] == ',': self.i += 1; continue
            v, _ = self.value(); a.append(v)

def collect_bindings(code, env):
    """Find const X = <string literal>; and record in env."""
    for m in re.finditer(r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(["\'`])', code):
        name = m.group(1); q = m.group(2)
        p = P(code, env); p.i = m.start(2)
        try:
            if q == '`':
                v, u = p.template()
                if u: continue
            else:
                v = p.string(q)
        except Exception:
            continue
        env[name] = v
    return env
