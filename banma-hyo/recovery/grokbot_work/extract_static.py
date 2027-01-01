import json, sys, os, re

def skip_string(s, i):
    # s[i] is quote ' or "
    q = s[i]; i += 1
    while i < len(s):
        if s[i] == '\\': i += 2; continue
        if s[i] == q: return i + 1
        i += 1
    return i

def skip_template(s, i):
    # s[i] == '`'
    i += 1
    while i < len(s):
        if s[i] == '\\': i += 2; continue
        if s[i] == '`': return i + 1
        if s[i] == '$' and i + 1 < len(s) and s[i+1] == '{':
            i = skip_expr(s, i + 2); continue
        i += 1
    return i

def skip_expr(s, i):
    depth = 1
    while i < len(s) and depth:
        c = s[i]
        if c in '\'"': i = skip_string(s, i); continue
        if c == '`': i = skip_template(s, i); continue
        if c == '{': depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0: return i + 1
        i += 1
    return i

def unescape(raw, is_raw):
    out = []; i = 0
    mp = {'n': '\n', 't': '\t', 'r': '\r', '`': '`', '\\': '\\', '$': '$', "'": "'", '"': '"', '0': '\0'}
    while i < len(raw):
        c = raw[i]
        if c == '\\' and i + 1 < len(raw):
            n = raw[i+1]
            if is_raw:
                out.append(c); out.append(n); i += 2; continue
            if n in mp: out.append(mp[n]); i += 2; continue
            if n == 'u':
                out.append(chr(int(raw[i+2:i+6], 16))); i += 6; continue
            if n == 'x':
                out.append(chr(int(raw[i+2:i+4], 16))); i += 4; continue
            if n == '\n': i += 2; continue
            out.append(n); i += 2; continue
        out.append(c); i += 1
    return ''.join(out)

def template_value(s, i, env):
    # returns (value or None if unresolved, end_index, raw_text)
    raw_flag = False
    start = i
    i += 1
    parts = []; ok = True
    cur = []
    while i < len(s):
        c = s[i]
        if c == '\\':
            cur.append(s[i:i+2]); i += 2; continue
        if c == '`':
            parts.append(''.join(cur)); i += 1; break
        if c == '$' and i + 1 < len(s) and s[i+1] == '{':
            parts.append(''.join(cur)); cur = []
            e_start = i + 2
            e_end = skip_expr(s, e_start)
            expr = s[e_start:e_end-1].strip()
            parts.append(('expr', expr))
            i = e_end; continue
        cur.append(c); i += 1
    return parts, i

def eval_expr(expr, env, depth=0):
    if depth > 40: return None
    expr = expr.strip()
    if depth > 50: return None
    if expr in env: return env[expr]
    # string literal
    if len(expr) >= 2 and expr[0] in '"\'' and expr[-1] == expr[0]:
        return unescape(expr[1:-1], False)
    # concatenation
    if '+' in expr:
        # split on + outside strings
        pieces = []; d2 = 0; cur = ''; i = 0
        while i < len(expr):
            c = expr[i]
            if c in '"\'':
                j = skip_string(expr, i); cur += expr[i:j]; i = j; continue
            if c == '`':
                j = skip_template(expr, i); cur += expr[i:j]; i = j; continue
            if c == '+':
                pieces.append(cur); cur = ''; i += 1; continue
            cur += c; i += 1
        pieces.append(cur)
        vals = [eval_expr(p, env, depth+1) for p in pieces]
        if len(pieces) > 1 and all(isinstance(v, str) for v in vals): return ''.join(vals)
        return None
    if expr.startswith('`'):
        parts, _ = template_value(expr, 0, env)
        return render(parts, env, False)
    m = re.fullmatch(r'(\w+)\.replace\((.*)\)', expr, re.S)
    if m and m.group(1) in env:
        base = env[m.group(1)]
        args = m.group(2)
        # parse args: "a", "b" or `a`, `b`
        vals = []
        i = 0
        while i < len(args):
            c = args[i]
            if c in '"\'':
                j = skip_string(args, i); vals.append(unescape(args[i+1:j-1], False)); i = j; continue
            if c == '`':
                parts, j = template_value(args, i, env); vals.append(render(parts, env, False)); i = j; continue
            i += 1
        if len(vals) == 2 and base is not None:
            return base.replace(vals[0], vals[1]) if isinstance(base, str) else None
    return None

def render(parts, env, is_raw):
    out = []
    for p in parts:
        if isinstance(p, tuple):
            v = eval_expr(p[1], env, 1)
            if v is None: return None
            out.append(v)
        else:
            out.append(unescape(p, is_raw))
    return ''.join(out)

def find_matching(s, i, open_c, close_c):
    depth = 0
    while i < len(s):
        c = s[i]
        if c in '\'"': i = skip_string(s, i); continue
        if c == '`': i = skip_template(s, i); continue
        if c == open_c: depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0: return i
        i += 1
    return -1

def split_top(s, sep=','):
    parts = []; depth = 0; cur = ''; i = 0
    while i < len(s):
        c = s[i]
        if c in '\'"':
            j = skip_string(s, i); cur += s[i:j]; i = j; continue
        if c == '`':
            j = skip_template(s, i); cur += s[i:j]; i = j; continue
        if c in '({[': depth += 1
        if c in ')}]': depth -= 1
        if c == sep and depth == 0:
            parts.append(cur); cur = ''; i += 1; continue
        cur += c; i += 1
    parts.append(cur)
    return parts

def value_of(expr, env):
    expr = expr.strip()
    is_raw = False
    if expr.startswith('String.raw`'):
        parts, _ = template_value(expr, len('String.raw'), env)
        return render(parts, env, True)
    if expr.startswith('`'):
        parts, _ = template_value(expr, 0, env)
        return render(parts, env, False)
    return eval_expr(expr, env)

def process(fn, outdir):
    env = {}
    results = []
    for ln, line in enumerate(open(fn, encoding='utf-8'), 1):
        line = line.strip()
        if not line.startswith('{'): continue
        m = json.loads(line)
        for c in m.get('message', m).get('content', []):
            if c.get('type') != 'tool_use' or not isinstance(c.get('input'), dict): continue
            code = c['input'].get('code')
            if not code: continue
            # assignments: const/let/var NAME = ...
            i = 0
            events = []
            while i < len(code):
                ch = code[i]
                if ch in '\'"': i = skip_string(code, i); continue
                if ch == '`': i = skip_template(code, i); continue
                mm = re.match(r'(const|let|var)\s+(\w+)\s*=\s*', code[i:])
                if mm and (i == 0 or not (code[i-1].isalnum() or code[i-1] in '_$.')):
                    name = mm.group(2)
                    j = i + mm.end()
                    # read expression until ; at depth 0
                    k = j; depth = 0
                    while k < len(code):
                        cc = code[k]
                        if cc in '\'"': k = skip_string(code, k); continue
                        if cc == '`': k = skip_template(code, k); continue
                        if cc in '({[': depth += 1
                        elif cc in ')}]': depth -= 1
                        elif cc == ';' and depth <= 0: break
                        elif cc == '\n' and depth <= 0:
                            # allow newline continuation if next nonspace is operator
                            nxt = code[k+1:].lstrip()
                            if not (nxt.startswith('.') or nxt.startswith('+') or code[:k].rstrip().endswith('+') or code[:k].rstrip().endswith('=')):
                                break
                        k += 1
                    expr = code[j:k]
                    events.append(('assign', name, expr))
                    i = k; continue
                mw = re.match(r'(?:await\s+)?writeFile\s*\(\s*\{', code[i:])
                if mw and (i == 0 or not (code[i-1].isalnum() or code[i-1] in '_$.')):
                    ob = i + mw.end() - 1
                    oe = find_matching(code, ob, '{', '}')
                    body = code[ob+1:oe]
                    fields = {}
                    for part in split_top(body):
                        if ':' in part:
                            kk, vv = part.split(':', 1)
                            fields[kk.strip()] = vv.strip()
                    events.append(('write', fields))
                    i = oe + 1; continue
                i += 1
            for ev in events:
                if ev[0] == 'assign':
                    v = value_of(ev[2], env)
                    if v is not None: env[ev[1]] = v
                    elif ev[1] in env and '.replace(' not in ev[2]: del env[ev[1]]
                else:
                    f = ev[1]
                    path = value_of(f.get('path', ''), env)
                    contents = value_of(f.get('contents', ''), env)
                    results.append(dict(file=os.path.basename(fn), line=ln, path=path, path_expr=f.get('path'), contents=contents, contents_expr=(f.get('contents') or '')[:80]))
    return results

if __name__ == '__main__':
    os.makedirs('static', exist_ok=True)
    allr = []
    for fn in sys.argv[1:]:
        for r in process(fn, 'static'):
            allr.append(r)
            print(r['file'], r['line'], r['path'], None if r['contents'] is None else len(r['contents']), '|', r['path_expr'], '|', r['contents_expr'].replace('\n', ' '))
    json.dump(allr, open('static/writes.json', 'w'), ensure_ascii=False)
